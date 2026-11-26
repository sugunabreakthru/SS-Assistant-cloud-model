"""
Cane Harvest Report Knowledge Base
Authoritative domain rules, table mappings, yield/age categorisations,
farmer trend classification, and calculation formulas for the Dashboard
Cane Harvest Report (Harvest OverView + Registration OverView) across
all units (ALL, SNR, SGA, MOD) and divisions.
"""

from typing import Any, Dict

CANE_HARVEST_REPORT_KNOWLEDGE_BASE: Dict[str, Any] = {
    "knowledge_base_name": "cane harvest report",
    "version": "1.0",
    "description": (
        "Comprehensive calculation and layout knowledge base for the Dashboard "
        "Cane Harvest Report (Cane Review Report - 2: Page 1 Harvest OverView "
        "and Page 2 Registration OverView) across ALL, SNR, SGA, and MOD units "
        "and their corresponding divisions."
    ),
    "filters_and_period": {
        "units": ["ALL", "SNR", "SGA", "MOD"],
        "division_scope": "Optional single division code (divcd / DivCode) or ALL divisions",
        "period_window_rule": (
            "Dynamically filters the selected reporting range [period_start, period_end) from "
            "(start_year, start_month) through (end_year, end_month), inclusive of the full end month. "
            "Farmer run-rate baseline uses [start_date - 1 year, start_date)."
        ),
        "sql_compatibility_note": (
            "Do NOT use T-SQL FORMAT() on this SQL Server instance because CLR is "
            "not initialized (Error 6511). Use YEAR/MONTH arithmetic or CONVERT(varchar(7), dt, 120)."
        ),
    },
    "farmer_classification": {
        "rule_notes": [
            "1. Small / Medium / Large are Classified by trend analysis from 2019 - Till Date",
            "2. Highest Registration during this period is consider for Small / Medium / Large Classification",
        ],
        "thresholds": {
            "small": {"label": "Small Farmer ( < 2.5 acres )", "condition": "max_sy_extent < 2.5"},
            "medium": {
                "label": "Medium Farmer ( 2.5 - 5.0 acres )",
                "condition": "2.5 <= max_sy_extent <= 5.0",
            },
            "large": {"label": "Large Farmer ( > 5.0 acres )", "condition": "max_sy_extent > 5.0"},
        },
        "calculation": (
            "Group dbo.MIS_CMS_Registration rows from '2019-01-01' up to as_on_end_exclusive "
            "(filtered by unit if unit != 'ALL') by (RyotM_UID, sugar_year) where "
            "sugar_year = YEAR(RegisteredDate) + 1 if MONTH(RegisteredDate) >= 10 else YEAR(RegisteredDate). "
            "Sum Extent per (RyotM_UID, sugar_year), then take MAX(sy_extent) per RyotM_UID. "
            "Note: RyotM_UID is unique per farmer across all units in MIS_AI."
        ),
    },
    "harvest_overview": {
        "source": (
            "dbo.MIS_CMS_Plotwise_Supply (s) joined 1:1 to dbo.MIS_CMS_Registration (r) on "
            "s.PlotM_uid = r.PlotM_UID AND s.Location_cd = r.location_cd, filtered by "
            "s.PlotOverDate >= fy_start AND s.PlotOverDate < as_on_end_exclusive (+ unit/division filters)."
        ),
        "yield_by_farmer_type": {
            "median_yield": (
                "50th percentile (PERCENTILE_CONT(0.5)) of farmer-level yield "
                "(SUM(Crushed_Qty) / NULLIF(SUM(Extent), 0)) within Small, Medium, Large, and Overall Tonnage."
            ),
            "average_yield": "ROUND(SUM(Crushed_Qty) / NULLIF(SUM(Extent), 0), 2) per farmer type and Overall Tonnage.",
        },
        "categorisation_avg_yield": {
            "grain": "Distinct farmers (RyotM_UID) with closed plots in the FY period",
            "slabs": [
                {"key": "A+", "label": "A+ Category ( > 75 Tonnes )", "rule": "yield > 75"},
                {"key": "A", "label": "A Category ( 65 - 75 Tonnes )", "rule": "65 < yield <= 75"},
                {"key": "B", "label": "B Category ( 55 - 65 Tonnes )", "rule": "55 < yield <= 65"},
                {"key": "C", "label": "C Category ( 45 - 55 Tonnes )", "rule": "45 < yield <= 55"},
                {"key": "D", "label": "D Category ( 35 - 45 Tonnes )", "rule": "35 < yield <= 45"},
                {"key": "E", "label": "E Category ( 25 - 35 Tonnes )", "rule": "25 < yield <= 35"},
                {"key": "F", "label": "F Category ( 0 > < 25 Tonnes )", "rule": "0 < yield <= 25"},
                {"key": "G", "label": "G Category ( 0 Tonnes )", "rule": "yield <= 0 OR Crushed_Qty = 0"},
            ],
            "columns_per_group": ["Count", "% (Count / CatTotalCount)", "Extent", "% (Extent / CatTotalExtent)", "Quantity", "% (Qty / CatTotalQty)"],
            "contribution_row": (
                "Bottom '% Contribution' row shows 0 in Count/Extent/Quantity cells and the "
                "percentage share of each Farmer Type relative to the Grand Total."
            ),
        },
        "crop_life_cycle_by_farmer_type": {
            "source_column": "MIS_CMS_Plotwise_Supply.NoDays (= DATEDIFF(day, DateOfPlantRatoon, PlotOverDate))",
            "median_days": "ROUND(PERCENTILE_CONT(0.5) of plot NoDays, 0) per Farmer Type and Total Count.",
            "average_days": "ROUND(AVG(CAST(NoDays AS FLOAT)), 0) per Farmer Type and Total Count.",
        },
        "harvesting_cycle_in_days": {
            "grain": "Plot-level rows in MIS_CMS_Plotwise_Supply",
            "buckets": [
                {"key": "delayed_gt_360", "label": "Delayed > 360", "rule": "NoDays > 360"},
                {"key": "ontime_le_360", "label": "On Time <= 360", "rule": "330 < NoDays <= 360"},
                {"key": "ontime_le_330", "label": "On Time <= 330", "rule": "300 < NoDays <= 330"},
                {"key": "low_le_300", "label": "Low Mature <= 300", "rule": "270 < NoDays <= 300"},
                {"key": "low_le_270", "label": "Low Mature <= 270", "rule": "240 < NoDays <= 270"},
                {"key": "low_le_240", "label": "Low Mature <= 240", "rule": "210 < NoDays <= 240"},
                {"key": "low_le_210", "label": "Low Mature <= 210", "rule": "180 < NoDays <= 210"},
                {"key": "low_le_180", "label": "Low Mature <= 180", "rule": "NoDays <= 180"},
            ],
            "columns_per_group": ["Count (plots)", "%", "Extent", "%", "Quantity", "%", "Yield (Quantity / Extent)"],
            "note": "Harvesting ON-TIME days varies based on Variety.",
        },
    },
    "registration_overview": {
        "source": (
            "dbo.MIS_CMS_Registration filtered by RegisteredDate >= fy_start AND "
            "RegisteredDate < as_on_end_exclusive (+ unit/division filters)."
        ),
        "crop_table": {
            "mapping": {
                "P": "Plant",
                "R-1": "RATOON-1",
                "R-2": "RATOON-2",
                "R-3": "RATOON-3",
                "R-4": "RATOON-4",
                "R-5+": ">= RATOON-5",
            },
            "columns": ["Acre (ROUND(SUM(Extent), 0))", "Percentage (ROUND(100 * Acre / TotalAcre, 0))"],
        },
        "variety_table": {
            "rule": "Top 5 varieties ordered by SUM(Extent) descending; remaining grouped under 'Others', plus 'Total'.",
            "columns": ["Acre", "Percentage"],
        },
        "category_of_farmers_matrix": {
            "current_fy_farmers_details": {
                "no_of_farmers": "COUNT(DISTINCT RyotM_UID) in current FY window",
                "pct_of_farmers": "ROUND(100 * cat_farmers / total_farmers, 0)",
                "extent_acres": "ROUND(SUM(Extent), 0)",
                "avg_land_holding_acres": "ROUND(SUM(Extent) / NULLIF(COUNT(DISTINCT RyotM_UID), 0), 0)",
                "avg_plots_registered": "ROUND(COUNT(*) / NULLIF(COUNT(DISTINCT RyotM_UID), 0), 0)",
                "pct_of_land_contribution": "ROUND(100 * cat_extent / total_extent, 0)",
            },
            "farmers_run_rate_details": {
                "retention_pct": (
                    "ROUND(100 * COUNT(DISTINCT farmers in BOTH Prev FY & Current FY) / "
                    "NULLIF(Prev_FY_Farmers, 0), 0) where Prev FY is [prev_fy_start, fy_start)."
                ),
                "new_farmers_added": "COUNT(DISTINCT Current FY farmers NOT in Prev FY).",
                "pct_new_farmers_added": "ROUND(100 * new_farmers / NULLIF(current_fy_farmers, 0), 0)",
                "farmers_exited": (
                    "COUNT(DISTINCT farmers in MIS_CMS_Plot_DisposalExtent within [period_start, period_end) "
                    "with DisposalType IN ('PERISHED', 'O.D', 'LOCAL CRUSHING', 'DIVERT TO OTHER FACTORY') "
                    "AND NOT re-registered in Current Period)."
                ),
                "pct_farmers_exited": "ROUND(100 * exited_farmers / NULLIF(current_fy_farmers, 0), 0)",
                "net_addition": "new_farmers_added - farmers_exited",
            },
            "marketing_schemes_subsidies": {
                "ssl_schemes_pct": (
                    "Not available in MIS_AI (ERP Marketing Schemes / Subsidies enrollment table is not "
                    "replicated to MIS_AI; rendered as N/A)."
                ),
            },
            "drip_irrigation_details": {
                "drip_registration_pct": (
                    "ROUND(100 * SUM(CASE WHEN Dripflag = 1 THEN Extent ELSE 0 END) / "
                    "NULLIF(SUM(Extent), 0), 0) from MIS_CMS_Registration."
                ),
            },
            "ssl_other_service_details": {
                "crop_loan_availed_pct": (
                    "ROUND(100 * COUNT(DISTINCT farmers with COALESCE(CropLoanFeasibility_UID, 0) > 0 "
                    "OR COALESCE(CroploanGenerated, 0) = 1) / NULLIF(current_fy_farmers, 0), 0)."
                ),
                "ssl_inputs_availed_pct": (
                    "Not available in MIS_AI (full SSL Inputs / Chemical / Fertilizer issue table is not "
                    "replicated to MIS_AI; only seed receipts exist in MIS_CMS_Setts_Supply_Receipt; "
                    "rendered as N/A)."
                ),
            },
            "nil_supplied_details": {
                "nil_supplied_extent_pct": (
                    "ROUND(100 * SUM(CASE WHEN COALESCE(Crushed_Qty, 0) = 0 THEN Extent ELSE 0 END) / "
                    "NULLIF(SUM(Extent), 0), 0) from MIS_CMS_Plotwise_Supply."
                ),
            },
        },
    },
}


