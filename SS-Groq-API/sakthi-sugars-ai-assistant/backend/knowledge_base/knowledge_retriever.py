"""
Question-Based Knowledge Retriever for Sakthi Sugars AI Assistant.
Retrieves ONLY the authoritative table, verified relationships, and relevant business rules for a given user question.
Eliminates arbitrary fallbacks and prevents prompt context bloat.
"""

import logging
import re
from typing import Any

from .analytics_kb import get_analytics_knowledge_context
from .business_rules.verified_business_rules import get_relevant_business_rules
from .cane_harvest_report_kb import get_cane_harvest_report_knowledge_context
from .dashboard_knowledge_base import get_dashboard_knowledge_context
from .relationships.table_relationships import get_relationships_for_tables
from .table_registry import TABLE_REGISTRY, get_table_metadata

logger = logging.getLogger(__name__)

_ANALYTICS_KB_KEYWORDS = (
    "analytics",
    "season progress",
    "target achievement",
    "crushing trend",
    "conversion funnel",
    "cane conversion",
    "key insights",
    "division wise performance",
    "division-wise performance",
    "balance area / disposal",
    "disposal type",
    "season performance comparison",
    "variety-wise performance",
    "variety wise performance",
    "crop loan & support",
    "ops spend",
    "cutting charges",
    "transport charges",
    "setts seed value",
    "target gap",
)

_CANE_HARVEST_KB_KEYWORDS = (
    "cane harvest",
    "harvest overview",
    "registration overview",
    "categorisation",
    "harvesting cycle",
    "crop life cycle",
    "farmer retention",
    "farmers run rate",
    "drip registration",
    "nil supplied",
)


