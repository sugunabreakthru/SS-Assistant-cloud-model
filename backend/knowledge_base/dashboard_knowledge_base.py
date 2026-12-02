"""
Dashboard Knowledge Base for Sakthi Sugars AI Portal.
Authoritative business definitions, source tables, unit/division filter rules,
and verified SQL calculation formulas powering the Dashboard reports:
- Area Abstract in Acres (Opening, Registered Plant/Ratoon *, Plot Over / Harvested, Closing)
- Plant, Ratoon, and Total Registration Progress in Acres (Target, Registration, Achieved %)
- Executive KPIs & Dual Monthly Trend Series (Cane Crushed MT & Closing Balance Acres)
"""

from typing import Any


DASHBOARD_KNOWLEDGE_BASE: dict[str, Any] = {
    "name": "dashboard_knowledge_base",
    "title": "Sakthi Sugars Dashboard Knowledge Base",
    "version": "1.0.0",
    "supported_units": {
        "ALL": "All Units (Sakthinagar SNR + Sivaganga SGA + Modakurichi MOD)",
        "SNR": "Unit 1 - Sakthinagar (SNR)",
        "SGA": "Unit 2 - Sivaganga (SGA)",
        "MOD": "Unit 4 - Modakurichi (MOD)",
    },
    "filter_rules": {
        "unit_filter": "When unit != 'ALL', filter trimmed unit code: LTRIM(RTRIM(<unit_col>)) = :unit_code.",
        "division_filter": "When division != 'ALL', filter trimmed division name: LTRIM(RTRIM(<div_col>)) = :division_name.",
        "unit_division_parity": "All 36 divisions across SNR, SGA, and MOD align cleanly between dbo.MIS_CMS_Registration and dbo.MIS_CMS_Target_data.",
    },
    "area_abstract": {
        "title": "Area Abstract in Acres",
        "source_table": "dbo.MIS_CMS_Registration",
        "unit": "Acres",
        "period_granularity": "Monthly columns across the selected dashboard date range (default: trailing 12 months Nov to Oct).",
        "footnote": "Note : * Left Over Cane Included",
        "rows": [
            {
                "key": "opening",
                "label": "Opening",
                "definition": "Active standing registered cane extent at the start of the month (m_start). Equals the previous month's Closing balance. At unit level (division == 'ALL'), seeded from the official prior month-end balance in dbo.MIS_CMS_MD_Registration_Review (Bal_extent) when available, falling back to dbo.MIS_CMS_Registration standing open extent.",
                "source_table": "dbo.MIS_CMS_MD_Registration_Review",
                "individual_query_logic": "Query prior month-end closing extent from dbo.MIS_CMS_MD_Registration_Review (Bal_extent) where Reg_Month = :prior_ym. For subsequent period months, Opening[t] = Closing[t-1].",
                "individual_sql": (
                    "SELECT CONVERT(CHAR(7), Reg_Month, 120) AS Prior_Month, "
                    "ROUND(SUM(Bal_extent), 2) AS Initial_Opening_Acres "
                    "FROM dbo.MIS_CMS_MD_Registration_Review "
                    "WHERE LTRIM(RTRIM(Location_cd)) = :unit_code "
                    "  AND CONVERT(CHAR(7), Reg_Month, 120) = :prior_ym "
                    "  AND Rep_date = (SELECT MAX(Rep_date) FROM dbo.MIS_CMS_MD_Registration_Review) "
                    "GROUP BY CONVERT(CHAR(7), Reg_Month, 120)"
                ),
                "sql_expression": (
                    "ROUND(ISNULL(SUM(CASE WHEN R.RegisteredDate < :m_start "
                    "AND (R.PlotOverDate IS NULL OR R.PlotOverDate = '1900-01-01' OR R.PlotOverDate >= :m_start) "
                    "THEN R.Extent ELSE 0 END), 0), 2)"
                ),
            },
            {
                "key": "registered_plant",
                "label": "Registered Plant Crop *",
                "definition": "Plant cane extent (PlantRatoon = 'P') registered during the month across ALL seasons, including Left Over Cane from prior seasons.",
                "source_table": "dbo.MIS_CMS_Registration",
                "individual_query_logic": "Sums plant cane extent (PlantRatoon = 'P') registered during each month in dbo.MIS_CMS_Registration grouped by CONVERT(CHAR(7), RegisteredDate, 120).",
                "individual_sql": (
                    "SELECT CONVERT(CHAR(7), RegisteredDate, 120) AS PeriodMonth, "
                    "ROUND(SUM(Extent), 2) AS Registered_Plant_Acres "
                    "FROM dbo.MIS_CMS_Registration "
                    "WHERE LTRIM(RTRIM(location_cd)) = :unit_code "
                    "  AND PlantRatoon = 'P' "
                    "  AND RegisteredDate >= :start_date AND RegisteredDate < :end_date "
                    "GROUP BY CONVERT(CHAR(7), RegisteredDate, 120) "
                    "ORDER BY PeriodMonth"
                ),
                "sql_expression": (
                    "ROUND(ISNULL(SUM(CASE WHEN R.RegisteredDate >= :m_start AND R.RegisteredDate < :m_next "
                    "AND R.PlantRatoon = 'P' THEN R.Extent ELSE 0 END), 0), 2)"
                ),
            },
            {
                "key": "registered_ratoon",
                "label": "Registered Ratoon Crop *",
                "definition": "Ratoon cane extent (PlantRatoon LIKE 'R%') registered during the month across ALL seasons, including Left Over Cane from prior seasons.",
                "source_table": "dbo.MIS_CMS_Registration",
                "individual_query_logic": "Sums ratoon cane extent (PlantRatoon LIKE 'R%') registered during each month in dbo.MIS_CMS_Registration grouped by CONVERT(CHAR(7), RegisteredDate, 120).",
                "individual_sql": (
                    "SELECT CONVERT(CHAR(7), RegisteredDate, 120) AS PeriodMonth, "
                    "ROUND(SUM(Extent), 2) AS Registered_Ratoon_Acres "
                    "FROM dbo.MIS_CMS_Registration "
                    "WHERE LTRIM(RTRIM(location_cd)) = :unit_code "
                    "  AND PlantRatoon LIKE 'R%' "
                    "  AND RegisteredDate >= :start_date AND RegisteredDate < :end_date "
                    "GROUP BY CONVERT(CHAR(7), RegisteredDate, 120) "
                    "ORDER BY PeriodMonth"
                ),
                "sql_expression": (
                    "ROUND(ISNULL(SUM(CASE WHEN R.RegisteredDate >= :m_start AND R.RegisteredDate < :m_next "
                    "AND R.PlantRatoon LIKE 'R%' THEN R.Extent ELSE 0 END), 0), 2)"
                ),
            },
            {
                "key": "plot_over_harvested",
                "label": "Plot Over / Harvested",
                "definition": "Registered plot extent whose harvest completed (PlotOverDate) during the month [m_start, m_next).",
                "source_table": "dbo.MIS_CMS_Registration",
                "individual_query_logic": "Sums plot harvest completed extent where PlotOverDate falls within the month in dbo.MIS_CMS_Registration grouped by CONVERT(CHAR(7), PlotOverDate, 120).",
                "individual_sql": (
                    "SELECT CONVERT(CHAR(7), PlotOverDate, 120) AS PeriodMonth, "
                    "ROUND(SUM(Extent), 2) AS PlotOver_Harvested_Acres "
                    "FROM dbo.MIS_CMS_Registration "
                    "WHERE LTRIM(RTRIM(location_cd)) = :unit_code "
                    "  AND PlotOverDate >= :start_date AND PlotOverDate < :end_date "
                    "  AND RegisteredDate < :end_date "
                    "GROUP BY CONVERT(CHAR(7), PlotOverDate, 120) "
                    "ORDER BY PeriodMonth"
                ),
                "sql_expression": (
                    "ROUND(ISNULL(SUM(CASE WHEN R.PlotOverDate >= :m_start AND R.PlotOverDate < :m_next "
                    "AND R.RegisteredDate < :end_date THEN R.Extent ELSE 0 END), 0), 2)"
                ),
            },
            {
                "key": "closing",
                "label": "Closing",
                "definition": "Active standing cane closing extent at month-end directly fetched from the registration review table (dbo.MIS_CMS_MD_Registration_Review Bal_extent) for unit-level reports, falling back to dbo.MIS_CMS_Registration standing extent for division-level reports or when review data is unavailable.",
                "source_table": "dbo.MIS_CMS_MD_Registration_Review / dbo.MIS_CMS_Registration",
                "individual_query_logic": "Direct database query of monthly closing extent from dbo.MIS_CMS_MD_Registration_Review where Rep_date = MAX(Rep_date) grouped by Reg_Month.",
                "sql_expression": (
                    "SELECT CONVERT(CHAR(7), Reg_Month, 120) AS PeriodMonth, "
                    "ROUND(SUM(ISNULL(Bal_extent, 0)), 2) AS BalExtent "
                    "FROM dbo.MIS_CMS_MD_Registration_Review "
                    "WHERE Rep_date = (SELECT MAX(Rep_date) FROM dbo.MIS_CMS_MD_Registration_Review) "
                    "GROUP BY CONVERT(CHAR(7), Reg_Month, 120)"
                ),
            },
            {
                "key": "calculated",
                "label": "Calculated",
                "definition": "Calculated standing cane extent at month-end using the dynamic arithmetic formula: Opening + Registered Plant Crop * + Registered Ratoon Crop * - Plot Over / Harvested.",
                "source_table": "Dynamic calculation (dbo.MIS_CMS_Registration inputs)",
                "individual_query_logic": "Dynamic arithmetic formula: Calculated = ROUND(Opening + RegisteredPlant + RegisteredRatoon - PlotOverHarvested, 2).",
                "formula": "Calculated = ROUND(Opening + RegisteredPlant + RegisteredRatoon - PlotOverHarvested, 2)",
            },
        ],
        "invariants": [
            "Calculated == Opening + Registered Plant Crop * + Registered Ratoon Crop * - Plot Over / Harvested",
            "Month[t].Opening == Month[t - 1].Closing",
        ],
    },
    "calculated_table": {
        "title": "Calculated Table",
        "formula": "Closing = Opening + Registered Plant Crop * + Registered Ratoon Crop * - Plot Over / Harvested",
        "opening_rule": "Opening[t] = Closing[t-1] where Closing is the dynamically calculated closing extent of the previous month.",
        "description": "Dynamic forward calculation of cane area abstract where every month is computed using the dynamic arithmetic formula.",
        "rows": [
            {"key": "opening", "label": "Opening", "definition": "Starting extent for month 0 from initial opening, then equals previous month's calculated closing for all subsequent months."},
            {"key": "registered_plant", "label": "Registered Plant Crop *", "definition": "Plant cane extent registered during the month."},
            {"key": "registered_ratoon", "label": "Registered Ratoon Crop *", "definition": "Ratoon cane extent registered during the month."},
            {"key": "plot_over_harvested", "label": "Plot Over / Harvested", "definition": "Plot extent harvested during the month."},
            {"key": "closing", "label": "Closing", "definition": "Calculated closing extent: Opening + Registered Plant Crop * + Registered Ratoon Crop * - Plot Over / Harvested."},
        ],
    },
    "registration_progress": {
        "title": "Plant, Ratoon & Total Crop Registration Progress in Acres",
        "source_tables": {
            "target": "dbo.MIS_CMS_Target_data",
            "registration": "dbo.MIS_CMS_Registration",
        },
        "unit": "Acres",
        "financial_year_rule": (
            "Indian Financial Year runs April to March (Apr-YYYY through Mar-(YYYY+1)) plus a Total row. "
            "Derived from the selected end period: fy_start_year = end_year if end_month >= 4 else end_year - 1."
        ),
        "left_over_cane_exclusion_rule": (
            "Unlike Area Abstract (which includes all seasons), Registration Progress tracks current FY season registrations "
            "and excludes prior-season Left Over Cane by filtering R.season >= :fy_start_year."
        ),
        "sections": [
            {
                "key": "plant",
                "title": "Plant Crop Registration Progress in Acres",
                "target_expression": "ROUND(ISNULL(SUM(T.Plant_extent), 0), 2)",
                "registration_expression": "ROUND(ISNULL(SUM(CASE WHEN R.PlantRatoon = 'P' THEN R.Extent ELSE 0 END), 0), 2)",
            },
            {
                "key": "ratoon",
                "title": "Ratoon Crop Registration Progress in Acres",
                "target_expression": "ROUND(ISNULL(SUM(T.Ratoon_extent), 0), 2)",
                "registration_expression": "ROUND(ISNULL(SUM(CASE WHEN R.PlantRatoon LIKE 'R%' THEN R.Extent ELSE 0 END), 0), 2)",
            },
            {
                "key": "total",
                "title": "Total Plant & Ratoon Crop Registration Progress in Acres",
                "target_expression": "ROUND(ISNULL(SUM(ISNULL(T.Plant_extent, 0) + ISNULL(T.Ratoon_extent, 0)), 0), 2)",
                "registration_expression": "ROUND(ISNULL(SUM(R.Extent), 0), 2)",
            },
        ],
        "achieved_pct_formula": "ROUND((Registration / Target) * 100.0, 0) if Target > 0 else 0.0 (displayed to 2 decimals, e.g. 112.00)",
    },
    "executive_trends": {
        "crushing": {
            "title": "Cane Crushed (MT)",
            "source_table": "dbo.mis_cms_weighment",
            "metric_expression": "ROUND(ISNULL(SUM(W.NetWeight), 0), 2)",
            "axis_rule": "Always span every calendar month from start_ym to end_ym; leave unreported/zero months as null so the X-axis stays aligned across filters without distorting Peak/Lowest/Latest KPIs.",
        },
        "closing_balance": {
            "title": "Registered Area Closing Balance (Acres)",
            "source": "Area Abstract in Acres table (closing values calculated dynamically via Closing = Opening + Registered Plant Crop * + Registered Ratoon Crop * - Plot Over / Harvested)",
            "axis_rule": "Always span every calendar month from start_ym to end_ym displaying the Area Abstract closing value for each period month.",
        },
    },
}


