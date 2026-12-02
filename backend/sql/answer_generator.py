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
    "plottype", "dripflag", "yieldslab", "age", "status",
    "slaborder", "categoryorder", "sortorder", "displayorder", "orderno",
    "monthno", "monthnum", "quarterno", "quarternum", "weekno", "weeknum",
    "dayno", "daynum", "sno", "srno", "slno", "rownum", "rownumber", "seq", "seqno", "sequence",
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
    if val is None or isinstance(val, bool):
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
    if (
        col_clean in NON_METRIC_EXACT
        or col_clean.endswith("uid")
        or (col_clean.endswith("id") and not col_clean.endswith("paid"))
        or (col_clean.endswith("order") and not col_clean.endswith(("orderqty", "orderamount")))
        or col_clean.endswith(("monthno", "monthnum", "slaborder", "categoryorder", "sortorder", "rownum", "srno", "slno", "slab"))
    ):
        return "dimension"

    if any(k in col_clean for k in [
        "id", "uid", "plotno", "farmerno", "ryotno", "vehicleno", "date",
        "year", "yr", "season", "month", "week", "day", "code", "shift", "token", "fy",
    ]):
        # Allow explicit duration/count columns like AvgAgeInDays or TotalDays only if not calendar dimensions
        if not any(k in col_clean for k in ["days", "daycount", "raindays", "activedays"]):
            return "dimension"

    # Non-numeric text columns are ALWAYS dimensions, regardless of column-name substrings
    non_null_count = sum(1 for r in rows if r.get(col) is not None)
    if non_null_count == 0:
        return "dimension"
    numeric_count = sum(1 for r in rows if _is_numeric(r.get(col)))
    if numeric_count < non_null_count * 0.5:
        return "dimension"

    # Numeric column: classify as ratio/average/non-summable vs additive
    if any(
        k in col_clean
        for k in [
            "yield", "rate", "pct", "percent", "percentage", "recovery",
            "average", "avg", "ratio", "perfarmer", "peracre", "perplot", "mean",
            "distance", "km", "spacing", "age", "median", "minextent", "maxextent", "leastextent",
        ]
    ) or "_per_" in col.lower():
        return "ratio"

    return "additive"


def _is_integer_count_col(col: str) -> bool:
    """Check if a column is purely an integer count of discrete items or days."""
    c = col.lower()
    non_count_markers = [
        "extent", "qty", "weight", "ton", "yield", "rate", "pct", "percent",
        "distance", "km", "spacing", "area", "size", "avg", "mean", "ratio",
        "score", "gap", "amount", "loan", "cost", "price", "rainfall", "cms",
    ]
    if any(k in c for k in ["count", "record_count", "nos", "noof", "number", "numbers", "days", "ageindays", "agedays"]) and "month" not in c:
        return not any(m in c for m in ["avg", "mean", "pct", "percent", "ratio"])
    if any(k in c for k in ["ryot", "farmer", "grower", "plot", "field", "village", "section"]) and not any(k in c for k in non_count_markers):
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


_SORT_OR_INDEX_COLS = {
    "slaborder", "categoryorder", "sortorder", "displayorder", "orderno",
    "monthno", "monthnum", "quarterno", "quarternum", "weekno", "weeknum",
    "dayno", "daynum", "sno", "srno", "slno", "rownum", "rownumber", "seq", "seqno", "sequence",
}

_ENTITY_ID_MARKERS = ("ryot", "farmer", "grower", "plot", "field", "village", "vehicleno", "uid", "no")

_CONCEPT_SPECS: list[tuple[str, str, str, str]] = [
    # (concept_name, question_pattern, col_include_pattern, col_exclude_pattern)
    (
        "target_gap",
        r"\b(?:target\w*|achiev\w*|gap|shortfall|deficit|variance)\b",
        r"(?:target|gap|achiev|shortfall|variance|registeredextent)",
        r"(?:yield)",
    ),
    (
        "balance_area",
        r"\b(?:standing\s+crop|standing\s+balance|balance\s+area|bal_?extent|unharvested|pending\s+harvest\s+balance)\b",
        r"(?:balance|standing|balextent|unharvested)",
        r"(?:closing|target|yield)",
    ),
    (
        "yield",
        r"\b(?:yield\w*|tonnes\s*per\s*acre|t/acre|tpa|productivity)\b",
        r"(?:yield|tonnesperacre|tperacre|productivity)",
        r"",
    ),
    (
        "crushing_supply",
        r"\b(?:crush\w*|suppl\w*|weigh\w*|tonnes?|mt|deliver\w*|receipts?|net\s*weight|production|produced|cane\s+received)\b",
        r"(?:crush|suppl|weight|qty|tonnes|mt|receipt)",
        r"(?:yield|avg|pct|percent|ratio|mechani|manual|extent|area)",
    ),
    (
        "extent_area",
        r"\b(?:extent|area|acres?|acreage|cultivated|planted|closing|opening|farm\s*size|holding)\b",
        r"(?:extent|area|acre|closing|opening|size|holding)",
        r"(?:target|balance|standing|yield|pct|percent|mechani|manual)",
    ),
    (
        "farmer_count",
        r"\b(?:farmers?|ryots?|growers?|nos\.?|how\s+many\s+(?:farmers|ryots|growers)|active\s+farmers|discontinued|exit\s+farmers|split\s*up)\b",
        r"(?:farmer|ryot|grower|closingnos|openingnos|noofryot|nooffarmer|active|exit|discontinued|newfarmer)",
        r"(?:yield|extent|area|size|crush|suppl|weight|qty|pct|percent)",
    ),
    (
        "plot_field_count",
        r"\b(?:plots?|fields?|mechani[csz]\w*|machine|manual|harvester\w*|drip|eligib\w*|facilitat\w*|promot\w*)\b",
        r"(?:plot|field|mechani|machine|manual|drip|eligib)",
        r"(?:yield|distance|km|extent|area|weight|crush|suppl)",
    ),
    (
        "distance",
        r"\b(?:distance\w*|lead|km)\b",
        r"(?:distance|km|lead)",
        r"",
    ),
    (
        "age",
        r"\b(?:age|days|old|maturity|duration)\b",
        r"(?:age|days)",
        r"(?:slab)",
    ),
    (
        "rainfall_weather",
        r"\b(?:rain\w*|weather|temperature|temp|humidity)\b",
        r"(?:rain|temp|humidity)",
        r"",
    ),
    (
        "disposal_loss",
        r"\b(?:disposal|disposed|perish\w*|loss|jaggery|setts?|divert\w*|od\s*extent)\b",
        r"(?:disposal|perish|loss|setts|divert|odextent)",
        r"",
    ),
    (
        "loan_spend",
        r"\b(?:loan\w*|spend|cost|amount|subsidy|diesel|rate|financing|price)\b",
        r"(?:loan|spend|cost|amount|subsidy|diesel|rate|price)",
        r"(?:recovery)",
    ),
]


