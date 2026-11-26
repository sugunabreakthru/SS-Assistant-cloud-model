"""
Automatic Visualization Selector for Sakthi Sugars AI Assistant.
Selects appropriate ECharts visualizations based on query results, schema, and domain rules.
"""

from datetime import date, datetime, time
from decimal import Decimal
import logging
import re
from typing import Any, Optional

logger = logging.getLogger(__name__)


def sanitize_data_for_json(data: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Safely converts database query rows containing Decimals, datetimes, dates,
    UUIDs, and bytes into JSON-serializable Python types (float, int, str).
    """
    if not data:
        return []

    sanitized = []
    for row in data:
        clean_row = {}
        for k, v in row.items():
            if isinstance(v, Decimal):
                # Convert Decimal to float or int
                clean_row[k] = int(v) if v % 1 == 0 else float(v)
            elif isinstance(v, (datetime, date)):
                clean_row[k] = v.isoformat()
            elif isinstance(v, time):
                clean_row[k] = v.strftime("%H:%M:%S")
            elif isinstance(v, bytes):
                clean_row[k] = v.hex()
            elif v is None:
                clean_row[k] = None
            else:
                clean_row[k] = v
        sanitized.append(clean_row)
    return sanitized


class ChartSelector:
    """
    Evaluates SQL query results and selects the optimal Apache ECharts visualization.
    """

    # Domain keywords for unit recognition
    METRIC_UNIT_MAP = {
        # Crushing / Weight
        "crush": "Tonnes",
        "weight": "Tonnes",
        "tare": "Tonnes",
        "net": "Tonnes",
        "tonne": "Tonnes",
        "qty": "Tonnes",
        "divert": "Tonnes",
        "sett": "Tonnes",
        # Area / Extent
        "extent": "Acres",
        "area": "Acres",
        "acre": "Acres",
        "bal_extent": "Acres",
        # Yield
        "yield": "Tonnes/Acre",
        # Rainfall / Weather
        "rain": "cms",
        "temp": "°C",
        "humid": "%",
        # Sugar Recovery
        "recovery": "%",
        "recovery rate": "%",
        # Financial / Subsidies
        "amount": "₹",
        "subs": "₹",
        "rate": "₹/Tonne",
        "cost": "₹",
        "price": "₹",
        # Counts
        "count": "Farmers",
        "farmer": "Farmers",
        "ryot": "Farmers",
        "plot": "Plots",
        "nos": "Count",
        "field": "Fields",
        "pct": "%",
        "percent": "%",
        "share": "%",
    }

    # Temporal column patterns
    TEMPORAL_PATTERNS = [
        r"date", r"year", r"yr", r"month", r"mnth", r"monname", r"season", r"day",
        r"rep_date", r"weighmentdate", r"registereddate", r"target_date", r"fy_code",
        r"docdate", r"period"
    ]

    # Identifier / Non-categorical patterns to avoid grouping on raw IDs
    ID_PATTERNS = [
        r"_uid$", r"^id$", r"plotm_uid", r"ryotm_uid", r"croploan", r"docno",
        r"vehicleno"
    ]

    @staticmethod
    def is_chart_explicitly_requested(question: str) -> bool:
        """
        Check if the user explicitly requested a chart, graph, plot, or visualization.
        """
        if not question:
            return False
        q_lower = question.lower()
        chart_keywords = [
            "chart", "bar chart", "line chart", "pie chart", "doughnut chart",
            "gauge chart", "graph", "plot", "visualize", "visualization",
            "visualise", "trend chart", "dashboard", "graphical", "diagram",
            "scatterplot", "histogram"
        ]
        return any(k in q_lower for k in chart_keywords)

    def _detect_question_intent(self, question: str) -> dict[str, bool]:
        """
        Extracts semantic visualization intent directly from the user's question keywords.
        """
        q_l = question.lower() if question else ""
        return {
            # Line / Trend / Time-series
            "wants_line": any(k in q_l for k in [
                "line chart", "line graph", "trend", "trends", "timeline",
                "progression", "over time", "over the years", "over seasons",
                "season wise", "season-wise", "monthly", "month-wise", "month wise",
                "daily", "day-wise", "historical", "trajectory"
            ]),
            # Pie / Doughnut / Distribution / Share
            "wants_pie": any(k in q_l for k in [
                "pie chart", "pie", "doughnut", "doughnut chart", "donut",
                "share", "percentage", "percent", "pct", "proportion",
                "distribution", "breakdown", "composition", "ratio", "contribution"
            ]),
            # Ranking / Horizontal Bar / Top N / Lowest
            "wants_ranking": any(k in q_l for k in [
                "rank", "ranking", "top", "highest", "lowest", "bottom",
                "leading", "best", "worst", "maximum", "minimum", "horizontal bar",
                "ascending", "descending"
            ]),
            # Comparison / Grouped / Stacked
            "wants_comparison": any(k in q_l for k in [
                "compare", "comparison", "versus", " vs ", "against",
                "grouped bar", "stacked bar", "plant vs ratoon", "plant and ratoon",
                "actual vs target", "target vs actual", "difference"
            ]),
            # Explicit Bar
            "wants_bar": any(k in q_l for k in [
                "bar chart", "bar graph", "column chart", "vertical bar"
            ]),
            # Heatmap
            "wants_heatmap": any(k in q_l for k in [
                "heatmap", "heat map", "matrix", "grid"
            ]),
            # Gauge
            "wants_gauge": any(k in q_l for k in [
                "gauge", "target vs achievement", "achievement rate", "target achievement"
            ]),
        }

    def select(
        self,
        question: str,
        sql: str | None,
        rows: list[dict[str, Any]],
        columns: list[str],
        intent: str = "",
        force: bool = True,
    ) -> Optional[dict[str, Any]]:
        """
        Analyze the query results and determine the best visualization that accurately
        matches the question keywords, data structure, and business semantics.
        """
        if not rows or not columns:
            return None

        # UNLESS force=True (triggered by on-demand "Show Charts" or answer tab).
        if not force and not self.is_chart_explicitly_requested(question):
            return None

        # Clean rows
        clean_rows = sanitize_data_for_json(rows)
        row_count = len(clean_rows)

        # Categorize columns
        col_types = self._analyze_columns(clean_rows, columns)
        numeric_cols = col_types["numeric"]
        temporal_cols = col_types["temporal"]
        category_cols = col_types["categorical"]

        # If there are NO numeric columns at all, cannot create a chart
        if not numeric_cols:
            return None

        q_lower = question.lower() if question else ""
        title = self._generate_title(question, intent)
        intents = self._detect_question_intent(question)

        # =====================================================================
        # SCENARIO 1: Target vs Achievement (Actual vs Target)
        # -> Gauge (1 row or explicit gauge) or Grouped Bar (multiple rows)
        # =====================================================================
        target_col = next((c for c in numeric_cols if "target" in c.lower()), None)
        actual_col = next((c for c in numeric_cols if any(k in c.lower() for k in ["actual", "achieve", "crush", "extent", "plant", "ratoon", "qty", "weight"]) and c != target_col), None)

        if target_col and actual_col and (row_count == 1 or intents["wants_gauge"] or "target" in q_lower or "achieve" in q_lower):
            if row_count == 1 or intents["wants_gauge"]:
                target_val = float(clean_rows[0].get(target_col) or 0)
                actual_val = float(clean_rows[0].get(actual_col) or 0)
                unit = self._infer_unit(actual_col)
                pct = round((actual_val / target_val * 100), 1) if target_val > 0 else 0
                return {
                    "type": "gauge",
                    "title": title or "Target vs Achievement",
                    "actualKey": actual_col,
                    "targetKey": target_col,
                    "actualValue": actual_val,
                    "targetValue": target_val,
                    "achievementPercent": pct,
                    "unit": unit,
                    "data": clean_rows,
                    "suggestedTypes": ["gauge", "bar", "table"],
                }
            elif category_cols:
                cat_col = category_cols[0]
                unit = self._infer_unit(actual_col)
                return {
                    "type": "grouped_bar",
                    "title": title,
                    "xKey": cat_col,
                    "categoryKey": cat_col,
                    "yKeys": [actual_col, target_col],
                    "unit": unit,
                    "xAxisLabel": self._format_label(cat_col),
                    "yAxisLabel": unit,
                    "suggestedTypes": ["grouped_bar", "bar", "table"],
                    "data": clean_rows,
                }

        # =====================================================================
        # SCENARIO 2: Single Row Result (row_count == 1)
        # -> KPI Cards / Summary Metric
        # Works for ANY single row (whether pure aggregate or single entity like 1 division/farmer/unit)
        # =====================================================================
        if row_count == 1:
            kpi_metrics = []
            entity_val = None
            entity_label = None

            if category_cols:
                cat_col = category_cols[0]
                entity_val = clean_rows[0].get(cat_col)
                entity_label = self._format_label(cat_col)

            for col in numeric_cols:
                val = clean_rows[0].get(col)
                if val is not None:
                    unit = self._infer_unit(col)
                    kpi_metrics.append({
                        "label": self._format_label(col),
                        "value": val,
                        "unit": unit,
                        "key": col,
                    })

            if kpi_metrics:
                return {
                    "type": "kpi",
                    "title": title,
                    "entity": str(entity_val) if entity_val is not None else None,
                    "entityLabel": entity_label,
                    "metrics": kpi_metrics,
                    "data": clean_rows,
                    "columns": columns,
                    "suggestedTypes": ["kpi", "table"],
                }

        # =====================================================================
        # SCENARIO 3: Heatmap Matrix (Explicit Heatmap or Year x Month Rainfall)
        # =====================================================================
        if intents["wants_heatmap"] or (len(temporal_cols) >= 2 or (temporal_cols and len(category_cols) >= 1)):
            if intents["wants_heatmap"] or (len(numeric_cols) == 1 and row_count >= 12 and any("month" in c.lower() for c in (temporal_cols + category_cols)) and any("year" in c.lower() or "division" in c.lower() for c in (temporal_cols + category_cols))):
                x_dim = temporal_cols[0] if temporal_cols else category_cols[0]
                other_dims = [c for c in (temporal_cols + category_cols) if c != x_dim]
                if other_dims:
                    y_dim = other_dims[0]
                    val_col = numeric_cols[0]
                    unit = self._infer_unit(val_col)
                    return {
                        "type": "heatmap",
                        "title": title,
                        "xKey": x_dim,
                        "yKey": y_dim,
                        "valueKey": val_col,
                        "categoryKey": x_dim,
                        "unit": unit,
                        "suggestedTypes": ["heatmap", "line", "grouped_bar", "table"],
                        "data": clean_rows,
                    }

        # =====================================================================
        # SCENARIO 4: User Explicitly Requested Line / Trend OR Temporal Progression
        # (Exclude if user explicitly asked for comparison or ranking)
        # =====================================================================
        all_group_cols = temporal_cols + category_cols
        if intents["wants_line"] or (temporal_cols and row_count >= 3 and not intents["wants_bar"] and not intents["wants_pie"] and not intents["wants_comparison"] and not intents["wants_ranking"]):
            # Case 4A: Multi-Series Line (e.g. Unit x Season or Division x Month)
            if len(all_group_cols) >= 2 and len(numeric_cols) == 1:
                time_col = temporal_cols[0] if temporal_cols else all_group_cols[0]
                series_col = next((c for c in all_group_cols if c != time_col), all_group_cols[1])
                val_col = numeric_cols[0]
                unit = self._infer_unit(val_col)
                return {
                    "type": "multi_line",
                    "title": title,
                    "xKey": time_col,
                    "yKey": val_col,
                    "categoryKey": time_col,
                    "valueKey": val_col,
                    "seriesKey": series_col,
                    "unit": unit,
                    "xAxisLabel": self._format_label(time_col),
                    "yAxisLabel": unit,
                    "suggestedTypes": ["multi_line", "grouped_bar", "line", "table"],
                    "data": clean_rows,
                }

            # Case 4B: Single Line (1 Dimension + 1 Metric)
            dim_col = temporal_cols[0] if temporal_cols else (category_cols[0] if category_cols else columns[0])
            val_col = numeric_cols[0]
            unit = self._infer_unit(val_col)
            return {
                "type": "line",
                "title": title,
                "xKey": dim_col,
                "yKey": val_col,
                "categoryKey": dim_col,
                "valueKey": val_col,
                "unit": unit,
                "xAxisLabel": self._format_label(dim_col),
                "yAxisLabel": unit,
                "suggestedTypes": ["line", "bar", "table"],
                "data": clean_rows,
            }

        # =====================================================================
        # SCENARIO 5: User Explicitly Requested Pie / Doughnut OR Proportional Breakdown
        # (e.g. "variety wise distribution", "share by unit", "doughnut chart")
        # =====================================================================
        cat_for_pie = category_cols[0] if category_cols else (temporal_cols[0] if temporal_cols else None)
        if cat_for_pie and len(numeric_cols) == 1 and not intents["wants_ranking"]:
            val_col = numeric_cols[0]
            unit = self._infer_unit(val_col)
            is_variety_or_crop = any(k in cat_for_pie.lower() for k in ["variety", "crop", "plant", "ratoon", "supply", "harvest"])

            if intents["wants_pie"] or (is_variety_or_crop and 2 <= row_count <= 8 and not intents["wants_bar"] and not intents["wants_line"]):
                pie_data = clean_rows
                # For large sets (e.g. 15+ varieties), keep top 8 and aggregate remaining as Others
                if row_count > 10:
                    sorted_rows = sorted(clean_rows, key=lambda r: float(r.get(val_col) or 0), reverse=True)
                    top_rows = sorted_rows[:8]
                    others_sum = sum(float(r.get(val_col) or 0) for r in sorted_rows[8:])
                    others_row = {cat_for_pie: "Others", val_col: round(others_sum, 2)}
                    pie_data = top_rows + [others_row]

                return {
                    "type": "doughnut",
                    "title": title,
                    "nameKey": cat_for_pie,
                    "valueKey": val_col,
                    "xKey": cat_for_pie,
                    "yKey": val_col,
                    "categoryKey": cat_for_pie,
                    "unit": unit,
                    "suggestedTypes": ["doughnut", "bar", "horizontal_bar", "table"],
                    "data": pie_data,
                }

        # =====================================================================
        # =====================================================================
        # SCENARIO 6: Multiple Numeric Measures for a single category / date
        # (e.g. Plant Extent vs Ratoon Extent, or Crushed vs Diverted vs Setts)
        # =====================================================================
        if len(numeric_cols) >= 2 and (category_cols or temporal_cols):
            x_col = category_cols[0] if category_cols else temporal_cols[0]
            unit = self._infer_unit(numeric_cols[0])
            is_breakdown = any(k in q_lower for k in ["breakdown", "composition", "proportion", "share", "diverted", "stacked"])
            is_explicit_compare = any(k in q_lower for k in ["compare", "comparison", "difference", "versus", " vs "])
            is_stacked = is_breakdown or (any(k in q_lower for k in ["plant vs ratoon", "plant and ratoon"]) and not is_explicit_compare)
            chart_type = "grouped_bar" if (is_explicit_compare and not is_breakdown) else ("stacked_bar" if is_stacked else "grouped_bar")

            return {
                "type": chart_type,
                "title": title,
                "xKey": x_col,
                "categoryKey": x_col,
                "yKeys": numeric_cols,
                "unit": unit,
                "xAxisLabel": self._format_label(x_col),
                "yAxisLabel": unit,
                "isComparison": True,
                "suggestedTypes": [chart_type, "bar", "line", "table"],
                "data": clean_rows,
            }

        # =====================================================================
        # SCENARIO 7: Multi-Series Category + SeriesKey (e.g. Unit x Season Crushing)
        # =====================================================================
        if len(all_group_cols) >= 2 and len(numeric_cols) == 1:
            cat_1 = all_group_cols[0]
            cat_2 = all_group_cols[1]
            val_col = numeric_cols[0]
            unit = self._infer_unit(val_col)

            # Determine xKey and seriesKey (fewer unique values -> seriesKey)
            unique_1 = len(set(r.get(cat_1) for r in clean_rows if r.get(cat_1) is not None))
            unique_2 = len(set(r.get(cat_2) for r in clean_rows if r.get(cat_2) is not None))

            x_key, series_key = (cat_1, cat_2) if unique_1 >= unique_2 else (cat_2, cat_1)

            return {
                "type": "grouped_bar",
                "title": title,
                "xKey": x_key,
                "categoryKey": x_key,
                "yKey": val_col,
                "valueKey": val_col,
                "seriesKey": series_key,
                "unit": unit,
                "xAxisLabel": self._format_label(x_key),
                "yAxisLabel": unit,
                "isComparison": True,
                "suggestedTypes": ["grouped_bar", "stacked_bar", "bar", "table"],
                "data": clean_rows,
            }

        # =====================================================================
        # SCENARIO 8: Ranking / Top N OR Large Category Count (row_count > 8, e.g. 38 divisions)
        # -> Horizontal Bar (Ranking) with descending sort
        # =====================================================================
        cat_col = category_cols[0] if category_cols else (temporal_cols[0] if temporal_cols else columns[0])
        val_col = next((c for c in numeric_cols if c != cat_col), numeric_cols[0] if numeric_cols else columns[0])
        unit = self._infer_unit(val_col)

        is_ranking_request = intents["wants_ranking"] or "rank" in q_lower or "top" in q_lower or "highest" in q_lower or "lowest" in q_lower
        is_large_set = row_count > 8

        # If user explicitly wants vertical bar chart, prioritize it over horizontal
        if intents["wants_bar"] and not intents["wants_ranking"]:
            return {
                "type": "bar",
                "title": title,
                "xKey": cat_col,
                "yKey": val_col,
                "categoryKey": cat_col,
                "valueKey": val_col,
                "unit": unit,
                "xAxisLabel": self._format_label(cat_col),
                "yAxisLabel": unit,
                "isComparison": intents["wants_comparison"] or row_count <= 4,
                "suggestedTypes": ["bar", "horizontal_bar", "table"],
                "data": clean_rows,
            }

        if is_ranking_request or is_large_set:
            # Sort descending for ranking
            sorted_rows = sorted(
                clean_rows,
                key=lambda r: float(r.get(val_col) or 0),
                reverse=not any(k in q_lower for k in ["lowest", "bottom", "minimum", "ascending"])
            )
            return {
                "type": "horizontal_bar",
                "title": title,
                "xKey": cat_col,
                "yKey": val_col,
                "categoryKey": cat_col,
                "valueKey": val_col,
                "unit": unit,
                "xAxisLabel": unit,
                "yAxisLabel": self._format_label(cat_col),
                "suggestedTypes": ["horizontal_bar", "bar", "table"],
                "data": sorted_rows,
            }

        # =====================================================================
        # SCENARIO 9: Standard Vertical Bar Chart (Default for 2-8 categories)
        # =====================================================================
        return {
            "type": "bar",
            "title": title,
            "xKey": cat_col,
            "yKey": val_col,
            "categoryKey": cat_col,
            "valueKey": val_col,
            "unit": unit,
            "xAxisLabel": self._format_label(cat_col),
            "yAxisLabel": unit,
            "isComparison": intents["wants_comparison"] or row_count <= 4,
            "suggestedTypes": ["bar", "horizontal_bar", "doughnut", "table"],
            "data": clean_rows,
        }

    def _analyze_columns(self, rows: list[dict[str, Any]], columns: list[str]) -> dict[str, list[str]]:
        """
        Inspects types and values of columns to partition them into numeric,
        temporal, and categorical.
        """
        numeric = []
        temporal = []
        categorical = []

        for col in columns:
            col_l = col.lower()

            # Check if identifier column to ignore from grouping
            if any(re.search(pat, col_l) for pat in self.ID_PATTERNS):
                continue

            # Check sample non-null values
            sample_vals = [r.get(col) for r in rows if r.get(col) is not None][:10]
            if not sample_vals:
                continue

            # Check temporal
            if any(re.search(pat, col_l) for pat in self.TEMPORAL_PATTERNS) or any(
                isinstance(v, (date, datetime)) or (isinstance(v, str) and re.match(r"^\d{4}-\d{2}", v))
                for v in sample_vals
            ):
                temporal.append(col)
                continue

            # Check numeric
            is_num = all(isinstance(v, (int, float, Decimal)) and not isinstance(v, bool) for v in sample_vals)
            if is_num:
                # If values look like years (e.g., 2024, 2025, 2026), treat as temporal
                is_year_vals = all(isinstance(v, (int, float, Decimal)) and 1990 <= float(v) <= 2100 for v in sample_vals)
                if "season" in col_l or "year" in col_l or "yr" in col_l or is_year_vals:
                    temporal.append(col)
                else:
                    numeric.append(col)
                continue

            # String/Categorical
            categorical.append(col)

        return {
            "numeric": numeric,
            "temporal": temporal,
            "categorical": categorical,
        }

    def _infer_unit(self, col_name: str) -> str:
        """
        Infers the unit of measurement based on column name.
        """
        col_l = col_name.lower()
        for kw, unit in self.METRIC_UNIT_MAP.items():
            if kw in col_l:
                return unit
        return ""

    def _format_label(self, raw_name: str) -> str:
        """
        Converts camelCase or snake_case column name into human readable label.
        """
        if not raw_name:
            return ""
        # Replace underscores
        s = raw_name.replace("_", " ")
        # Insert space before camelCase capitals
        s = re.sub(r"([a-z])([A-Z])", r"\1 \2", s)
        # Custom domain expansions
        s = re.sub(r"\bSNR\b", "Sakthinagar (Unit 1)", s, flags=re.IGNORECASE)
        s = re.sub(r"\bSGA\b", "Sivaganga (Unit 2)", s, flags=re.IGNORECASE)
        s = re.sub(r"\bMOD\b", "Modakurichi (Unit 4)", s, flags=re.IGNORECASE)
        s = re.sub(r"\bqty\b", "Quantity", s, flags=re.IGNORECASE)
        s = re.sub(r"\bbal\b", "Balance", s, flags=re.IGNORECASE)
        s = re.sub(r"\bavg\b", "Average", s, flags=re.IGNORECASE)
        return s.title()

    def _generate_title(self, question: str, intent: str) -> str:
        """
        Generates a concise, informative chart title from the user question.
        """
        # Clean question
        clean = question.strip()
        clean = re.sub(r"^(what is|what are|show me|give me|compare|can you show|list the|display|tell me)\s+", "", clean, flags=re.IGNORECASE)
        clean = clean.rstrip("?.")
        if clean:
            return clean[0].upper() + clean[1:]
        return intent or "Sakthi Sugars Business Intelligence"


# Singleton instance
chart_selector = ChartSelector()


def select_visualization(
    question: str,
    sql: str | None,
    rows: list[dict[str, Any]],
    columns: list[str],
    intent: str = "",
    force: bool = True,
) -> Optional[dict[str, Any]]:
    """
    Convenience functional wrapper for chart selection.
    """
    return chart_selector.select(
        question=question,
        sql=sql,
        rows=rows,
        columns=columns,
        intent=intent,
        force=force,
    )