def get_dashboard_knowledge_context() -> str:
    """Render concise prompt/documentation context from the Dashboard Knowledge Base."""
    aa = DASHBOARD_KNOWLEDGE_BASE["area_abstract"]
    rp = DASHBOARD_KNOWLEDGE_BASE["registration_progress"]
    lines = [
        f"=== {DASHBOARD_KNOWLEDGE_BASE['title'].upper()} ===",
        f"1. {aa['title']} (Source: {aa['source_table']}):",
    ]
    for row in aa["rows"]:
        expr = row.get("sql_expression") or row.get("formula", "")
        lines.append(f"   - {row['label']}: {row['definition']} [{expr}]")
        if "individual_query_logic" in row:
            lines.append(f"     * Logic: {row['individual_query_logic']}")
        if "individual_sql" in row:
            lines.append(f"     * Direct SQL: {row['individual_sql']}")
    lines.append(f"   - Invariants: {'; '.join(aa['invariants'])}")
    lines.append(f"   - {aa['footnote']}")
    lines.append(
        f"2. {rp['title']} (Target: {rp['source_tables']['target']}, Actual: {rp['source_tables']['registration']}):"
    )
    lines.append(f"   - FY Window: {rp['financial_year_rule']}")
    lines.append(f"   - Season Filter: {rp['left_over_cane_exclusion_rule']}")
    lines.append(f"   - Achieved %: {rp['achieved_pct_formula']}")
    return "\n".join(lines)

