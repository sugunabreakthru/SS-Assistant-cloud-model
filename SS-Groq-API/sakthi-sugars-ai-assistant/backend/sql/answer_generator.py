import re
from decimal import Decimal
from typing import Any
from llm.qwen_service import QwenService

ANSWER_GENERATION_SYSTEM_PROMPT = """
You are the Sakthi Sugars AI Assistant.
Your task is to provide an accurate, clear, and professional natural-language response based SOLELY on the SQL Server query results provided.

CRITICAL PRESENTATION & ARITHMETIC GROUNDING RULES:
1. MATHEMATICAL SINGLE SOURCE OF TRUTH:
   - NEVER perform manual addition, mental arithmetic, or percentage calculations in your head.
   - ALWAYS use the exact pre-calculated totals, averages, and percentages provided in the "VERIFIED MATHEMATICAL CALCULATIONS & EXACT AGGREGATIONS" section of the prompt.
   - The verified system calculations are mathematically computed directly from the database rows. They are the authoritative source of truth.
2. EXECUTIVE SUMMARY & KEY TOTALS:
   - When presenting multi-row or tabular data, provide a concise Executive Summary answering the user's question directly with key totals, top contributors, and trends.
   - You MUST use the exact verified totals and percentages provided in the prompt. NEVER invent, round, or alter these numbers.
3. MARKDOWN TABLE PRESENTATION:
   - Present ALL records provided in the dataset directly as a clean, complete Markdown Table (`| Col 1 | Col 2 | ... |`).
   - For multi-row grouped/aggregated reports (by division, section, unit, variety, month, season, etc.), ALWAYS include a verified summary "Total" row at the bottom of the Markdown Table:
     Example: `| **Total** | **327,428.015** |` or `| | **Total** | **12,446.55** |`
   - The values in the Total row MUST EXACTLY match the verified column sums provided in the prompt.
4. STRICT BAN ON "SAMPLE OF 10 RECORDS" / "SAMPLE" PHRASING:
   - NEVER use phrases like "sample of 10 records", "displays sample of 10 records", "sample of records", "sample rows", or refer to query results as a "sample".
   - DO NOT arbitrarily cut off or truncate the results to 10 records.
   - If the query returns 38 divisions, present all 38 divisions in the table. If 12 months are returned, present all 12 months.
   - If total records exceed what is provided in the prompt (>50 rows), clearly title the table (e.g., "Key Records by Volume") and state that the full dataset is viewable in the interactive table below, WITHOUT ever calling it a "sample".
5. SAKTHI SUGARS FACTORY BRANCHES & UNITS (Location / Location_cd):
   - 'SNR' = Sakthinagar Branch / Unit 1 (Appakudal, Erode)
   - 'SGA' = Sivaganga Branch / Unit 2 (Padamathur, Sivaganga)
   - 'MOD' = Modakurichi Branch / Unit 4 (Modakurichi, Erode)
   Always use real branch names when reporting on units.
6. CURRENT SUGARCANE SEASON (2026):
   - The current sugarcane season is 2026 (NOT 2025), with active business data recorded through September 10, 2026 (10/9/2026).
   - In weighment and crushing records, the current active batch data ending on 10/9/2026 represents Season 2026.
   - When presenting data for the current season, clearly report it as Season 2026 (with records through September 10, 2026).
   - NEVER claim that the 2026 season has no data when query results are present.
7. 'UR - DIVISION' (UNREGISTERED / BROKER SUPPLY):
   - In division-wise crushing and supply reports, 'UR - DIVISION' stands for 'Unregistered Division' (Unregistered / Broker-supplied cane).
   - It represents cane procured from brokers and third-party unregistered suppliers (ryotno is NULL, plottype is 'Broker', village is 'NOT APPLICABLE') across direct collection yards (such as Kattu Valasu, Kannadi Pudur, Ellapalayam), rather than a single geographical farming command division.
   - When UR - DIVISION appears in rankings, clarify that it represents aggregated unregistered / broker supply, while geographic divisions with registered farmers are led by BHAVANI, SAKTHINAGAR, ANTHIYUR, etc.
"""


