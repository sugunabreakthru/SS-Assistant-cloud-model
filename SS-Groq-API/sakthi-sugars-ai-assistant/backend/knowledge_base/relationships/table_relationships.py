"""
Verified Table Relationships for Sakthi Sugars Database (MIS_AI).
Maintains explicit join paths and rules to prevent cartesian products or duplicate counting.
Case-insensitive and robust for all table references.
"""

from typing import Any

TABLE_RELATIONSHIPS: dict[tuple[str, str], dict[str, Any]] = {
    ("mis_cms_weighment", "mis_cms_plotwise_supply"): {
        "join_type": "INNER / LEFT JOIN",
        "description": "Links weighbridge cane delivery records with plotwise agricultural survey records.",
        "join_condition": "W.ryotno = P.FarmerNo AND W.plotno = P.PlotNo AND CAST(W.wgt_season AS INT) = CAST(P.season AS INT)",
        "alternate_condition": "W.PlotM_UID = P.PlotM_uid",
        "granularity_warning": "mis_cms_weighment has trip-level granularity (multiple rows per plot). Pre-aggregate W before joining with P to avoid multiplying plot extent or yield calculations.",
    },
    ("mis_cms_registration", "mis_cms_plotwise_supply"): {
        "join_type": "LEFT JOIN",
        "description": "Links registered crop agreements with plot disposal / supply records.",
        "join_condition": "R.PlotNo = P.PlotNo AND CAST(R.season AS INT) = CAST(P.season AS INT)",
        "alternate_condition": "R.PlotM_UID = P.PlotM_uid",
        "granularity_warning": "Ensure 1-to-1 match by filtering or grouping on season and plot number.",
    },
    ("mis_cms_registration", "mis_cms_weighment"): {
        "join_type": "LEFT JOIN",
        "description": "Links plot registration records with weighment deliveries (e.g. to get farmer name ryotname for a registered agreement).",
        "join_condition": "R.PlotM_UID = W.PlotM_UID",
        "farmer_level_condition": "R.RyotM_UID = W.RyotM_UID",
        "granularity_warning": "CRITICAL: Never join mis_cms_weighment directly with MIS_CMS_Registration to calculate extent or weight without pre-aggregating! Weighment has multiple delivery trips per plot.",
    },
    ("mis_cms_weighment", "mis_rainfall_data"): {
        "join_type": "CROSS-GRANULARITY JOIN (CTE Pre-Aggregation Mandatory)",
        "description": "Correlates weather/rainfall data with sugarcane crushing/supply across seasons or months.",
        "join_condition": "Pre-aggregate rainfall and cane supply in separate CTEs by Season or (Year, Month), then join on Season or Year/Month.",
        "example_cte": """WITH SeasonalRainfall AS (
    SELECT season AS Season, SUM(Rainfallcms) AS TotalRainfall_Cms
    FROM dbo.MIS_Rainfall_data
    GROUP BY season
),
SeasonalCaneSupply AS (
    SELECT wgt_season AS Season, SUM(NetWeight) AS TotalCaneSupplied_Tonnes
    FROM dbo.mis_cms_weighment
    GROUP BY wgt_season
)
SELECT 
    COALESCE(R.Season, W.Season) AS Season,
    R.TotalRainfall_Cms,
    W.TotalCaneSupplied_Tonnes
FROM SeasonalRainfall AS R
FULL OUTER JOIN SeasonalCaneSupply AS W ON R.Season = W.Season
ORDER BY Season;""",
        "granularity_warning": "CRITICAL: NEVER join raw mis_cms_weighment directly with MIS_Rainfall_data on date or season! It creates a massive cartesian product multiplying totals.",
    },
    ("mis_cms_weighment", "trn_date_mst"): {
        "join_type": "LEFT JOIN",
        "description": "Maps weighment dates to official financial years, crushing seasons, and calendar weeks.",
        "join_condition": "CAST(W.WeighmentDate AS DATE) = CAST(T.Trn_Date AS DATE)",
    },
    ("mis_cms_registration", "trn_date_mst"): {
        "join_type": "LEFT JOIN",
        "description": "Maps registration dates to official planting seasons and financial years.",
        "join_condition": "CAST(R.RegisteredDate AS DATE) = CAST(T.Trn_Date AS DATE)",
    },
    ("mis_cms_registration", "mis_cms_setts_supply_receipt"): {
        "join_type": "LEFT JOIN",
        "description": "Links farmer registrations with seed cane (setts) supply and transport subsidies.",
        "join_condition": "R.RyotM_UID = S.SettsReceiver_RyotM_UID",
    },
    ("mis_cms_weighment", "mis_cms_cane_diversion"): {
        "join_type": "LEFT JOIN",
        "description": "Links weighment deliveries with diverted cane records.",
        "join_condition": "W.wgt_uid = D.wgt_uid",
    },
    ("mis_cms_registration", "mis_cms_md_registration_review"): {
        "join_type": "REPORTING-LEVEL COMPARISON",
        "description": "Compares plot-level standing crop balance area with company-level monthly review records.",
        "join_condition": "Aggregate R by Location_cd and compare with M.Bal_extent for matching Rep_date / Monname.",
    },
    ("mis_cms_registration", "mis_cms_target_data"): {
        "join_type": "CTE AGGREGATE COMPARISON",
        "description": "Compares planting target extents against actual registered Plant, Ratoon, and Total acres by season, unit, and division.",
        "join_condition": "Pre-aggregate T (season, Location_CD, division_name) and R (season, location_cd, division) in separate CTEs before joining.",
        "granularity_warning": "Target rows are division-month/target entries while Registration rows are plot-level; always pre-aggregate before joining.",
    },
    ("mis_cms_registration", "mis_cms_plot_disposal_extent"): {
        "join_type": "CTE / SEASON-UNIT-DIVISION COMPARISON",
        "description": "Combines standing balance area from Registration with final plot disposal categories (Supply to Crushing, Perished, Setts, Local Crushing).",
        "join_condition": "Aggregate R by (season, location_cd, division) and D by (Season, Location_cd, division) or R.PlotM_UID = D.PlotM_UID.",
    },
}


def _normalize_key(table1: str, table2: str) -> tuple[str, str]:
    t1 = table1.replace("dbo.", "").strip().lower()
    t2 = table2.replace("dbo.", "").strip().lower()
    return (t1, t2) if (t1, t2) in TABLE_RELATIONSHIPS else (t2, t1)


def get_relationship(table1: str, table2: str) -> dict[str, Any] | None:
    """Retrieve verified relationship between two database tables (case-insensitive)."""
    key = _normalize_key(table1, table2)
    return TABLE_RELATIONSHIPS.get(key)


def get_relationships_for_tables(tables: list[str]) -> list[dict[str, Any]]:
    """Retrieve all verified relationships among a set of tables."""
    clean_tables = [t.replace("dbo.", "").strip().lower() for t in tables]
    results = []
    seen = set()

    for i in range(len(clean_tables)):
        for j in range(i + 1, len(clean_tables)):
            pair = _normalize_key(clean_tables[i], clean_tables[j])
            if pair in TABLE_RELATIONSHIPS and pair not in seen:
                seen.add(pair)
                rel = TABLE_RELATIONSHIPS[pair].copy()
                rel["table_a"] = pair[0]
                rel["table_b"] = pair[1]
                results.append(rel)

    return results