def _col_clean_key(col: str) -> str:
    return re.sub(r"[^a-zA-Z0-9]", "", col).lower()


def _format_col_label(col: str, strip_unit: bool = False) -> str:
    """Format a SQL column alias into a clean, human-readable title without duplicate words."""
    spaced = re.sub(r"([a-z])([A-Z0-9])", r"\1 \2", col)
    spaced = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", spaced)
    spaced = re.sub(r"([0-9])([A-Za-z])", r"\1 \2", spaced)
    spaced = spaced.replace("_", " ")
    spaced = re.sub(r"\s+", " ", spaced).strip()
    label = spaced.title()
    # Normalize common acronyms
    for raw, fixed in [
        ("Fy", "FY"), ("Mt", "MT"), ("Uid", "UID"), ("Km", "km"),
        ("Pct", "%"), ("Avg", "Avg"), ("No Of", "No. of"),
    ]:
        label = re.sub(rf"\b{raw}\b", fixed, label)
    if strip_unit:
        stripped = re.sub(
            r"\s+(?:Tonnes\s+Per\s+Acre|Tonnes/Acre|Tonnes|Acres|MT|km|Days|Months|%|Percentage|Pct)$",
            "",
            label,
            flags=re.IGNORECASE,
        ).strip()
        if stripped:
            label = stripped
    return label


def _infer_unit_suffix(col: str) -> str:
    """Infer clean display unit suffix from column name."""
    c = _col_clean_key(col)
    if any(w in c for w in ["yield", "tonnesperacre", "tperacre", "productivity"]):
        return " Tonnes/Acre"
    if any(w in c for w in ["pct", "percent", "percentage", "recovery"]):
        return "%"
    if any(w in c for w in ["weight", "qty", "crush", "crushed", "supply", "supplied", "tonnes", "divert", "setts"]) and not any(
        x in c for x in ["noof", "count", "plot", "field", "extent", "area", "acre"]
    ):
        return " Tonnes"
    if any(w in c for w in ["extent", "area", "acres", "farmsize"]):
        return " Acres"
    if any(w in c for w in ["distance", "km"]):
        return " km"
    if any(w in c for w in ["ageindays", "agedays", "days"]) and "month" not in c:
        return " days"
    if any(w in c for w in ["agemonths", "ageinmonths", "months"]) and "monthno" not in c:
        return " months"
    if any(w in c for w in ["rainfall", "cms"]):
        return " cm"
    if _is_integer_count_col(col):
        if "ryot" in c:
            return " Ryots"
        if "farmer" in c or "grower" in c:
            return " Farmers"
        if "field" in c:
            return " Fields"
        if "plot" in c:
            return " Plots"
        if "village" in c:
            return " Villages"
        if "section" in c:
            return " Sections"
    return ""


def _format_num_str(val: float, is_int: bool) -> str:
    return f"{int(round(val)):,}" if is_int else _format_metric_val(val, 2)


def _format_value_with_unit(val: float, col: str, is_int: bool) -> str:
    num_str = _format_num_str(val, is_int)
    unit = _infer_unit_suffix(col)
    return f"{num_str}{unit}"


def _clean_prefixed_label(prefix: str, label: str) -> str:
    """Avoid awkward phrases like 'Total Total Extent' or 'Average Avg Yield'."""
    if prefix.lower() == "total":
        cleaned = re.sub(r"^Total\s+", "", label, flags=re.IGNORECASE).strip()
        return f"Total {cleaned or label}"
    if prefix.lower() in ("avg", "average"):
        cleaned = re.sub(r"^(?:Avg|Average)\s+", "", label, flags=re.IGNORECASE).strip()
        return f"Average {cleaned or label}"
    return f"{prefix} {label}".strip()


def _is_ur_division(label: str) -> bool:
    return "ur - division" in str(label).lower() or "ur division" in str(label).lower()


def _pluralize_dim(dim_name: str, count: int) -> str:
    if not dim_name:
        return "records" if count != 1 else "record"
    k = _col_clean_key(dim_name)
    mapping = {
        "division": ("division", "divisions"),
        "divisionname": ("division", "divisions"),
        "section": ("section", "sections"),
        "sectionname": ("section", "sections"),
        "unit": ("unit", "units"),
        "unitcode": ("unit", "units"),
        "locationcd": ("unit", "units"),
        "variety": ("variety", "varieties"),
        "varietyname": ("variety", "varieties"),
        "season": ("season", "seasons"),
        "wgtseason": ("season", "seasons"),
        "financialyear": ("financial year", "financial years"),
        "fy": ("financial year", "financial years"),
        "year": ("year", "years"),
        "monthname": ("month", "months"),
        "month": ("month", "months"),
        "plantspacing": ("planting spacing", "planting spacings"),
        "ageslab": ("age slab", "age slabs"),
        "ryotcategory": ("ryot category", "ryot categories"),
        "supplychannel": ("supply channel", "supply channels"),
        "plottype": ("supply channel", "supply channels"),
        "plantratoon": ("crop type", "crop types"),
        "village": ("village", "villages"),
    }
    if k in mapping:
        return mapping[k][0] if count == 1 else mapping[k][1]
    return "record" if count == 1 else "records"