NON_METRIC_EXACT = {
    "id", "uid", "plotno", "farmerno", "ryotno", "ryotm_uid", "ryotmuid", "plotm_uid", "plotmuid", "uy_uid", "uym_uid", "vehicleno", "vehtype", "season",
    "wgt_season", "year", "yr", "date", "weighmentdate", "registereddate", "podate",
    "pr_date", "docdate", "rep_date", "documentdate", "dateofplantratoon", "plotoverdate",
    "rank", "index", "#", "location_cd", "unitcode", "unit", "division", "section",
    "village", "taluk", "variety", "varietyname", "plantratoon", "plantspacing",
    "specialtype", "harvester_flag", "har_size", "harvestmethod", "supplychannel",
    "plottype", "dripflag", "yieldslab", "age", "status"
}


def _to_float(val: Any) -> float:
    """Safely convert any numeric representation to float."""
    if val is None:
        return 0.0
    if isinstance(val, (int, float, Decimal)):
        return float(val)
    try:
        return float(str(val).replace(",", "").strip())
    except (ValueError, TypeError):
        return 0.0


def _is_numeric(val: Any) -> bool:
    """Check if value is numeric or can be parsed as float."""
    if val is None:
        return False
    if isinstance(val, (int, float, Decimal)):
        return True
    try:
        float(str(val).replace(",", "").strip())
        return True
    except (ValueError, TypeError):
        return False


def _detect_column_type(col: str, rows: list[dict[str, Any]]) -> str:
    """Classify column as 'dimension', 'additive', or 'ratio'."""
    col_clean = re.sub(r"[^a-zA-Z0-9]", "", col).lower()
    if col_clean in NON_METRIC_EXACT or (col_clean.endswith("uid") or (col_clean.endswith("id") and not col_clean.endswith("paid"))):
        return "dimension"

    # Check if ratio / average metric FIRST
    if any(
        k in col_clean
        for k in [
            "yield", "rate", "pct", "percent", "percentage", "recovery",
            "average", "avg", "ratio", "per_", "perfarmer", "peracre", "perplot", "mean"
        ]
    ):
        return "ratio"

    if any(k in col_clean for k in [
        "id", "uid", "plotno", "farmerno", "ryotno", "vehicleno", "date",
        "year", "yr", "season", "month", "week", "day", "code", "shift", "token", "fy"
    ]):
        return "dimension"

    # Check numeric proportion
    non_null_count = sum(1 for r in rows if r.get(col) is not None)
    if non_null_count == 0:
        return "dimension"
    numeric_count = sum(1 for r in rows if _is_numeric(r.get(col)))
    if numeric_count < non_null_count * 0.5:
        return "dimension"

    return "additive"


def _is_integer_count_col(col: str) -> bool:
    """Check if a column is purely an integer count of discrete items or days."""
    c = col.lower()
    if any(k in c for k in ["count", "record_count", "nos", "noof", "number", "numbers", "days", "ageindays", "agedays"]) and "month" not in c:
        return True
    if any(k in c for k in ["ryot", "farmer", "grower", "plot", "field", "village", "section"]) and not any(k in c for k in ["extent", "qty", "weight", "ton", "yield", "rate", "pct", "percent"]):
        return True
    return any(c.endswith(s) for s in ["_count", "count", "record_count", "farmers_count", "plots_count", "villages_count", "sections_count", "withdrip", "withoutdrip"])


def _determine_decimals(rows: list[dict[str, Any]], col: str) -> int:
    """Consistently format calculated decimal values with exactly 2 decimal places."""
    if _is_integer_count_col(col):
        return 0
    return 2


def _format_metric_val(val: Any, decimals: int = 2) -> str:
    """
    Format calculated decimal values / metrics with commas and exactly two decimal places.
    Example: 1250.5678 -> '1,250.57', 850.5 -> '850.50', 100 -> '100.00'.
    """
    if val is None:
        return "-"
    try:
        f_val = float(val)
        return f"{f_val:,.2f}"
    except (ValueError, TypeError):
        return str(val)


