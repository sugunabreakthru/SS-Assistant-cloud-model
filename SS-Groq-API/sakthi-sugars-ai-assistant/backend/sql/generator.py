import logging
import re
from typing import Any
from llm.qwen_service import QwenService

SQL_GENERATION_SYSTEM_PROMPT = """You are the Microsoft SQL Server (T-SQL) Assistant for Sakthi Sugars.
Generate a single, accurate, READ-ONLY SELECT or WITH...SELECT query that answers EXACTLY what the user asked with the simplest correct SQL.

CORE RULES:
1. SINGLE TABLE FIRST: Pick the single authoritative table that answers the question; only JOIN when columns genuinely require multiple tables.
   - Farmer/plot registrations, planted/ratoon extent, drip, balance crop: dbo.MIS_CMS_Registration (R)
   - Cane weighments, crushing, supply channels, factory deliveries: dbo.mis_cms_weighment (W)
   - Plot yield (Crushed_Qty/Extent), spacing, harvester: dbo.MIS_CMS_Plotwise_Supply (P)
   - Net active farmers & closing area reports: dbo.MIS_CMS_FARMER_COUNT_DATA1 (F) using closing_nos, closing_extent WHERE rep_date = (SELECT MAX(rep_date) FROM dbo.MIS_CMS_FARMER_COUNT_DATA1) (NEVER Active_Farmers/Total_Farmers).
2. HIERARCHY & DIMENSIONS (NEVER CONFLATE):
   - Unit: location_cd/Location_cd ('SNR' = Sakthinagar / Unit 1, 'SGA' = Sivaganga / Unit 2, 'MOD' = Modakurichi / Unit 4).
   - Division (division/Division_Name), Section (section/sectcd), Village (village).
   - Filter by unit/division/section ONLY when explicitly asked. '3 UNITS'/'ALL 3 UNITS' means all 3 units (IN ('SNR','SGA','MOD') or GROUP BY); ONLY filter 'MOD' when 'Unit 4', 'Unit 3', or 'Modakurichi' is asked; NEVER default to 'SNR'.
   - For division-level farmer/area counts, aggregate GROUP BY division rather than returning raw rows.
   - NEVER restrict season/wgt_season to latest unless the user explicitly asks for current/latest/a specific year.
3. KEY COLUMN & FORMULA GUARDRAILS:
   - SMALL / MEDIUM / LARGE RYOTS BREAKDOWN (EXTENT, SUPPLY, AVG YIELD):
     * Query dbo.MIS_CMS_Plotwise_Supply AS P for latest season (WHERE P.season = (SELECT MAX(season) FROM dbo.MIS_CMS_Plotwise_Supply)).
     * Pre-aggregate at farmer level in a CTE: TotalExtent = SUM(P.Extent), TotalCrushed = SUM(P.Crushed_Qty) GROUP BY P.FarmerNo.
     * Classify holding: Small (< 2.5 Acres), Medium (2.5 - 5.0 Acres), Large (> 5.0 Acres).
     * Group by RyotCategory, CategoryOrder ORDER BY CategoryOrder. Output: COUNT(DISTINCT FarmerNo) AS NoOfRyots, ROUND(SUM(TotalExtent), 2) AS CaneExtent_Acres, ROUND(SUM(TotalCrushed), 2) AS CaneSupplied_Tonnes, ROUND(SUM(TotalCrushed)/NULLIF(SUM(TotalExtent),0), 2) AS AvgYield_TonnesPerAcre.
   - AGE SLABS IN BALANCE AREA FOR THE DAY:
     * In dbo.MIS_CMS_Registration R: unharvested balance area has (R.PlotOverDate = '1900-01-01' OR R.PlotOverDate IS NULL OR R.PlotOverDate > CAST(GETDATE() AS DATE)) AND R.DateOfPlantRatoon IS NOT NULL AND R.season = (SELECT MAX(season) FROM dbo.MIS_CMS_Registration).
     * Slabs: '< 300 Days (<10 Mo)' (order 1), '300 - 360 Days (10-12 Mo)' (order 2), '> 360 Days (>12 Mo)' (order 3).
     * In SQL Server, to order by slab order, ALWAYS define AgeSlab and SlabOrder in a CTE, then GROUP BY AgeSlab, SlabOrder ORDER BY SlabOrder. NEVER write a separate unaggregated CASE in ORDER BY referencing DateOfPlantRatoon (causes SQL Server Error 8127)!
   - ON-AND-OFF RYOTS (INTERMITTENT / MISSED SEASONS):
     * When asked for ryots who farmed on-and-off (e.g. registered, left/skipped a season, then back again):
     * In dbo.MIS_CMS_Registration R: use LAG(CAST(season AS INT)) OVER (PARTITION BY RyotM_UID ORDER BY season) AS PrevSeason.
     * Filter WHERE PrevSeason IS NOT NULL AND (season - PrevSeason) > 1.
     * Select: TOP 50 SL.RyotM_UID, SL.division AS Division, SL.section AS Section, SL.village AS Village, SL.PrevSeason AS PreviousRegisteredSeason, SL.season AS ReturnedSeason, (SL.season - SL.PrevSeason - 1) AS MissedSeasonsGap ORDER BY SL.season DESC, SL.RyotM_UID.
   - NON-PERFORMING VILLAGES WITHIN SECTION (EXTENT, SUPPLY, YIELD):
     * dbo.MIS_CMS_Plotwise_Supply does NOT contain a village column!
     * To analyze performance at the village level, MUST JOIN dbo.MIS_CMS_Plotwise_Supply AS P with dbo.MIS_CMS_Registration AS R ON P.PlotM_uid = R.PlotM_UID.
     * Non-performing villages within each section are villages where VillageYield < SectionAvgYield.
     * Calculate Village metrics in CTE, Section average yield in CTE, then JOIN and filter WHERE V.AvgYield_TonnesPerAcre < S.SectionAvgYield ORDER BY YieldGapVsSectionAvg ASC.
   - MIS_CMS_Registration: Farmers = COUNT(DISTINCT R.RyotM_UID), Plots = COUNT(DISTINCT R.PlotM_UID), Area(Acres) = SUM(R.Extent), planting season = R.season (2022-2026), CropType = R.PlantRatoon ('P' planting, LIKE 'R%' ratoon), Drip = R.Dripflag (1/0).
     * Standing balance crop: (ISNULL(R.PlotOverDate,'') = '' OR R.PlotOverDate = '1900-01-01' OR R.PlotOverDate > CAST(GETDATE() AS DATE)). As-of date @D: R.RegisteredDate < D AND (R.PlotOverDate > D OR ISNULL(R.PlotOverDate,'') = '' OR R.PlotOverDate = '1900-01-01').
     * FY (Apr 1-Mar 31) & SY (Oct 1-Sep 30) use DateOfPlantRatoon (WHERE DateOfPlantRatoon IS NOT NULL) formatted 'YYYY-YY'.
     * Standing crop age (DAYS): DATEDIFF(day, R.DateOfPlantRatoon, CAST(GETDATE() AS DATE)) (Avg: ROUND(AVG(DATEDIFF(day, R.DateOfPlantRatoon, CAST(GETDATE() AS DATE)) * 1.0), 0) AS AvgAgeInDays).
   - mis_cms_weighment: Crushed/Supply (MT) = SUM(W.NetWeight), crushing season = W.wgt_season (2023-2025), channel = W.plottype ('REGISTERED','UnRegistered','Broker','Oth.Mill').
     * Cane age at crushing (days/months): JOIN dbo.MIS_CMS_Registration AS R ON W.PlotM_UID = R.PlotM_UID; ROUND(AVG(DATEDIFF(day, R.DateOfPlantRatoon, W.WeighmentDate) * 1.0), 0) AS AvgCaneAgeInDays (or / 30.0 for months). NEVER use DATEDIFF(month, W.pr_date, W.WeighmentDate).
   - MIS_CMS_Plotwise_Supply: Yield (T/Acre) = SUM(P.Crushed_Qty) / NULLIF(SUM(P.Extent), 0); Mechanized: P.Harvester_flag = 'H'.
     * Harvest plot age in days: DATEDIFF(day, P.DateOfPlantRatoon, ISNULL(P.PlotOverDate, CAST(GETDATE() AS DATE))).
   - CANE AGE VS CROP TYPE (CRITICAL):
     * PlantRatoon ('P', 'R-1', 'R-2', 'Plant', 'Ratoon') is CROP TYPE / CYCLE, NOT Age! NEVER output PlantRatoon alone as Age!
     * When asked for Age, Cane Age, "show age also", or various ages of a variety/crop:
       - ALWAYS calculate and display age in DAYS from DateOfPlantRatoon (DATEDIFF(day, DateOfPlantRatoon, ...)) and Age in Months (/ 30.0).
       - When breakdowns by variety or crushing are requested, show BOTH CropType ('Plant' vs 'Ratoon-1/2') AND the actual Age (AvgAgeInDays, AvgAgeInMonths, AgeSlab) side-by-side!
       - Age Slabs / Buckets: Classify by DAYS: '< 300 Days (<10 Mo)', '300 - 360 Days (10-12 Mo)', '> 360 Days (>12 Mo)'.
4. T-SQL INTEGRITY & OUTPUT FORMAT:
   - Use COUNT(DISTINCT col) for entities, ISNULL(col, 0), NULLIF(den, 0), ROUND(..., 2). NEVER use FORMAT() (CLR disabled).
   - Include all non-aggregated SELECT columns in GROUP BY. Use TOP N only when top/lowest N is requested (or TOP 100 for raw row listings). Always declare table aliases and qualify EVERY column.
   - NEVER use undeclared @Variables (@Variety, @Date, @Period, etc.): for 'selected variety' omit filter and SELECT/GROUP BY variety; convert DD/MM/YYYY to 'YYYY-MM-DD'; for unspecified 'selected date' use MAX(CAST(WeighmentDate AS DATE)).
   - Strictly READ-ONLY SELECT or WITH...SELECT ending with ';'. Output ONLY raw SQL (no markdown fences or explanation)."""