def get_cane_harvest_report_knowledge_context() -> str:
    """Return a concise prompt-ready summary of the Cane Harvest Report knowledge base."""
    kb = CANE_HARVEST_REPORT_KNOWLEDGE_BASE
    return "\n".join(
        [
            "CANE HARVEST REPORT KNOWLEDGE BASE ('cane harvest report'):",
            "- Scope: Supports ALL, SNR, SGA, MOD units and optional division filter (divcd / DivCode) for the selected FY (Apr-Mar ending at as_on_end_exclusive).",
            f"- Farmer Size Classification: {kb['farmer_classification']['calculation']}",
            "- Thresholds: Small (< 2.5 acres), Medium (2.5 - 5.0 acres), Large (> 5.0 acres).",
            "- Page 1 Harvest OverView (MIS_CMS_Plotwise_Supply 1:1 joined with MIS_CMS_Registration by PlotM_uid/PlotM_UID on PlotOverDate):",
            "  * Yield By Farmer Type: Median Yield = PERCENTILE_CONT(0.5) of farmer yield; Average Yield = SUM(Crushed_Qty) / NULLIF(SUM(Extent), 0).",
            "  * Categorisation (Avg.Yield): Farmer-level yield slabs A+(>75), A(65-75), B(55-65), C(45-55), D(35-45), E(25-35), F(0><25), G(0) with Count/%/Extent/%/Quantity/% + Total + % Contribution.",
            "  * Crop Life Cycle: Median & Average NoDays per Farmer Type and Total Count.",
            "  * Harvesting Cycle In Days: Plot-level buckets (Delayed >360, On Time <=360, On Time <=330, Low Mature <=300/270/240/210/180) with Count/%/Extent/%/Quantity/%/Yield.",
            "- Page 2 Registration OverView (MIS_CMS_Registration on RegisteredDate + Plot_DisposalExtent + Plotwise_Supply):",
            "  * Crop (Plant, RATOON-1..4, >= RATOON-5) & Variety (Top 5 + Others) in Acres and %.",
            "  * Category of Farmers: Current FY Farmers Details, Farmers Run Rate (Retention %, New vs Prev FY, Exited from non-crush Disposal without re-reg, Net Addition), Dripflag %, CropLoan %, Nil Supplied Extent % (Crushed_Qty=0).",
            "  * Unavailable in MIS_AI: % Availed SSL Schemes and % SSL Inputs Availed are marked N/A because those ERP tables are not replicated in MIS_AI.",
        ]
    )