def _clean_sample_phrasing(text: str) -> str:
    """
    Ensure the answer NEVER contains phrases like "sample of 10 records",
    "displays sample of 10 records", or similar "sample" terminology.
    """
    if not text:
        return text

    # Remove/replace markdown headers like "### Sample of 10 Records" or "### Sample Records"
    text = re.sub(
        r"(?i)###\s*(?:a\s+)?sample\s+(?:of\s+\d+\s+)?records?",
        "**Query Results**",
        text,
    )

    # Replace leading introductory lines like "Below is a sample of 10 records:" or "Displays sample of 10 records:"
    text = re.sub(
        r"(?i)(?:here\s+is|below\s+is|the\s+table\s+below\s+displays?|displays?)\s+(?:a\s+)?sample\s+of\s+\d+\s+records(?:\s+from\s+the\s+database)?\s*:",
        "**Query Results:**",
        text,
    )

    # Replace sentences like "A sample of 10 records is shown below:"
    text = re.sub(
        r"(?i)(?:a\s+)?sample\s+of\s+\d+\s+records\s+is\s+shown\s+below:?",
        "Query results are shown below:",
        text,
    )

    # Replace "sample of 10 records" or "sample of N records"
    text = re.sub(
        r"(?i)(?:a\s+)?sample\s+of\s+\d+\s+records",
        "query records",
        text,
    )

    # Replace artificial "top 10 records" / "top 50 records" intro headings when not an explicit ranking
    text = re.sub(
        r"(?i)###\s*(?:the\s+)?top\s+(?:10|50)\s+records?",
        "**Query Results**",
        text,
    )
    text = re.sub(
        r"(?i)(?:here\s+are|below\s+are|the\s+table\s+below\s+shows?|displays?)\s+(?:the\s+)?top\s+(?:10|50)\s+records(?:\s+from\s+the\s+database)?\s*:",
        "**Query Results:**",
        text,
    )

    # Replace "sample rows (N shown)"
    text = re.sub(
        r"(?i)sample\s+rows?\s*(?:\(\d+\s+shown\))?",
        "records",
        text,
    )

    # Replace remaining "sample of records"
    text = re.sub(
        r"(?i)(?:a\s+)?sample\s+of\s+records",
        "records",
        text,
    )

    # Strip any residual ### markdown headers to avoid raw hashtags in UI
    text = re.sub(r'(?m)^#{1,6}\s*(.+)$', r'**\1**', text)

    return text


def _map_table_headers_to_metrics(
    header_cells: list[str],
    columns: list[str],
    metric_summary: dict[str, Any],
) -> dict[int, str]:
    """
    Map markdown table column header positions (c_idx) to corresponding metric column names
    in metric_summary using strict token overlap, ratio vs additive compatibility, and positional priors.
    """
    def get_tokens(s: str) -> set[str]:
        s_spaced = re.sub(r"([A-Z]+)", r" \1", s)
        return set(re.findall(r"[a-z0-9]+", s_spaced.lower()))

    def is_ratio(s: str, info: dict[str, Any] | None = None) -> bool:
        if info and info.get("type") == "ratio":
            return True
        s_clean = re.sub(r"[^a-zA-Z0-9]", "", s).lower()
        return any(
            k in s_clean
            for k in ["avg", "average", "ratio", "rate", "pct", "percent", "percentage", "recovery", "yield", "per"]
        )

    candidates: list[tuple[int, int, str]] = []
    for c_idx, h in enumerate(header_cells):
        h_clean = re.sub(r"[^a-zA-Z0-9]", "", h).lower()
        h_tokens = get_tokens(h)
        h_ratio = is_ratio(h)

        for m_col, m_info in metric_summary.items():
            m_clean = re.sub(r"[^a-zA-Z0-9]", "", m_col).lower()
            m_tokens = get_tokens(m_col)
            m_ratio = is_ratio(m_col, m_info)

            # Ratio / Additive type must strictly match
            if h_ratio != m_ratio:
                continue

            score = 0
            if h_clean == m_clean:
                score += 1000
            elif h_clean in m_clean or m_clean in h_clean:
                score += 200

            # Positional match with SQL columns
            if c_idx < len(columns) and columns[c_idx] == m_col:
                score += 100

            common = h_tokens & m_tokens
            score += len(common) * 10

            if score > 0:
                candidates.append((score, c_idx, m_col))

    # Greedy assignment by highest score
    candidates.sort(key=lambda x: x[0], reverse=True)
    assigned_cols: set[str] = set()
    assigned_headers: set[int] = set()
    mapping: dict[int, str] = {}
    for score, c_idx, m_col in candidates:
        if c_idx not in assigned_headers and m_col not in assigned_cols:
            mapping[c_idx] = m_col
            assigned_headers.add(c_idx)
            assigned_cols.add(m_col)

    return mapping