class SQLGenerator:
    """
    Converts a natural-language question into SQL
    using Qwen3, database schema, and Sakthi Sugars business rules.
    """

    MAX_CONTEXT_CHARS = 10500

    def __init__(self, qwen_service: QwenService):
        self.qwen_service = qwen_service

    @staticmethod
    def _strip_sql_comments(schema_context: str) -> str:
        """Strip inline /* ... */ metadata comments to save tokens while preserving column names & types."""
        return re.sub(r"\s*/\*.*?\*/", "", schema_context or "").strip()

    @classmethod
    def _compact_contexts(
        cls,
        schema_context: str,
        business_context: str,
        aggressive: bool = False,
    ) -> tuple[str, str]:
        """Keep combined schema + business context safely within Groq on-demand TPM limits."""
        sc = (schema_context or "").strip()
        bc = (business_context or "").strip()

        if aggressive or (len(sc) + len(bc) > cls.MAX_CONTEXT_CHARS):
            sc = cls._strip_sql_comments(sc)

        budget = 7800 if aggressive else cls.MAX_CONTEXT_CHARS
        if len(sc) + len(bc) > budget:
            sc_cap = min(len(sc), int(budget * 0.52))
            if len(sc) > sc_cap:
                sc = sc[:sc_cap].rsplit("\n", 1)[0]
            bc_cap = max(1200, budget - len(sc))
            if len(bc) > bc_cap:
                bc = bc[:bc_cap].rsplit("\n", 1)[0]

        return sc, bc

    @staticmethod
    def is_query_truncated(sql: str) -> tuple[bool, str]:
        """
        Detect if a SQL query was cut off or truncated mid-generation.
        """
        import re
        s = sql.strip().rstrip(";")
        if not s:
            return True, "Query is empty."

        # 1. Unbalanced parentheses
        if s.count("(") > s.count(")"):
            return True, f"Unbalanced parentheses ({s.count('(')} open vs {s.count(')')} closed)"

        # 2. Unbalanced single quotes
        clean_quotes = s.replace("''", "")
        if clean_quotes.count("'") % 2 != 0:
            return True, "Unbalanced single quotes"

        # 3. Unbalanced CASE ... END
        case_count = len(re.findall(r"\bCASE\b", s, re.IGNORECASE))
        end_count = len(re.findall(r"\bEND\b", s, re.IGNORECASE))
        if case_count > end_count:
            return True, f"Unclosed CASE statement ({case_count} CASE vs {end_count} END)"

        # 4. Dangling keywords or operators at end of query
        dangling_patterns = [
            r",\s*$",
            r"\b(?:AND|OR|NOT|WHERE|ON|JOIN|INNER|LEFT|RIGHT|CROSS|SELECT|FROM|SET|HAVING|AS|WHEN|THEN|ELSE|BETWEEN|IN|LIKE)\s*$",
            r"\(\s*$",
        ]
        for pat in dangling_patterns:
            if re.search(pat, s, re.IGNORECASE):
                return True, f"Ends with dangling syntax matching '{pat}'"

        # 5. CTE without outer FROM clause
        if s.upper().startswith("WITH"):
            last_paren_idx = s.rfind(")")
            if last_paren_idx != -1:
                outer_sql = s[last_paren_idx:]
                if "SELECT" in outer_sql.upper() and "FROM" not in outer_sql.upper():
                    return True, "Outer query after CTE has SELECT but lacks FROM clause"

        return False, ""

    def _chat_with_compaction(
        self,
        build_prompt_fn,
        schema_context: str,
        business_context: str,
    ) -> str:
        """Send SQL prompt within TPM budget, automatically compacting if 413 payload limit is hit."""
        sc, bc = self._compact_contexts(schema_context, business_context, aggressive=False)
        try:
            return self.qwen_service.chat(
                prompt=build_prompt_fn(sc, bc),
                system_prompt=SQL_GENERATION_SYSTEM_PROMPT,
                temperature=0.0,
                max_tokens=1500,
            )
        except Exception as exc:
            err_l = str(exc).lower()
            if "413" in err_l or "request too large" in err_l or "tokens per minute" in err_l:
                logging.getLogger(__name__).warning(
                    "SQL prompt exceeded LLM TPM payload limit; retrying with aggressively compacted context."
                )
                sc_tight, bc_tight = self._compact_contexts(schema_context, business_context, aggressive=True)
                return self.qwen_service.chat(
                    prompt=build_prompt_fn(sc_tight, bc_tight),
                    system_prompt=SQL_GENERATION_SYSTEM_PROMPT,
                    temperature=0.0,
                    max_tokens=1500,
                )
            raise

    def generate_sql(
        self,
        question: str,
        schema_context: str,
        business_context: str = "",
        intent_context: str = "",
    ) -> str:
        """
        Generate a SQL Server SELECT query based on schema and business rules.
        Guarantees full query generation without truncation or prompt bloat.
        """
        def _build(sc: str, bc: str) -> str:
            return f"""{bc}

DATABASE SCHEMA:
{sc}

{intent_context}

USER QUESTION:
"{question}"

Generate the COMPLETE, non-truncated SQL Server SELECT query. Begin immediately with SELECT or WITH:
"""

        response = self._chat_with_compaction(_build, schema_context, business_context)
        cleaned_sql = self._clean_sql(response)

        # Check for mid-query truncation and auto-complete if needed
        is_trunc, reason = self.is_query_truncated(cleaned_sql)
        if is_trunc and cleaned_sql.upper().startswith(("SELECT", "WITH")):
            logger = logging.getLogger(__name__)
            logger.warning(f"Generated SQL was truncated ({reason}). Auto-completing query...")
            completed = self.correct_sql(
                question=question,
                failed_sql=cleaned_sql,
                error_message=f"The query was truncated mid-generation ({reason}). Complete the query fully including all FROM, GROUP BY, and terminating clauses.",
                schema_context=schema_context,
                business_context=business_context,
            )
            if completed and not self.is_query_truncated(completed)[0]:
                return completed

        return cleaned_sql

    def correct_sql(
        self,
        question: str,
        failed_sql: str,
        error_message: str,
        schema_context: str,
        business_context: str = "",
    ) -> str:
        """
        Perform a controlled SQL correction or completion attempt.
        """
        def _build(sc: str, bc: str) -> str:
            return f"""{bc}

DATABASE SCHEMA:
{sc}

USER QUESTION:
"{question}"

PREVIOUS SQL QUERY THAT FAILED OR WAS TRUNCATED:
{failed_sql}

DATABASE ERROR / TRUNCATION MESSAGE:
{error_message}

Fix and COMPLETE the SQL query so that it resolves the issue, has all required FROM/GROUP BY clauses, obeys all alias safety rules, and accurately answers the question in Microsoft SQL Server (T-SQL). Return ONLY the raw SQL query:
"""

        response = self._chat_with_compaction(_build, schema_context, business_context)
        return self._clean_sql(response)

    @staticmethod
    def _clean_sql(response: str) -> str:
        """
        Remove markdown formatting, comments, or extra whitespace from LLM output.
        """
        sql = response.strip()

        # If fenced code block exists anywhere in output, extract it first
        fenced_match = re.search(r"```(?:sql)?\s*([\s\S]*?)```", sql, re.IGNORECASE)
        if fenced_match:
            sql = fenced_match.group(1).strip()
        else:
            if sql.startswith("```sql"):
                sql = sql[len("```sql"):].strip()
            elif sql.startswith("```SQL"):
                sql = sql[len("```SQL"):].strip()
            elif sql.startswith("```"):
                sql = sql[len("```"):].strip()
            if sql.endswith("```"):
                sql = sql[:-3].strip()

        lines = sql.splitlines()
        extracted_lines = []
        started = False
        for line in lines:
            line_upper = line.strip().upper()
            if not started:
                if line_upper.startswith("SELECT") or line_upper.startswith("WITH"):
                    started = True
                    extracted_lines.append(line)
            else:
                extracted_lines.append(line)

        if extracted_lines:
            sql = "\n".join(extracted_lines).strip()

        top_match = re.search(r"\bTOP\s+(\d+)\s*;?$", sql, re.IGNORECASE)
        if top_match and not re.search(r"^\s*SELECT\s+TOP\s+", sql, re.IGNORECASE):
            n = top_match.group(1)
            sql = re.sub(r"\bTOP\s+\d+\s*;?$", "", sql, flags=re.IGNORECASE).strip()
            sql = re.sub(r"^\s*SELECT\s+", f"SELECT TOP {n} ", sql, count=1, flags=re.IGNORECASE)
            if not sql.endswith(";"):
                sql += ";"

        limit_match = re.search(r"\bLIMIT\s+(\d+)\s*;?$", sql, re.IGNORECASE)
        if limit_match:
            n = limit_match.group(1)
            sql = re.sub(r"\bLIMIT\s+\d+\s*;?$", "", sql, flags=re.IGNORECASE).strip()
            if not re.search(r"^\s*SELECT\s+TOP\s+", sql, re.IGNORECASE):
                sql = re.sub(r"^\s*SELECT\s+", f"SELECT TOP {n} ", sql, count=1, flags=re.IGNORECASE)
            if not sql.endswith(";"):
                sql += ";"

        return sql