class KnowledgeRetriever:
    """
    Intelligent Knowledge Retrieval Service.
    Maps user questions to authoritative database tables using the lightweight Table Registry.
    Loads table-specific knowledge modules on demand.
    """

    def __init__(self, registry: dict[str, dict[str, Any]] | None = None):
        self.registry = registry or TABLE_REGISTRY

    def score_tables_for_question(self, question: str) -> list[tuple[int, str, dict[str, Any]]]:
        """
        Score and rank available tables from the registry based on user question keywords.
        Returns a sorted list of (score, table_id, metadata).
        """
        q_lower = question.lower()
        scored: list[tuple[int, str, dict[str, Any]]] = []

        for table_id, meta in self.registry.items():
            score = 0
            keywords = meta.get("keywords", [])
            topics = meta.get("supported_business_topics", [])

            # Keyword matching
            for kw in keywords:
                if kw in q_lower:
                    score += 8 if " " in kw else 4

            # Topic matching
            for topic in topics:
                clean_topic = topic.replace("_", " ")
                if clean_topic in q_lower:
                    score += 6

            # Domain-specific disambiguation boosts and penalties:
            # 0. Cane Supplied + Extent + Yield -> ALWAYS mis_cms_plotwise_supply!
            if ('yield' in q_lower) and any(k in q_lower for k in ['cane supplied', 'extent', 'crushed', 'plotwise']):
                if table_id == 'mis_cms_plotwise_supply':
                    score += 85
                elif table_id in ['mis_cms_weighment', 'mis_cms_registration']:
                    score = max(0, score - 35)

            # 1. Cane Crushing & Cane Supply -> mis_cms_weighment
            if any(k in q_lower for k in [
                "cane supply", "cane supplied", "total cane supplied", "toal cane supplied",
                "cane crushed", "cane crushing", "total cane crushing", "crushing season",
                "plottype", "supply channel", "broker", "other mills", "oth.mill", "unregistered"
            ]):
                if table_id == "mis_cms_weighment":
                    score += 40
                elif table_id == "mis_cms_plotwise_supply" and not any(k in q_lower for k in ["yield", "spacing", "harvester", "disposal"]):
                    score = max(0, score - 25)

            # 2. Registered Farmers & Registered Extent -> MIS_CMS_Registration
            if any(k in q_lower for k in [
                "registered farmer", "registered farmers", "farmers registered", "farmer registration",
                "how many farmers are registered", "how many farmers registered", "registered in unit",
                "registered area", "registered extent", "cultivated area", "cane extent", "standing crop", "balance area",
                "planting extent", "ratoon extent", "financial year-wise", "seasonal year-wise",
                "seasonal year", "seasonal season", "season-wise extent", "season wise extent",
                "compare financial year", "compare seasonal year"
            ]) or (
                any(k in q_lower for k in ["financial year", "seasonal year", "fy", "sy"]) and
                any(k in q_lower for k in ["extent", "planting", "ratoon", "compare"])
            ):
                if table_id == "mis_cms_registration":
                    score += 45
                elif table_id == "mis_cms_farmer_count" and not any(k in q_lower for k in ["closing", "discontinued", "exit", "active"]):
                    score = max(0, score - 30)

            # 3. Plotwise Yield & Mechanized Harvesting -> MIS_CMS_Plotwise_Supply
            if any(k in q_lower for k in [
                "yield", "average yield", "tonnes per acre", "high yield", "consistently high",
                "harvester_flag", "harvester flag", "mechanized", "mechanised", "4.5 ft", "4.5 feet",
                "sectionwise figures", "cane supplied-extent-avg yield"
            ]):
                if table_id == "mis_cms_plotwise_supply":
                    score += 45

            # 4. Closing Area & Active Farmers -> MIS_CMS_FARMER_COUNT_DATA1
            if any(k in q_lower for k in [
                "closing area", "closing extent", "active farmers", "discontinued farmers", "exit farmers", "new farmers"
            ]):
                if table_id == "mis_cms_farmer_count":
                    score += 50
                elif table_id == "mis_cms_registration" and "standing crop" not in q_lower:
                    score = max(0, score - 20)

            # 5. Rainfall & Weather -> MIS_Rainfall_data
            if any(k in q_lower for k in ["rainfall", "rain", "temperature", "humidity", "weather"]):
                if table_id == "mis_rainfall_data":
                    score += 50

            # 6. Targets -> MIS_CMS_Target_data
            if any(k in q_lower for k in ["planting target", "target vs achievement", "target"]):
                if table_id == "mis_cms_target_data":
                    score += 40

            # 7. Seed Setts -> MIS_CMS_Setts_Supply_Receipt
            if "sett" in q_lower or "seed cane" in q_lower:
                if table_id == "mis_cms_setts_supply_receipt":
                    score += 40

            # 8. Cane Diversion -> MIS_CMS_Cane_Divertion
            if "diversion" in q_lower or "divert" in q_lower:
                if table_id == "mis_cms_cane_diversion":
                    score += 40

            # 9. Plot Disposal & Perished Crop Loss -> MIS_CMS_Plot_DisposalExtent
            if any(k in q_lower for k in ["perished", "crop loss", "local crushing", "jaggery", "otherwise disposal", "odextent"]):
                if table_id == "mis_cms_plot_disposal_extent":
                    score += 45

            # 10. Historical Sugar Recovery Rate -> Annual Report KB
            if any(k in q_lower for k in ["recovery rate", "recovery %", "recovery percentage", "sugar recovery"]):
                if table_id == "historical_sugar_recovery_rate":
                    score += 60

            # 11. Dashboard Area Abstract / Registration Progress
            if any(k in q_lower for k in ["area abstract", "left over cane", "plot over / harvested", "cane review report"]):
                if table_id == "mis_cms_registration":
                    score += 50
            if "registration progress" in q_lower:
                if table_id == "mis_cms_target_data":
                    score += 45
                elif table_id == "mis_cms_registration":
                    score += 40

            # 12. Cane Harvest Report (Harvest OverView + Registration OverView)
            if any(k in q_lower for k in _CANE_HARVEST_KB_KEYWORDS):
                if table_id == "mis_cms_plotwise_supply":
                    score += 50
                elif table_id == "mis_cms_registration":
                    score += 45

            # 13. Analytics Workspace ('analytics' KB)
            if any(k in q_lower for k in _ANALYTICS_KB_KEYWORDS):
                if table_id in ("mis_cms_registration", "mis_cms_weighment", "mis_cms_plotwise_supply"):
                    score += 35
                elif table_id in ("mis_cms_target_data", "mis_cms_plot_disposal_extent", "trn_date_mst", "mis_cms_setts_supply_receipt"):
                    score += 25
            if "ops spend" in q_lower or "cutting charges" in q_lower or "transport charges" in q_lower:
                if table_id in ("mis_cms_weighment", "mis_cms_setts_supply_receipt"):
                    score += 45
            if "variety" in q_lower and table_id in ("mis_cms_plotwise_supply", "mis_cms_registration"):
                score += 40
            if "crop loan" in q_lower and table_id == "mis_cms_registration":
                score += 45

            if score > 0:
                scored.append((score, table_id, meta))

        scored.sort(key=lambda x: x[0], reverse=True)
        return scored

    def retrieve_for_question(self, question: str) -> dict[str, Any]:
        """
        Select the authoritative primary table and, if genuinely necessary, secondary tables.
        Returns detailed table metadata, column definitions, verified relationships, and relevant business rules.
        """
        q_clean = question.strip()
        scored = self.score_tables_for_question(q_clean)

        # PHASE 7: REMOVE INCORRECT FALLBACK
        # If no table matches with confidence > 0, do NOT default to cane crushing!
        if not scored or scored[0][0] <= 0:
            return {
                "matched": False,
                "confidence": "none",
                "primary_table": None,
                "secondary_tables": [],
                "relationships": [],
                "business_rules": get_relevant_business_rules(q_clean),
                "prompt_context": "No authoritative database table could be confidently determined for this question.",
                "selected_table_ids": [],
            }

        primary_score, primary_id, primary_meta = scored[0]
        selected_table_ids = [primary_id]
        secondary_tables = []

        # Check if secondary table is genuinely required:
        # Multi-table questions (e.g., comparing rainfall and cane supply across seasons)
        q_l = q_clean.lower()
        if "rainfall" in q_l and any(k in q_l for k in ["cane supply", "crushing", "cane crushed", "supply"]):
            for s, tid, meta in scored[1:]:
                if tid in ["mis_rainfall_data", "mis_cms_weighment"] and tid not in selected_table_ids:
                    selected_table_ids.append(tid)
                    secondary_tables.append(meta)

        # Registration with farmer names from weighment
        elif "ryotname" in q_l and primary_id == "mis_cms_registration":
            for s, tid, meta in scored[1:]:
                if tid == "mis_cms_weighment":
                    selected_table_ids.append(tid)
                    secondary_tables.append(meta)

        # Cane age:
        # - Standing crop age is directly in mis_cms_registration (DateOfPlantRatoon)
        # - Plotwise yield/slabs is in mis_cms_plotwise_supply (DateOfPlantRatoon, PlotOverDate)
        # - Cane age at crushing / weighment requires mis_cms_weighment (WeighmentDate) and mis_cms_registration (DateOfPlantRatoon)
        elif any(k in q_l for k in ["cane age", "age of cane", "average age", "ages of", "various ages", "age of crop", "crop age"]):
            if any(k in q_l for k in ["standing", "balance", "unharvested", "registered", "registration"]):
                if "mis_cms_registration" not in selected_table_ids:
                    selected_table_ids.append("mis_cms_registration")
                    meta = get_table_metadata("mis_cms_registration")
                    if meta:
                        secondary_tables.append(meta)
            elif any(k in q_l for k in ["yield", "slab", "plotwise"]):
                if "mis_cms_plotwise_supply" not in selected_table_ids:
                    selected_table_ids.append("mis_cms_plotwise_supply")
                    meta = get_table_metadata("mis_cms_plotwise_supply")
                    if meta:
                        secondary_tables.append(meta)
            else:
                for tid in ["mis_cms_weighment", "mis_cms_registration"]:
                    if tid not in selected_table_ids:
                        selected_table_ids.append(tid)
                        meta = get_table_metadata(tid)
                        if meta:
                            secondary_tables.append(meta)

        # Dashboard Registration Progress requires both MIS_CMS_Target_data and MIS_CMS_Registration
        elif any(k in q_l for k in ["registration progress", "area abstract", "cane review report"]):
            for tid in ["mis_cms_registration", "mis_cms_target_data"]:
                if tid not in selected_table_ids:
                    selected_table_ids.append(tid)
                    meta = get_table_metadata(tid)
                    if meta:
                        secondary_tables.append(meta)

        # Analytics multi-table breakdowns (keep extra tables tight to protect TPM budget)
        if any(k in q_l for k in _ANALYTICS_KB_KEYWORDS):
            extra_tids: list[str] = []
            if any(k in q_l for k in ["conversion funnel", "cane conversion", "target gap", "target achievement"]):
                extra_tids.extend(["mis_cms_registration", "mis_cms_target_data"])
            elif "analytics" in q_l:
                extra_tids.append("mis_cms_registration")
            if any(k in q_l for k in ["division wise", "division-wise", "season performance comparison", "yield"]):
                extra_tids.extend(["mis_cms_registration", "mis_cms_plotwise_supply"])
            if "disposal type" in q_l or "balance area" in q_l or "standing balance" in q_l:
                extra_tids.extend(["mis_cms_registration", "mis_cms_plot_disposal_extent"])
            if "ops spend" in q_l or "setts" in q_l:
                extra_tids.extend(["mis_cms_weighment", "mis_cms_setts_supply_receipt"])
            if "season progress" in q_l:
                extra_tids.append("mis_cms_weighment")
            for tid in extra_tids:
                if tid not in selected_table_ids and len(secondary_tables) < 3:
                    selected_table_ids.append(tid)
                    meta = get_table_metadata(tid)
                    if meta:
                        secondary_tables.append(meta)

        # Retrieve relationships if multiple tables are selected
        relationships = []
        if len(selected_table_ids) > 1:
            relationships = get_relationships_for_tables(selected_table_ids)

        # Retrieve relevant business rules
        business_rules = get_relevant_business_rules(q_clean)

        # Load primary table detailed module metadata
        primary_module = primary_meta.get("module")
        primary_kb_data = getattr(primary_module, "TABLE_METADATA", None) or getattr(primary_module, "KNOWLEDGE_METADATA", {})

        # Build concise, high-signal prompt context
        prompt_context = self._format_prompt_context(
            primary_table=primary_meta,
            primary_kb=primary_kb_data,
            secondary_tables=secondary_tables,
            relationships=relationships,
            business_rules=business_rules,
            question=q_clean,
        )

        return {
            "matched": True,
            "confidence": "high" if primary_score >= 20 else "medium",
            "primary_table": primary_meta,
            "primary_kb_data": primary_kb_data,
            "secondary_tables": secondary_tables,
            "relationships": relationships,
            "business_rules": business_rules,
            "prompt_context": prompt_context,
            "selected_table_ids": selected_table_ids,
        }

    def _format_prompt_context(
        self,
        primary_table: dict[str, Any],
        primary_kb: dict[str, Any],
        secondary_tables: list[dict[str, Any]],
        relationships: list[dict[str, Any]],
        business_rules: list[str],
        question: str,
    ) -> str:
        """
        Format retrieved knowledge into a clean, concise string for the LLM prompt.
        Ensures the LLM receives ONLY relevant information.
        """
        lines = ["=== AUTHORITATIVE BUSINESS KNOWLEDGE ==="]

        # Primary Table
        full_name = primary_table.get("full_table_name", primary_table.get("table_id"))
        lines.append(f"\nPRIMARY SOURCE TABLE: {full_name}")
        lines.append(f"Purpose: {primary_kb.get('purpose', primary_table.get('short_purpose', ''))}")

        q_lower = question.lower()

        # Metrics: Intelligently select relevant metrics matching question keywords
        metrics = primary_kb.get("verified_metrics", {})
        if metrics:
            lines.append("Verified Metric Definitions:")
            rel_metrics = {}
            for m_name, m_expr in metrics.items():
                m_words = m_name.replace("_", " ").lower().split()
                if any(w in q_lower for w in m_words if len(w) > 3) or (
                    ("financial" in q_lower or "fy" in q_lower) and "financial" in m_name
                ) or (
                    ("seasonal" in q_lower or "sy" in q_lower) and "seasonal" in m_name
                ) or (
                    "planting" in q_lower and "planting" in m_name
                ) or (
                    "ratoon" in q_lower and "ratoon" in m_name
                ):
                    rel_metrics[m_name] = m_expr
            if not rel_metrics:
                rel_metrics = dict(list(metrics.items())[:5])
            for m_name, m_expr in rel_metrics.items():
                lines.append(f"  - {m_name.replace('_', ' ').title()}: {m_expr}")

        # Aggregation Rules: Prioritize rules matching the specific query domain
        agg_rules = primary_kb.get("aggregation_rules", [])
        if agg_rules:
            lines.append("Aggregation Rules:")
            rel_aggs = [
                ar for ar in agg_rules
                if (("financial" in q_lower or "fy" in q_lower) and "FINANCIAL YEAR" in ar) or
                   (("seasonal" in q_lower or "sy" in q_lower) and "SEASONAL YEAR" in ar) or
                   (("balance" in q_lower or "standing" in q_lower) and "BALANCE AREA" in ar) or
                   ("drip" in q_lower and "DRIP" in ar)
            ]
            if not rel_aggs:
                rel_aggs = agg_rules[:3]
            for ar in rel_aggs[:3]:
                lines.append(f"  - {ar}")

        # Common Pitfalls / Mistakes: Include domain-specific pitfalls
        mistakes = primary_kb.get("common_mistakes", [])
        if mistakes:
            lines.append("Pitfalls to Avoid:")
            rel_mistakes = [
                m for m in mistakes
                if (("financial" in q_lower or "seasonal" in q_lower or "fy" in q_lower or "sy" in q_lower) and ("FINANCIAL" in m or "SEASONAL" in m or "NULL" in m))
            ]
            if not rel_mistakes:
                rel_mistakes = mistakes[:3]
            for m in rel_mistakes[:3]:
                lines.append(f"  - {m}")

        # SQL Examples: Intelligently select relevant examples matching question keywords
        sql_examples = primary_kb.get("sql_examples", [])
        if sql_examples:
            lines.append("Verified SQL Pattern Examples:")
            rel_examples = []
            for ex in sql_examples:
                desc_l = ex["description"].lower()
                if (("financial" in q_lower or "fy" in q_lower) and ("financial" in desc_l or "fy" in desc_l)) or \
                   (("seasonal" in q_lower or "sy" in q_lower) and ("seasonal" in desc_l or "sy" in desc_l)) or \
                   ("compare" in q_lower and "compare" in desc_l) or \
                   ("drip" in q_lower and "drip" in desc_l) or \
                   ("division" in q_lower and "division" in desc_l) or \
                   ("unit" in q_lower and "unit" in desc_l):
                    rel_examples.append(ex)
            if not rel_examples:
                rel_examples = sql_examples[:2]
            for ex in rel_examples[:2]:
                lines.append(f"  - {ex['description']}:\n    {ex['sql']}")

        # Secondary Tables & Relationships
        if secondary_tables:
            lines.append("\nSECONDARY REQUIRED TABLES:")
            for st in secondary_tables:
                st_name = st.get("full_table_name", st.get("table_id"))
                lines.append(f"  - {st_name}: {st.get('short_purpose', '')}")

        if relationships:
            lines.append("\nVERIFIED RELATIONSHIPS & JOINS:")
            for rel in relationships:
                lines.append(f"  - Between {rel.get('table_a')} and {rel.get('table_b')}:")
                lines.append(f"    Join Condition: {rel.get('join_condition')}")
                if rel.get("granularity_warning"):
                    lines.append(f"    WARNING: {rel.get('granularity_warning')}")
                if rel.get("example_cte"):
                    lines.append(f"    Recommended CTE Pattern:\n    {rel.get('example_cte')}")
        else:
            lines.append("\nSINGLE-TABLE QUERY DIRECTIVE: All requested information is available in the primary table. DO NOT add any JOIN!")

        # Selected Business Rules
        if business_rules:
            lines.append("\nAPPLICABLE BUSINESS RULES:")
            for br in business_rules:
                lines.append(br.strip())

        if any(
            k in q_lower
            for k in [
                "area abstract",
                "registration progress",
                "left over cane",
                "cane review report",
                "achieved %",
                "dashboard knowledge",
            ]
        ):
            lines.append("\n" + get_dashboard_knowledge_context())

        if any(k in q_lower for k in _CANE_HARVEST_KB_KEYWORDS):
            lines.append("\n" + get_cane_harvest_report_knowledge_context())

        if any(k in q_lower for k in _ANALYTICS_KB_KEYWORDS):
            lines.append("\n" + get_analytics_knowledge_context())

        return "\n".join(lines)


# Singleton instance
knowledge_retriever = KnowledgeRetriever()