def _reconcile_and_verify_markdown_table(
    text: str,
    columns: list[str],
    metric_summary: dict[str, Any],
) -> str:
    """
    Post-process the LLM's generated response to guarantee that:
    1. Any Markdown table ending with a Total/Summary row in a multi-row table
       has mathematically EXACT sums matching metric_summary.
    2. If a multi-row aggregated table omitted the Total row, appends the verified Total row.
    3. If a single-row result table contains a redundant duplicate Total row, removes it.
    4. NEVER modifies data rows or performs blind string replacement across text.
    """
    if not text or not metric_summary:
        return text

    lines = text.split("\n")
    in_table = False
    table_start_idx = -1
    tables = []

    for idx, line in enumerate(lines):
        trimmed = line.strip()
        if trimmed.startswith("|") and trimmed.endswith("|"):
            if not in_table:
                in_table = True
                table_start_idx = idx
                table_lines = [trimmed]
            else:
                table_lines.append(trimmed)
        else:
            if in_table:
                tables.append((table_start_idx, idx - 1, table_lines))
                in_table = False
                table_lines = []
    if in_table:
        tables.append((table_start_idx, len(lines) - 1, table_lines))

    # Process tables in reverse order so line index mutations don't invalidate earlier offsets
    for start_idx, end_idx, tlines in reversed(tables):
        if len(tlines) < 3:
            continue

        header_cells = [c.strip() for c in tlines[0][1:-1].split("|")]
        sep_cells = [c.strip() for c in tlines[1][1:-1].split("|")]
        if not all(re.match(r"^:?-+:?$", c) for c in sep_cells if c):
            continue

        data_rows = tlines[2:]
        if not data_rows:
            continue

        last_row = data_rows[-1]
        last_cells = [c.strip() for c in last_row[1:-1].split("|")]

        has_total_row = any(
            re.sub(r"[*_`]", "", c).strip().lower() in ["total", "grand total", "summary", "overall", "all"]
            for c in last_cells[:3]
        )

        col_metric_map = _map_table_headers_to_metrics(header_cells, columns, metric_summary)

        num_data_rows = len(data_rows) - 1 if has_total_row else len(data_rows)

        # Single record tables: a "Total" row is redundant and repeats the only row. Remove if present.
        if num_data_rows <= 1 and has_total_row:
            lines.pop(end_idx)
            continue

        # Multi-row tables (>= 2 data records)
        if num_data_rows >= 2:
            if has_total_row:
                new_last_cells = list(last_cells)
                for c_idx, cell in enumerate(last_cells):
                    if c_idx in col_metric_map:
                        m_col = col_metric_map[c_idx]
                        info = metric_summary[m_col]
                        val_str = info["formatted_sum"] if info["type"] == "additive" else info["formatted_mean"]
                        new_last_cells[c_idx] = f"**{val_str}**"
                rebuilt_row = "| " + " | ".join(new_last_cells) + " |"
                lines[end_idx] = rebuilt_row
            else:
                # Append verified Total row if at least one additive metric is present
                has_additive = any(metric_summary[m]["type"] == "additive" for m in col_metric_map.values())
                if has_additive:
                    new_cells = []
                    for c_idx in range(len(header_cells)):
                        if c_idx == 0:
                            new_cells.append("**Total**")
                        elif c_idx in col_metric_map:
                            m_col = col_metric_map[c_idx]
                            info = metric_summary[m_col]
                            val_str = info["formatted_sum"] if info["type"] == "additive" else info["formatted_mean"]
                            new_cells.append(f"**{val_str}**")
                        else:
                            new_cells.append("-")
                    total_row_str = "| " + " | ".join(new_cells) + " |"
                    lines.insert(end_idx + 1, total_row_str)

    return "\n".join(lines)