def _build_row_entity_labels(
    rows: list[dict[str, Any]],
    dim_cols: list[str],
) -> tuple[list[str], str, int]:
    """
    Build concise, unambiguous per-row entity labels across meaningful varying dimensions
    so multi-column breakdowns never collapse to repeated parent values like [SNR, SNR, ...].
    """
    if not rows:
        return [], "records", 0
    if not dim_cols:
        return [f"Row {i + 1}" for i in range(len(rows))], "records", len(rows)

    # Filter out pure sort/index helper columns when human-readable labels exist
    has_month_name = any("monthname" in _col_clean_key(c) for c in dim_cols)
    candidate_dims = []
    for c in dim_cols:
        ck = _col_clean_key(c)
        if ck in _SORT_OR_INDEX_COLS or ck.endswith(("slaborder", "categoryorder", "sortorder", "orderno")):
            continue
        if has_month_name and ck in {"monthno", "monthnum"}:
            continue
        candidate_dims.append(c)
    if not candidate_dims:
        candidate_dims = list(dim_cols)

    # Prefer dimensions that actually vary across rows
    varying_dims = [
        c for c in candidate_dims
        if len({str(r.get(c)) for r in rows if r.get(c) is not None and str(r.get(c)).strip() != ""}) > 1
    ]
    active_dims = varying_dims if varying_dims else candidate_dims

    # Pick noun from the finest-grained varying dim if multiple exist, or first dim if 1
    noun_dim = active_dims[-1] if len(active_dims) <= 2 else active_dims[-1]
    if len(active_dims) == 1:
        noun_dim = active_dims[0]
    elif any("division" in _col_clean_key(c) for c in active_dims) and len(active_dims) > 2:
        noun_dim = "record"

    # Special formatting if MonthName + Season/Year are in active_dims
    month_col = next((c for c in active_dims if "monthname" in _col_clean_key(c)), None)
    year_col = next((c for c in active_dims if _col_clean_key(c) in {"year", "season", "wgtseason", "financialyear", "fy"}), None)

    dims_to_join = active_dims[:3]
    labels: list[str] = []
    for i, r in enumerate(rows):
        if month_col and year_col and len(active_dims) == 2:
            m_val = str(r.get(month_col) or "").strip()
            y_val = str(r.get(year_col) or "").strip()
            lbl = f"{m_val} {y_val}".strip()
        else:
            parts = []
            for c in dims_to_join:
                v = r.get(c)
                if v is not None:
                    s = str(v).strip()
                    if s and s not in parts:
                        parts.append(s)
            lbl = " — ".join(parts) if parts else f"Row {i + 1}"
        labels.append(lbl)

    unique_count = len(set(labels))
    dim_noun = "records" if noun_dim == "record" else _pluralize_dim(noun_dim, len(rows))
    return labels, dim_noun, unique_count


class AnswerGenerator:
    """
    Converts SQL execution results into natural-language answers
    grounded strictly in the SQL Server output with mathematically exact calculations.
    """

    def __init__(self, qwen_service: QwenService):
        self.qwen_service = qwen_service

    @staticmethod
    def _compute_weighted_ratios(
        rows: list[dict[str, Any]],
        metric_summary: dict[str, Any],
    ) -> None:
        """
        Upgrade ratio metrics (AvgYield, Achievement %, Mechanized %) to exact weighted
        averages when their verified additive numerator and denominator columns are present.
        """
        additive_cols = [c for c, info in metric_summary.items() if info["type"] == "additive"]
        if not additive_cols:
            return

        def _find_col(include_kws: tuple[str, ...], exclude_kws: tuple[str, ...] = ()) -> str | None:
            for c in additive_cols:
                ck = _col_clean_key(c)
                if any(k in ck for k in include_kws) and not any(x in ck for x in exclude_kws):
                    return c
            return None

        for col, info in metric_summary.items():
            if info["type"] != "ratio":
                continue
            ck = _col_clean_key(col)
            num_col = None
            den_col = None
            scale = 1.0

            if any(k in ck for k in ("yield", "tonnesperacre", "tperacre")) and not any(x in ck for x in ("mechani", "manual", "gap")):
                num_col = _find_col(("crushed", "canesupplied", "totalqty", "suppl", "crush"), ("extent", "area", "plot", "farmer"))
                den_col = _find_col(("surveyedextent", "caneextent", "totalextent", "extent", "area"), ("target", "balance", "standing", "opening", "closing", "mechani", "manual", "registered"))
                if not den_col:
                    den_col = _find_col(("registeredextent",), ("target",))
            elif "achiev" in ck or ("target" in ck and any(p in ck for p in ("pct", "percent"))):
                num_col = _find_col(("registeredextent", "actualextent", "actualacres", "actual", "achiev"), ("target", "pct", "percent"))
                den_col = _find_col(("targetextent", "targetacres", "target"), ("gap", "achiev", "pct", "percent"))
                scale = 100.0
            elif "mechani" in ck and any(p in ck for p in ("pct", "percent")):
                num_col = _find_col(("mechanizedplot", "mechanisedplot", "machineplot", "mechanizedfield"), ("pct", "percent", "yield"))
                den_col = _find_col(("totalplot", "totalfield"), ("mechani", "manual", "pct", "percent"))
                scale = 100.0

            if not num_col or not den_col:
                continue

            den_sum = metric_summary[den_col]["sum"]
            num_sum = metric_summary[num_col]["sum"]
            if den_sum <= 0:
                continue

            # Verify on sampled rows that num/den * scale matches the SQL ratio column
            matches = 0
            checked = 0
            for r in rows[:25]:
                r_num = r.get(num_col)
                r_den = r.get(den_col)
                r_rat = r.get(col)
                if r_num is None or r_den is None or r_rat is None:
                    continue
                d_val = _to_float(r_den)
                if d_val <= 0:
                    continue
                checked += 1
                calc = (_to_float(r_num) / d_val) * scale
                actual = _to_float(r_rat)
                if abs(calc - actual) <= max(0.5, 0.05 * abs(actual)):
                    matches += 1

            if checked > 0 and matches / checked >= 0.75:
                weighted = (num_sum / den_sum) * scale
                info["mean"] = weighted
                info["formatted_mean"] = (
                    f"{int(round(weighted)):,}" if info["decimals"] == 0 else _format_metric_val(weighted, 2)
                )
                info["is_weighted"] = True
                info["numerator_col"] = num_col
                info["denominator_col"] = den_col

    def _analyze_and_compute_metrics(
        self,
        rows: list[dict[str, Any]],
        columns: list[str],
    ) -> tuple[dict[str, Any], str]:
        """
        Calculates exact mathematical totals, weighted ratios, min, max, and row labels
        for all numeric metric columns across the entire query result dataset.
        """
        if not rows or not columns:
            return {}, ""

        dim_cols = [c for c in columns if _detect_column_type(c, rows) == "dimension"]
        row_labels, dim_noun, unique_entity_count = _build_row_entity_labels(rows, dim_cols)

        metric_summary: dict[str, Any] = {}
        for col in columns:
            col_type = _detect_column_type(col, rows)
            if col_type == "dimension":
                continue

            vals = [
                (_to_float(r.get(col)), row_labels[i])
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
            formatted_sum = _format_num_str(col_sum, is_int_count)
            formatted_mean = _format_num_str(col_mean, is_int_count)

            metric_summary[col] = {
                "type": col_type,
                "decimals": 0 if is_int_count else 2,
                "is_int_count": is_int_count,
                "sum": col_sum,
                "mean": col_mean,
                "min_val": min_val,
                "min_entity": min_entity,
                "max_val": max_val,
                "max_entity": max_entity,
                "has_negative": any(n < 0 for n in raw_nums),
                "vals_sorted": vals_sorted,
                "dim_noun": dim_noun,
                "unique_entity_count": unique_entity_count,
                "formatted_sum": formatted_sum,
                "formatted_mean": formatted_mean,
                "is_weighted": False,
            }

        self._compute_weighted_ratios(rows, metric_summary)
        return metric_summary, ""

    @staticmethod
    def _select_relevant_metrics(
        question: str,
        contextualized_question: str,
        metric_summary: dict[str, Any],
    ) -> tuple[list[str], set[str]]:
        """
        Select ONLY the metric columns relevant to the user's question.
        Returns (ordered_relevant_cols, matched_concepts).
        """
        if not metric_summary:
            return [], set()

        q_text = f"{question or ''} {contextualized_question or ''}".lower()
        # Strip fixed idioms so "standing balance area" or "per acre" does not spuriously trigger general extent_area
        q_for_concepts = re.sub(
            r"\b(?:standing\s+balance\s+area|balance\s+area|tonnes\s+per\s+acre|per\s+acre)\b",
            " ",
            q_text,
        )
        all_cols = list(metric_summary.keys())

        matched_concepts: set[str] = set()
        col_scores: dict[str, int] = {c: 0 for c in all_cols}

        for concept, q_pat, inc_pat, exc_pat in _CONCEPT_SPECS:
            target_q = q_text if concept in ("balance_area", "yield") else q_for_concepts
            if not re.search(q_pat, target_q, re.IGNORECASE):
                continue
            matched_concepts.add(concept)
            for c in all_cols:
                ck = _col_clean_key(c)
                if re.search(inc_pat, ck, re.IGNORECASE):
                    if exc_pat and re.search(exc_pat, ck, re.IGNORECASE):
                        continue
                    col_scores[c] += 10

        # Specificity adjustments:
        # 1. If TotalDistance is present and user just asked "distance", prefer TotalDistance over Plot/Additional sub-distances
        has_total_dist = any("totaldistance" in _col_clean_key(c) for c in all_cols)
        if has_total_dist and "plot distance" not in q_text and "additional distance" not in q_text:
            for c in all_cols:
                ck = _col_clean_key(c)
                if ("plotdistance" in ck or "additionaldistance" in ck) and col_scores[c] > 0:
                    col_scores[c] = 0

        # 2. If user asked "standing balance area" (and not registered/surveyed extent), keep focus on balance
        if "balance_area" in matched_concepts and not re.search(r"\b(registered|surveyed|total\s+extent|extent\s+and)\b", q_text):
            for c in all_cols:
                ck = _col_clean_key(c)
                if "extent" in ck and not any(b in ck for b in ("balance", "standing", "target", "registered")):
                    if col_scores[c] <= 10 and "yield" not in matched_concepts:
                        col_scores[c] = 0

        # Keep only columns that directly matched the question's concepts
        relevant = [c for c in all_cols if col_scores[c] > 0]

        # If nothing matched by keyword (e.g. generic "All divisions", "2025-2026 Season"), pick top 2-3 primary metrics
        if not relevant:
            scored_fallback = []
            for idx, c in enumerate(all_cols):
                info = metric_summary[c]
                ck = _col_clean_key(c)
                prio = 0
                if info["type"] == "additive":
                    prio += 5
                if any(k in ck for k in ("crush", "suppl", "balance", "extent", "yield", "recovery", "target", "gap")):
                    prio += 4
                scored_fallback.append((prio, -idx, c))
            scored_fallback.sort(reverse=True)
            relevant = [c for _, _, c in scored_fallback[:3]]

        return relevant, matched_concepts

    @staticmethod
    def _is_listing_query(
        question: str,
        contextualized_question: str,
        rows: list[dict[str, Any]],
        dim_cols: list[str],
        metric_summary: dict[str, Any],
    ) -> bool:
        """Detect entity/row listing queries (e.g. 'list small farmers...', 'list on-and-off ryots')."""
        if not metric_summary:
            return True
        if len(rows) <= 6:
            return False

        q_text = f"{question or ''} {contextualized_question or ''}".lower()
        has_grouping = bool(re.search(r"\b(division\s*wise|unit\s*wise|section\s*wise|month\s*wise|variety\s*wise|by\s+division|by\s+unit|by\s+month|total|sum|compare)\b", q_text))
        if has_grouping:
            return False

        has_list_verb = bool(re.search(r"^\s*(?:list|show|get|find|who\s+|which\s+(?:ryots|farmers|growers|plots|villages))", q_text))
        if not has_list_verb:
            return False

        first_dim_key = _col_clean_key(dim_cols[0]) if dim_cols else ""
        return any(m in first_dim_key for m in _ENTITY_ID_MARKERS)

    @staticmethod
    def _is_comparison_query(question: str, contextualized_question: str, rows: list[dict[str, Any]]) -> bool:
        if len(rows) == 2:
            return True
        q_text = f"{question or ''} {contextualized_question or ''}".lower()
        return bool(re.search(r"\b(compare|comparison|vs\.?|versus|difference\s+between|previous\s+season|last\s+season)\b", q_text))

    @staticmethod
    def _is_temporal_dim(dim_col: str | None) -> bool:
        if not dim_col:
            return False
        ck = _col_clean_key(dim_col)
        return any(t in ck for t in ("year", "season", "wgtseason", "fy", "financialyear", "month", "date", "period"))

    def _build_executive_summary(
        self,
        question: str,
        contextualized_question: str,
        rows: list[dict[str, Any]],
        columns: list[str],
        dim_cols: list[str],
        metric_summary: dict[str, Any],
        truncated: bool = False,
    ) -> str:
        """
        Generate a concise, question-focused Executive Summary grounded strictly in SQL results.
        Avoids dumping unrequested columns or verbose boilerplate stats.
        """
        row_count = len(rows)
        q_text = f"{question or ''} {contextualized_question or ''}".lower()
        relevant_cols, matched_concepts = self._select_relevant_metrics(
            question, contextualized_question, metric_summary
        )

        # ------------------------------------------------------
        # A. Entity Listing Queries (no aggregate breakdown asked)
        # ------------------------------------------------------
        if self._is_listing_query(question, contextualized_question, rows, dim_cols, metric_summary):
            limit_note = " *(capped at query safety limit)*" if truncated else ""
            if not metric_summary:
                noun = _pluralize_dim(dim_cols[0], row_count) if dim_cols else "records"
                return f"Found **{'at least ' if truncated else ''}{row_count:,}** {noun}{limit_note} (details in the table below)."

            # Mention range & average only for the asked numeric attribute (e.g. farm size or yield)
            primary_col = relevant_cols[0]
            info = metric_summary[primary_col]
            lbl = _format_col_label(primary_col, strip_unit=True)
            is_int = info["is_int_count"]
            min_s = _format_num_str(info["min_val"], is_int)
            max_s = _format_value_with_unit(info["max_val"], primary_col, is_int)
            mean_s = _format_value_with_unit(info["mean"], primary_col, is_int)
            return (
                f"Found **{'at least ' if truncated else ''}{row_count:,}** matching records{limit_note}, "
                f"with **{lbl}** ranging from **{min_s}** to **{max_s}** (average **{mean_s}**)."
            )

        # ------------------------------------------------------
        # B. Two-Row Comparison (e.g. 2024 vs 2025, Machine vs Manual)
        # ------------------------------------------------------
        if row_count == 2 and relevant_cols:
            row_labels, _, _ = _build_row_entity_labels(rows, dim_cols)
            first_dim = dim_cols[0] if dim_cols else None
            is_temp = self._is_temporal_dim(first_dim)
            lines = []
            for col in relevant_cols[:3]:
                info = metric_summary[col]
                is_int = info["is_int_count"]
                lbl = _format_col_label(col, strip_unit=True)
                v0 = _to_float(rows[0].get(col))
                v1 = _to_float(rows[1].get(col))
                l0, l1 = row_labels[0], row_labels[1]
                if is_temp:
                    # Ensure chronological order (earlier -> later) when numeric/year labels allow
                    if l0.isdigit() and l1.isdigit() and int(l0) > int(l1):
                        l0, l1, v0, v1 = l1, l0, v1, v0
                    diff = v1 - v0
                    pct_str = f", **{(diff / v0 * 100):+.2f}%**" if v0 else ""
                    sign = "+" if diff >= 0 else ""
                    diff_s = _format_value_with_unit(diff, col, is_int)
                    v1_s = _format_value_with_unit(v1, col, is_int)
                    v0_s = _format_value_with_unit(v0, col, is_int)
                    lines.append(
                        f"In **{l1}**, **{lbl}** was **{v1_s}** compared to **{v0_s}** in **{l0}** (**{sign}{diff_s}**{pct_str})."
                    )
                else:
                    v0_s = _format_value_with_unit(v0, col, is_int)
                    v1_s = _format_value_with_unit(v1, col, is_int)
                    if info["type"] == "additive" and not info["has_negative"] and info["sum"] > 0:
                        p0 = v0 / info["sum"] * 100
                        p1 = v1 / info["sum"] * 100
                        tot_s = _format_value_with_unit(info["sum"], col, is_int)
                        lines.append(
                            f"**{lbl}**: **{l0}** recorded **{v0_s}** (**{p0:.2f}%**) vs **{l1}** at **{v1_s}** (**{p1:.2f}%**), totaling **{tot_s}**."
                        )
                    else:
                        lines.append(f"**{lbl}**: **{l0}** (**{v0_s}**) vs **{l1}** (**{v1_s}**).")
            return lines[0] if len(lines) == 1 else "\n".join(f"- {ln}" for ln in lines)

        # ------------------------------------------------------
        # C. Compound Multi-Theme Queries (e.g. Target Gap + Yield + Balance Area, or Mechanized + Manual Breakdown)
        # ------------------------------------------------------
        has_mech_split = (
            "plot_field_count" in matched_concepts
            and any("mechani" in _col_clean_key(c) for c in relevant_cols)
            and any("manual" in _col_clean_key(c) or "totalplot" in _col_clean_key(c) for c in relevant_cols)
        )
        if (len(matched_concepts) >= 2 or has_mech_split) and row_count > 3:
            compound_bullets = self._build_compound_theme_bullets(
                q_text, relevant_cols, matched_concepts, metric_summary
            )
            if compound_bullets:
                return "\n".join(compound_bullets)

        # ------------------------------------------------------
        # D. Pure Yield Query (fold supporting Volume & Extent inline cleanly)
        # ------------------------------------------------------
        if matched_concepts == {"yield"} and relevant_cols:
            y_col = relevant_cols[0]
            y_info = metric_summary[y_col]
            y_mean_s = _format_value_with_unit(y_info["mean"], y_col, False)
            y_max_s = _format_value_with_unit(y_info["max_val"], y_col, False)
            y_min_s = _format_value_with_unit(y_info["min_val"], y_col, False)
            context_str = ""
            if y_info.get("is_weighted"):
                num_c = y_info["numerator_col"]
                den_c = y_info["denominator_col"]
                num_s = _format_value_with_unit(metric_summary[num_c]["sum"], num_c, metric_summary[num_c]["is_int_count"])
                den_s = _format_value_with_unit(metric_summary[den_c]["sum"], den_c, metric_summary[den_c]["is_int_count"])
                context_str = f" (**{num_s}** across **{den_s}**)"
            avg_word = "Weighted average yield" if y_info.get("is_weighted") else "Average yield"
            return (
                f"{avg_word} across **{row_count:,}** {y_info['dim_noun']} is **{y_mean_s}**{context_str}, "
                f"highest in **{y_info['max_entity']}** (**{y_max_s}**) and lowest in **{y_info['min_entity']}** (**{y_min_s}**)."
            )

        # ------------------------------------------------------
        # E. Small Multi-Row Breakdown (3 to 6 rows — full table visible directly below)
        # ------------------------------------------------------
        if 3 <= row_count <= 6 and len(relevant_cols) >= 2:
            return self._build_compact_small_table_summary(row_count, relevant_cols, metric_summary)

        # ------------------------------------------------------
        # F. Standard Focused Breakdown (1-4 bullets/sentences for relevant metrics only)
        # ------------------------------------------------------
        ask_lowest = bool(re.search(r"\b(lowest|min|minimum|least|worst|gap|shortfall|range|compare|comparison|yield|corelat|correlat)\b", q_text))
        ask_top5 = bool(re.search(r"\b(top\s*5|top\s+contributors|concentration|pareto|share)\b", q_text))
        is_multi_period = self._is_temporal_dim(dim_cols[0] if dim_cols else None) and any(
            k in _col_clean_key(dim_cols[0]) for k in ("year", "season", "wgtseason", "fy", "financialyear")
        )

        bullets: list[str] = []
        for idx, col in enumerate(relevant_cols[:3]):
            info = metric_summary[col]
            is_int = info["is_int_count"]
            lbl = _format_col_label(col, strip_unit=True)
            noun = info["dim_noun"]
            max_ent = info["max_entity"]
            max_v_s = _format_value_with_unit(info["max_val"], col, is_int)
            min_ent = info["min_entity"]
            min_v_s = _format_value_with_unit(info["min_val"], col, is_int)

            if info["type"] == "additive":
                tot_s = _format_value_with_unit(info["sum"], col, is_int)
                tot_lbl = _clean_prefixed_label("Total", lbl)
                can_share = (not info["has_negative"]) and info["sum"] > 0 and not is_multi_period
                share_note = f", **{(info['max_val'] / info['sum'] * 100):.2f}%**" if can_share else ""
                ur_note = " *(unregistered / broker supply)*" if _is_ur_division(max_ent) else ""

                # If UR - DIVISION leads on division breakdown, also note top geographic division concisely
                geo_note = ""
                if _is_ur_division(max_ent):
                    geo_top = next(
                        (
                            (v_val, v_ent)
                            for v_val, v_ent in info["vals_sorted"]
                            if not _is_ur_division(v_ent)
                        ),
                        None,
                    )
                    if geo_top:
                        geo_s = _format_value_with_unit(geo_top[0], col, is_int)
                        geo_note = f"; top geographic division: **{geo_top[1]}** (**{geo_s}**)"

                low_note = f"; lowest: **{min_ent}** (**{min_v_s}**)" if ask_lowest and row_count > 3 else ""

                top5_note = ""
                if idx == 0 and can_share and row_count >= 10 and (ask_top5 or info["unique_entity_count"] >= 10):
                    top5_entries = info["vals_sorted"][:5]
                    top5_labels = [e[1] for e in top5_entries]
                    if len(set(top5_labels)) == 5:
                        top5_pct = sum(e[0] for e in top5_entries) / info["sum"] * 100
                        top5_note = f"; top 5 account for **{top5_pct:.2f}%**"

                if is_multi_period and self._is_comparison_query(question, contextualized_question, rows):
                    bullets.append(
                        f"**{lbl}** across **{row_count:,}** {noun} ranges from **{min_v_s}** (**{min_ent}**) to **{max_v_s}** (**{max_ent}**)."
                    )
                else:
                    bullets.append(
                        f"**{tot_lbl}** across **{row_count:,}** {noun} is **{tot_s}**, led by **{max_ent}**{ur_note} (**{max_v_s}**{share_note}){geo_note}{top5_note}{low_note}."
                    )
            else:
                mean_s = _format_value_with_unit(info["mean"], col, is_int)
                avg_lbl = _clean_prefixed_label("Weighted Average" if info.get("is_weighted") else "Average", lbl)
                if ask_lowest or row_count <= 12:
                    bullets.append(
                        f"**{avg_lbl}** across **{row_count:,}** {noun} is **{mean_s}**, highest in **{max_ent}** (**{max_v_s}**) and lowest in **{min_ent}** (**{min_v_s}**)."
                    )
                else:
                    bullets.append(
                        f"**{avg_lbl}** across **{row_count:,}** {noun} is **{mean_s}**, peaking in **{max_ent}** (**{max_v_s}**)."
                    )

        if not bullets:
            return f"Showing **{row_count:,}** matching records in the table below."
        return bullets[0] if len(bullets) == 1 else "\n".join(f"- {b}" for b in bullets)

    def _build_compact_small_table_summary(
        self,
        row_count: int,
        relevant_cols: list[str],
        metric_summary: dict[str, Any],
    ) -> str:
        """Concise 2-line Executive Summary when all 3-6 rows are visible directly below."""
        cols_to_summarize = relevant_cols[:4]
        noun = metric_summary[cols_to_summarize[0]]["dim_noun"]

        headline_parts = []
        leader_groups: dict[str, list[str]] = {}
        for col in cols_to_summarize:
            info = metric_summary[col]
            is_int = info["is_int_count"]
            lbl = _format_col_label(col, strip_unit=True)
            unit = _infer_unit_suffix(col)
            unit_word = unit.strip().lower()
            if info["type"] == "additive":
                val_s = _format_value_with_unit(info["sum"], col, is_int)
                clean_lbl = re.sub(r"^No\.?\s+of\s+", "", lbl, flags=re.IGNORECASE).strip()
                if unit_word and clean_lbl.lower() == unit_word:
                    headline_parts.append(f"**{val_s}**")
                elif unit_word and clean_lbl.lower().endswith(unit_word):
                    headline_parts.append(f"**{_format_num_str(info['sum'], is_int)}** {clean_lbl}")
                elif unit:
                    headline_parts.append(f"**{val_s}** {lbl}")
                else:
                    headline_parts.append(f"**{val_s}** ({_clean_prefixed_label('Total', lbl)})")
                share_s = f", **{(info['max_val'] / info['sum'] * 100):.2f}%**" if (not info["has_negative"] and info["sum"] > 0) else ""
                max_s = _format_value_with_unit(info["max_val"], col, is_int)
                leader_groups.setdefault(info["max_entity"], []).append(f"{lbl} (**{max_s}**{share_s})")
            else:
                val_s = _format_value_with_unit(info["mean"], col, is_int)
                avg_tag = "weighted avg" if info.get("is_weighted") else "avg"
                short_lbl = re.sub(r"^(?:Avg|Average)\s+", "", lbl, flags=re.IGNORECASE).strip() or lbl
                headline_parts.append(f"**{val_s}** ({avg_tag} {short_lbl})")
                max_s = _format_value_with_unit(info["max_val"], col, is_int)
                leader_groups.setdefault(info["max_entity"], []).append(f"{lbl} (**{max_s}**)")

        line_1 = f"- **Overall ({row_count} {noun})**: " + " | ".join(headline_parts)
        leader_chunks = [
            f"**{ent}** leads in {' and '.join(items)}"
            for ent, items in leader_groups.items()
        ]
        line_2 = "- **Key Leaders**: " + "; ".join(leader_chunks) + "."
        return f"{line_1}\n{line_2}"

    def _build_compound_theme_bullets(
        self,
        q_text: str,
        relevant_cols: list[str],
        matched_concepts: set[str],
        metric_summary: dict[str, Any],
    ) -> list[str]:
        """Group multi-concept query metrics into 1 crisp bullet per asked theme."""
        bullets: list[str] = []
        consumed: set[str] = set()

        # Theme 1: Target & Gap
        if "target_gap" in matched_concepts:
            t_col = next((c for c in relevant_cols if "targetextent" in _col_clean_key(c) or (_col_clean_key(c).startswith("target") and "gap" not in _col_clean_key(c) and "achiev" not in _col_clean_key(c))), None)
            r_col = next((c for c in relevant_cols if "registered" in _col_clean_key(c) or "actual" in _col_clean_key(c)), None)
            g_col = next((c for c in relevant_cols if "gap" in _col_clean_key(c) or "shortfall" in _col_clean_key(c)), None)
            a_col = next((c for c in relevant_cols if "achiev" in _col_clean_key(c)), None)
            parts = []
            if t_col:
                parts.append(f"Target **{_format_value_with_unit(metric_summary[t_col]['sum'], t_col, False)}**")
                consumed.add(t_col)
            if r_col:
                parts.append(f"Registered **{_format_value_with_unit(metric_summary[r_col]['sum'], r_col, False)}**")
                consumed.add(r_col)
            if g_col:
                g_info = metric_summary[g_col]
                g_s = _format_value_with_unit(g_info["sum"], g_col, False)
                min_s = _format_value_with_unit(g_info["min_val"], g_col, False)
                ach_s = f", **{_format_value_with_unit(metric_summary[a_col]['mean'], a_col, False)}** achieved" if a_col else ""
                if a_col:
                    consumed.add(a_col)
                parts.append(f"net gap **{g_s}**{ach_s}; largest shortfall in **{g_info['min_entity']}** at **{min_s}**")
                consumed.add(g_col)
            elif a_col:
                parts.append(f"**{_format_value_with_unit(metric_summary[a_col]['mean'], a_col, False)}** achieved")
                consumed.add(a_col)
            if parts:
                bullets.append("- **Target & Gap**: " + " vs ".join(parts[:2]) + (f" ({'; '.join(parts[2:])})" if len(parts) > 2 else "") + ".")

        # Theme 2: Mechanized vs Manual & Spacing (Plot/Field count)
        if "plot_field_count" in matched_concepts:
            m_col = next((c for c in relevant_cols if "mechani" in _col_clean_key(c) and metric_summary[c]["type"] == "additive"), None)
            man_col = next((c for c in relevant_cols if "manual" in _col_clean_key(c) and metric_summary[c]["type"] == "additive"), None)
            tot_col = next((c for c in relevant_cols if "totalplot" in _col_clean_key(c) or "totalfield" in _col_clean_key(c)), None)
            pct_col = next((c for c in relevant_cols if "mechani" in _col_clean_key(c) and metric_summary[c]["type"] == "ratio" and "yield" not in _col_clean_key(c)), None)
            if m_col and (man_col or tot_col):
                m_info = metric_summary[m_col]
                m_s = _format_value_with_unit(m_info["sum"], m_col, True)
                m_max_s = _format_value_with_unit(m_info["max_val"], m_col, True)
                m_share = (m_info["max_val"] / m_info["sum"] * 100) if m_info["sum"] > 0 else 0
                pct_str = f" (**{_format_value_with_unit(metric_summary[pct_col]['mean'], pct_col, False)}**)" if pct_col else ""
                tot_str = f" out of **{_format_value_with_unit(metric_summary[tot_col]['sum'], tot_col, True)}**" if tot_col else ""
                man_str = f" vs **{_format_value_with_unit(metric_summary[man_col]['sum'], man_col, True)}** manual (led by **{metric_summary[man_col]['max_entity']}**)" if man_col else ""
                bullets.append(
                    f"- **Mechanized Harvesting**: **{m_s}**{pct_str}{tot_str}{man_str}; mechanized plots peak in **{m_info['max_entity']}** (**{m_max_s}**, **{m_share:.2f}%**)."
                )
                for c in (m_col, man_col, tot_col, pct_col):
                    if c:
                        consumed.add(c)

        # Theme 3: Yield (with inline crushing/extent if linked, or comparison across multiple yield cols)
        if "yield" in matched_concepts:
            y_cols = [c for c in relevant_cols if c not in consumed and "yield" in _col_clean_key(c)]
            if y_cols:
                y_col = y_cols[0]
                y_info = metric_summary[y_col]
                y_mean_s = _format_value_with_unit(y_info["mean"], y_col, False)
                y_max_s = _format_value_with_unit(y_info["max_val"], y_col, False)
                y_min_s = _format_value_with_unit(y_info["min_val"], y_col, False)
                if y_info.get("is_weighted"):
                    nc = y_info["numerator_col"]
                    dc = y_info["denominator_col"]
                    consumed.update({nc, dc})
                    prefix = (
                        f"**{_format_value_with_unit(metric_summary[nc]['sum'], nc, metric_summary[nc]['is_int_count'])}** "
                        f"across **{_format_value_with_unit(metric_summary[dc]['sum'], dc, metric_summary[dc]['is_int_count'])}** "
                        f"(weighted avg yield **{y_mean_s}**)"
                    )
                    bullets.append(
                        f"- **Crushing & Yield**: {prefix} — highest in **{y_info['max_entity']}** (**{y_max_s}**), lowest in **{y_info['min_entity']}** (**{y_min_s}**)."
                    )
                else:
                    y_lbl = _clean_prefixed_label("Average", _format_col_label(y_col, strip_unit=True))
                    extra_y = ""
                    if len(y_cols) > 1:
                        y2 = y_cols[1]
                        y2_lbl = _format_col_label(y2, strip_unit=True)
                        y2_mean_s = _format_value_with_unit(metric_summary[y2]["mean"], y2, False)
                        extra_y = f" vs **{y2_mean_s}** ({y2_lbl})"
                    bullets.append(
                        f"- **Yield**: **{y_lbl}** is **{y_mean_s}**{extra_y} — highest in **{y_info['max_entity']}** (**{y_max_s}**), lowest in **{y_info['min_entity']}** (**{y_min_s}**)."
                    )
                consumed.update(y_cols)

        # Theme 4: Standing Balance Area
        if "balance_area" in matched_concepts:
            b_cols = [c for c in relevant_cols if c not in consumed and any(k in _col_clean_key(c) for k in ("balance", "standing", "balextent"))]
            if b_cols:
                bc = b_cols[0]
                b_info = metric_summary[bc]
                b_tot = _format_value_with_unit(b_info["sum"], bc, False)
                b_max = _format_value_with_unit(b_info["max_val"], bc, False)
                b_pct = f", **{(b_info['max_val'] / b_info['sum'] * 100):.2f}%**" if b_info["sum"] > 0 else ""
                bullets.append(
                    f"- **Standing Balance Area**: **{b_tot}** unharvested — highest in **{b_info['max_entity']}** (**{b_max}**{b_pct})."
                )
                consumed.add(bc)

        # Remaining matched columns not yet covered (cap total bullets at 4)
        for c in relevant_cols:
            if len(bullets) >= 4:
                break
            if c in consumed:
                continue
            info = metric_summary[c]
            is_int = info["is_int_count"]
            lbl = _format_col_label(c, strip_unit=True)
            if info["type"] == "additive":
                tot_s = _format_value_with_unit(info["sum"], c, is_int)
                max_s = _format_value_with_unit(info["max_val"], c, is_int)
                share = f", **{(info['max_val'] / info['sum'] * 100):.2f}%**" if (not info["has_negative"] and info["sum"] > 0) else ""
                bullets.append(f"- **{lbl}**: **{tot_s}** total — highest in **{info['max_entity']}** (**{max_s}**{share}).")
            else:
                mean_s = _format_value_with_unit(info["mean"], c, is_int)
                max_s = _format_value_with_unit(info["max_val"], c, is_int)
                bullets.append(f"- **{lbl}**: **{mean_s}** average — highest in **{info['max_entity']}** (**{max_s}**).")
            consumed.add(c)

        return bullets[:4]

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
        dim_cols = [c for c in columns if _detect_column_type(c, rows) == "dimension"]
        metric_summary, _ = self._analyze_and_compute_metrics(rows, columns)

        # ------------------------------------------------------
        # FAST-PATH 1: Single Scalar Metric Result (0ms latency, 0 tokens)
        # ------------------------------------------------------
        if len(rows) == 1 and len(columns) == 1:
            col = columns[0]
            val = rows[0].get(col)
            is_metric = _detect_column_type(col, rows) != "dimension"
            if is_metric and _is_numeric(val):
                val_str = _format_num_str(_to_float(val), _is_integer_count_col(col))
            elif isinstance(val, (int, float, Decimal)) and not isinstance(val, bool):
                val_str = _format_metric_val(_to_float(val), 2)
            else:
                val_str = str(val)
            unit_suffix = _infer_unit_suffix(col) if _is_numeric(val) else ""
            col_display = _format_col_label(col, strip_unit=bool(unit_suffix))

            return (
                f"**Executive Summary**\n\n"
                f"**{col_display}** is **{val_str}{unit_suffix}**.\n\n"
                f"**Data Summary**\n\n| Metric | Value |\n"
                f"|---|---:|\n"
                f"| **{col_display}** | **{val_str}{unit_suffix}** |"
            )

        # ------------------------------------------------------
        # FAST-PATH 2: Single Record with Multiple Columns (0ms latency, 0 tokens)
        # ------------------------------------------------------
        if len(rows) == 1:
            md_table = self._format_markdown_table(columns, rows, max_rows=1, metric_summary=metric_summary)
            first_r = rows[0]
            relevant_cols, _ = self._select_relevant_metrics(
                question, contextualized_question, metric_summary
            )
            # Keep key identifier dimensions (up to 2) + question-relevant metrics (or all text fields if no metrics)
            if metric_summary:
                cols_for_summary = [c for c in dim_cols[:2] if first_r.get(c) is not None]
                for c in relevant_cols[:4]:
                    if c not in cols_for_summary and first_r.get(c) is not None:
                        cols_for_summary.append(c)
            else:
                cols_for_summary = [c for c in columns[:6] if first_r.get(c) is not None]

            summary_items = []
            for c in cols_for_summary:
                v = first_r.get(c)
                if v is None:
                    continue
                is_m = _detect_column_type(c, rows) != "dimension" and _is_numeric(v)
                col_label = _format_col_label(c, strip_unit=is_m)
                if is_m:
                    v_str = _format_value_with_unit(_to_float(v), c, _is_integer_count_col(c))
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
        # 3. Multi-Row Tabular Results: Question-Relevant Executive Summary + Complete Table
        # ------------------------------------------------------
        max_table_rows = 160 if len(columns) <= 4 and row_count <= 200 else 50
        md_table = self._format_markdown_table(
            columns, rows, max_rows=max_table_rows, metric_summary=metric_summary
        )

        exec_summary = self._build_executive_summary(
            question=question,
            contextualized_question=contextualized_question,
            rows=rows,
            columns=columns,
            dim_cols=dim_cols,
            metric_summary=metric_summary,
            truncated=bool(execution_result.get("truncated")),
        )

        answer_parts = [
            "**Executive Summary**",
            exec_summary,
            "**Data Summary**",
            md_table,
        ]
        if execution_result.get("truncated"):
            answer_parts.append(
                f"*(The result set was capped at {row_count:,} rows by the query safety limit.)*"
            )
        elif row_count > max_table_rows:
            answer_parts.append(
                f"*(Showing the first {max_table_rows} of {row_count:,} returned records; all returned rows are available in the interactive table.)*"
            )
        return "\n\n".join(answer_parts)