class AnswerGenerator:
    """
    Converts SQL execution results into natural-language answers
    grounded strictly in the SQL Server output with mathematically exact aggregations.
    """

    def __init__(self, qwen_service: QwenService):
        self.qwen_service = qwen_service

    def _analyze_and_compute_metrics(
        self,
        rows: list[dict[str, Any]],
        columns: list[str],
    ) -> tuple[dict[str, Any], str]:
        """
        Calculates exact mathematical totals, averages, min, max, and top contributors
        for all numeric metric columns across the entire query result dataset.
        """
        if not rows or not columns:
            return {}, ""

        dim_cols = [c for c in columns if _detect_column_type(c, rows) == "dimension"]
        primary_dim = dim_cols[0] if dim_cols else columns[0]

        metric_summary: dict[str, Any] = {}
        lines = []
        lines.append(f"- Record Count: {len(rows):,} records across {primary_dim}")

        for col in columns:
            col_type = _detect_column_type(col, rows)
            if col_type == "dimension":
                continue

            decimals = _determine_decimals(rows, col)
            vals = [
                (_to_float(r.get(col)), r.get(primary_dim, f"Row {i+1}"))
                for i, r in enumerate(rows)
                if r.get(col) is not None
            ]

            if not vals:
                continue

            raw_nums = [v[0] for v in vals]
            col_sum = sum(raw_nums)
            col_count = len(raw_nums)
            col_mean = col_sum / col_count if col_count > 0 else 0.0

            vals_sorted = sorted(vals, key=lambda x: x[0], reverse=True)
            max_val, max_entity = vals_sorted[0]
            min_val, min_entity = vals_sorted[-1]

            is_int_count = _is_integer_count_col(col)
            formatted_sum = f"{int(round(col_sum)):,}" if is_int_count else _format_metric_val(col_sum, 2)
            formatted_mean = f"{int(round(col_mean)):,}" if is_int_count else _format_metric_val(col_mean, 2)

            metric_summary[col] = {
                "type": col_type,
                "decimals": 0 if is_int_count else 2,
                "sum": col_sum,
                "mean": col_mean,
                "min_val": min_val,
                "min_entity": min_entity,
                "max_val": max_val,
                "max_entity": max_entity,
                "formatted_sum": formatted_sum,
                "formatted_mean": formatted_mean,
            }

            col_label = re.sub(r"([a-z])([A-Z])", r"\1 \2", col).replace("_", " ").title()

            if len(rows) == 1:
                val_formatted = formatted_sum
                lines.append(f"- {col_label}: {val_formatted} ({primary_dim}: {max_entity})")
            elif col_type == "additive":
                lines.append(
                    f"- Total {col_label}: {formatted_sum} (Exact mathematical sum of all {len(rows)} records)"
                )
                max_pct = (max_val / col_sum * 100) if col_sum > 0 else 0
                max_formatted = f"{int(round(max_val)):,}" if is_int_count else _format_metric_val(max_val, 2)
                lines.append(
                    f"  * Highest {primary_dim}: {max_entity} with {max_formatted} ({max_pct:.2f}% of total)"
                )
                if len(vals_sorted) >= 5:
                    top5_sum = sum(v[0] for v in vals_sorted[:5])
                    top5_pct = (top5_sum / col_sum * 100) if col_sum > 0 else 0
                    top5_names = ", ".join(str(v[1]) for v in vals_sorted[:5])
                    top5_formatted = f"{int(round(top5_sum)):,}" if is_int_count else _format_metric_val(top5_sum, 2)
                    lines.append(
                        f"  * Top 5 Combined: {top5_formatted} ({top5_pct:.2f}% of total) [{top5_names}]"
                    )
                min_formatted = f"{int(round(min_val)):,}" if is_int_count else _format_metric_val(min_val, 2)
                lines.append(
                    f"  * Lowest {primary_dim}: {min_entity} with {min_formatted}"
                )
                lines.append(
                    f"  * Average per {primary_dim}: {formatted_mean}"
                )
            else:
                lines.append(
                    f"- Average {col_label}: {formatted_mean}"
                )
                max_formatted = f"{int(round(max_val)):,}" if is_int_count else _format_metric_val(max_val, 2)
                lines.append(
                    f"  * Highest {primary_dim}: {max_entity} with {max_formatted}"
                )
                min_formatted = f"{int(round(min_val)):,}" if is_int_count else _format_metric_val(min_val, 2)
                lines.append(
                    f"  * Lowest {primary_dim}: {min_entity} with {min_formatted}"
                )

        summary_str = "\n".join(lines)
        return metric_summary, summary_str

    def _format_markdown_table(
        self,
        columns: list[str],
        rows: list[dict[str, Any]],
        max_rows: int = 50,
        metric_summary: dict[str, Any] | None = None,
    ) -> str:
        """Format rows into a clean, complete markdown table with verified Total footer row."""
        if not rows or not columns:
            return ""
        cols_to_show = columns[:8]
        header = "| " + " | ".join(cols_to_show) + " |"
        separator = "| " + " | ".join(["---"] * len(cols_to_show)) + " |"
        table_rows = []
        for r in rows[:max_rows]:
            row_vals = []
            for c in cols_to_show:
                v = r.get(c)
                if v is None:
                    row_vals.append("-")
                elif _detect_column_type(c, rows) != "dimension" and _is_numeric(v):
                    if _is_integer_count_col(c):
                        row_vals.append(f"{int(round(_to_float(v))):,}")
                    else:
                        row_vals.append(_format_metric_val(_to_float(v), 2))
                else:
                    row_vals.append(str(v).replace("\n", " ").replace("|", "/"))
            table_rows.append("| " + " | ".join(row_vals) + " |")

        # Append verified Total row if metric_summary is provided and >= 2 rows
        if metric_summary and len(rows) >= 2:
            has_additive = any(
                metric_summary.get(c, {}).get("type") == "additive" for c in cols_to_show
            )
            if has_additive:
                total_cells = []
                for idx, c in enumerate(cols_to_show):
                    if idx == 0:
                        total_cells.append("**Total**")
                    elif c in metric_summary:
                        info = metric_summary[c]
                        val_str = info["formatted_sum"] if info["type"] == "additive" else info["formatted_mean"]
                        total_cells.append(f"**{val_str}**")
                    else:
                        total_cells.append("-")
                table_rows.append("| " + " | ".join(total_cells) + " |")

        return "\n".join([header, separator] + table_rows)

    def generate_answer(
        self,
        question: str,
        contextualized_question: str,
        sql: str,
        execution_result: dict[str, Any],
        intent: str = "",
    ) -> str:
        """
        Generate natural language answer from database query results
        grounded strictly in SQL Server output with mathematically exact calculations.
        Uses deterministic formatting so response claims remain tied to returned rows.
        """
        rows = execution_result.get("rows", [])
        row_count = execution_result.get("row_count", len(rows))
        columns = execution_result.get("columns", [])

        if not execution_result.get("success", False):
            err_msg = execution_result.get("message", "Unknown error")
            return f"I encountered an issue executing the database query: {err_msg}"

        if row_count == 0 or not rows:
            return "No matching data was found for the requested criteria."

        # Compute exact mathematical aggregations in Python
        metric_summary, metrics_text = self._analyze_and_compute_metrics(rows, columns)

        # ------------------------------------------------------
        # FAST-PATH 1: Single Scalar Metric Result (0ms latency, 0 tokens)
        # e.g., "Total Cane Crushing in 2025: 327,428.015"
        # ------------------------------------------------------
        if len(rows) == 1 and len(columns) == 1:
            col = columns[0]
            val = rows[0].get(col)
            is_metric = _detect_column_type(col, rows) != "dimension"
            if is_metric and _is_numeric(val):
                if _is_integer_count_col(col):
                    val_str = f"{int(round(_to_float(val))):,}"
                else:
                    val_str = _format_metric_val(_to_float(val), 2)
            elif isinstance(val, (int, float, Decimal)) and not isinstance(val, bool):
                val_str = _format_metric_val(_to_float(val), 2)
            else:
                val_str = str(val)
            col_display = re.sub(r"([a-z])([A-Z])", r"\1 \2", col).replace("_", " ").title()
            unit_suffix = ""
            c_lower = col.lower()
            if any(w in c_lower for w in ["weight", "qty", "crush", "crushed", "supply", "tonnes"]):
                unit_suffix = " Tonnes"
            elif any(w in c_lower for w in ["extent", "area", "acres"]):
                unit_suffix = " Acres"
            elif any(w in c_lower for w in ["yield"]):
                unit_suffix = " Tonnes/Acre"
            elif any(w in c_lower for w in ["ryot", "farmer", "grower"]):
                unit_suffix = " Ryots"
            elif any(w in c_lower for w in ["plot", "field"]):
                unit_suffix = " Fields"

            return (
                f"**Executive Summary**\n\n"
                f"**{col_display}** is **{val_str}{unit_suffix}**.\n\n"
                f"**Data Summary**\n\n" + f"| Metric | Value |\n"
                f"|---|---:|\n"
                f"| **{col_display}** | **{val_str}{unit_suffix}** |"
            )

        # ------------------------------------------------------
        # FAST-PATH 2: Single Record with <= 4 columns (0ms latency, 0 tokens)
        # ------------------------------------------------------
        if len(rows) == 1 and len(columns) <= 4:
            md_table = self._format_markdown_table(columns, rows, max_rows=1, metric_summary=metric_summary)
            first_r = rows[0]
            summary_items = []
            for c in columns:
                v = first_r.get(c)
                if v is not None:
                    col_label = re.sub(r"([a-z])([A-Z])", r"\1 \2", c).replace("_", " ").title()
                    if _detect_column_type(c, rows) != "dimension" and _is_numeric(v):
                        if _is_integer_count_col(c):
                            v_str = f"{int(round(_to_float(v))):,}"
                        else:
                            v_str = _format_metric_val(_to_float(v), 2)
                    else:
                        v_str = str(v)
                    summary_items.append(f"**{col_label}**: {v_str}")
            summary_text = ", ".join(summary_items)
            return (
                f"**Executive Summary**\n\n"
                f"{summary_text}.\n\n"
                f"**Data Summary**\n\n{md_table}"
            )

        # ------------------------------------------------------
        # 3. Multi-Row Tabular Results: Instant Table Assembly + Compact Executive Summary
        # ------------------------------------------------------
        # Format markdown table in Python directly (0ms)
        # For simple listing queries (<= 4 columns), allow up to 160 rows so full listings (e.g. 146-149 sections) are rendered in full
        max_table_rows = 160 if len(columns) <= 4 and row_count <= 200 else 50
        md_table = self._format_markdown_table(
            columns, rows, max_rows=max_table_rows, metric_summary=metric_summary
        )

        answer_parts = [
            "**Executive Summary**",
            f"A total of **{'at least ' if execution_result.get('truncated') else ''}{row_count:,} records** were returned.",
        ]
        if metrics_text:
            answer_parts.extend(["**Key Metrics & Totals**", metrics_text])
        answer_parts.extend(["**Data Summary**", md_table])
        if execution_result.get("truncated"):
            answer_parts.append(
                f"*(The result set was capped at {row_count:,} rows by the query safety limit.)*"
            )
        elif row_count > max_table_rows:
            answer_parts.append(
                f"*(Showing the first {max_table_rows} of {row_count:,} returned records; all returned rows are available in the interactive table.)*"
            )
        return "\n\n".join(answer_parts)
