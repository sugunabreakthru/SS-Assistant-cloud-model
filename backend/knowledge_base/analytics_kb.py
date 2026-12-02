"""
Analytics Knowledge Base ('analytics') for Sakthi Sugars AI Assistant.

Centralizes all authoritative business definitions, filter/period resolution
rules, source table mappings, SQL calculation expressions, standing-season
fallbacks, data availability caveats, and prompt context for every
functionality under the Analytics workspace:
1. Dynamic Filters (Season, Financial Year, Unit, Division, Period / Custom Range)
2. Season Progress (Crushing & Standing Planting Phase Fallback)
3. Target Achievement & YoY Delta
4. Cane Crushing Trend (Monthly / Weekly / Yearly × Crushed / Supply / Recovery / Yield)
5. Cane Conversion Funnel (Target → Registered → Plot-Over → Surveyed → Crushed)
6. Key Insights (AI Executive Directional Alerts & Chat Drilldown)
7. Target vs Actual (Plant, Ratoon, Total Registration, Harvested / Plot-Over)
8. Division Wise Performance (Top 3 & Full Searchable/Sortable All-Divisions Modal)
9. Balance Area / Disposal Type (Standing Extent + Plot Disposal Breakdown)
10. Season Performance Comparison (Rolling 3 Operational Crushing Seasons & 2Y Change)
11. Variety-wise Performance (Top 4 Varieties + Others; Registration Mode Fallback)
12. Crop Loan & Support / Operational Spend Overview (Financing Acres vs Spend ₹ Cr)
13. Multi-Section CSV Export
"""

from datetime import date
from typing import Any

from .tables.historical_sugar_recovery_rate_kb import (
    KNOWLEDGE_METADATA as HISTORICAL_RECOVERY_KB,
)

ANALYTICS_MONTH_ABBR: list[str] = [
    "", "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
]

ANALYTICS_UNIT_LABELS: dict[str, str] = {
    "SNR": "Unit 1 - Sakthinagar (SNR)",
    "SGA": "Unit 2 - Sivaganga (SGA)",
    "MOD": "Unit 4 - Modakurichi (MOD)",
}

ANALYTICS_UNIT_SHORT_LABELS: dict[str, str] = {
    "SNR": "Unit I - SNR",
    "SGA": "Unit II - SGA",
    "MOD": "Unit IV - MOD",
}

ANALYTICS_PERIOD_PRESETS: list[dict[str, str]] = [
    {"value": "FULL", "label": "Full Season / Period"},
    {"value": "CUSTOM", "label": "Custom Month Range"},
]

ANALYTICS_FINANCING_CASE_SQL: str = (
    "CASE "
    "WHEN COALESCE(R.CropLoanFeasibility_UID, 0) > 0 OR COALESCE(R.CroploanGenerated, 0) = 1 THEN 'Crop Loan' "
    "WHEN R.Dripflag = 1 THEN 'Drip Irrigation' "
    "WHEN COALESCE(R.PartyBankM_UID, 0) > 0 THEN 'Bank-Linked' "
    "ELSE 'Others / Direct' "
    "END"
)

ANALYTICS_FINANCING_ORDER: dict[str, int] = {
    "Crop Loan": 1,
    "Drip Irrigation": 2,
    "Bank-Linked": 3,
    "Others / Direct": 4,
}

ANALYTICS_SOURCE_NOTES: dict[str, str] = {
    "season_progress_crushing": (
        "Season window from dbo.Trn_Date_Mst; elapsed & active days from dbo.mis_cms_weighment."
    ),
    "season_progress_standing": (
        "Planting progress tracked from dbo.MIS_CMS_Registration (crushing has not started for this season)."
    ),
    "recovery_trend": (
        "Sugar Recovery (%) is published at company annual level in Annual Report (Sugar_Data.xlsx); "
        "Monthly/Weekly trend overlays live Plot Yield (T/Acre) from dbo.MIS_CMS_Plotwise_Supply."
    ),
    "conversion_funnel": (
        "Target (MIS_CMS_Target_data) → Registered & Plot-Over (MIS_CMS_Registration) "
        "→ Surveyed (MIS_CMS_Plotwise_Supply) → Crushed (mis_cms_weighment)."
    ),
    "target_vs_actual": (
        "Targets from dbo.MIS_CMS_Target_data; Actuals from dbo.MIS_CMS_Registration."
    ),
    "balance_with_disposal": (
        "Standing Balance Area from dbo.MIS_CMS_Registration; Disposal breakdown from dbo.MIS_CMS_Plot_DisposalExtent."
    ),
    "balance_registration_only": (
        "Standing Balance Area vs Plot-Over Extent from dbo.MIS_CMS_Registration."
    ),
    "support_overview": (
        "Financing & Drip coverage from dbo.MIS_CMS_Registration "
        "(CropLoanFeasibility_UID, CroploanGenerated, Dripflag, PartyBankM_UID); "
        "Ops Spend from dbo.mis_cms_weighment & dbo.MIS_CMS_Setts_Supply_Receipt."
    ),
}


def next_month_start(year: int, month: int) -> date:
    """Return the exclusive first-day boundary of the month following (year, month)."""
    if month == 12:
        return date(year + 1, 1, 1)
    return date(year, month + 1, 1)


def resolve_analytics_date_window(
    season: int,
    financial_year: str,
    period: str,
    start_year: int | None,
    start_month: int | None,
    end_year: int | None,
    end_month: int | None,
) -> tuple[date | None, date | None]:
    """
    Resolve the optional [range_start, range_end) date window for Analytics filters.
    Returns (None, None) when FULL period with ALL financial year is selected so full
    crushing/planting activity for the selected season is included.
    """
    fy_clean = (financial_year or "ALL").strip().upper()
    period_clean = (period or "FULL").strip().upper()

    if period_clean == "CUSTOM" and start_year and start_month and end_year and end_month:
        s_dt = date(int(start_year), int(start_month), 1)
        e_dt = next_month_start(int(end_year), int(end_month))
        if e_dt <= s_dt:
            raise ValueError("End period cannot be earlier than start period.")
        return s_dt, e_dt

    base_fy = int(fy_clean) if fy_clean != "ALL" and fy_clean.isdigit() else None

    if period_clean in {"H1", "H2", "Q1", "Q2", "Q3", "Q4"}:
        yr = base_fy if base_fy is not None else int(season)
        preset_bounds = {
            "H1": (date(yr, 4, 1), date(yr, 10, 1)),
            "H2": (date(yr, 10, 1), date(yr + 1, 4, 1)),
            "Q1": (date(yr, 4, 1), date(yr, 7, 1)),
            "Q2": (date(yr, 7, 1), date(yr, 10, 1)),
            "Q3": (date(yr, 10, 1), date(yr + 1, 1, 1)),
            "Q4": (date(yr + 1, 1, 1), date(yr + 1, 4, 1)),
        }
        return preset_bounds[period_clean]

    if base_fy is not None:
        return date(base_fy, 4, 1), date(base_fy + 1, 4, 1)

    return None, None


def get_analytics_annual_recovery_map() -> dict[int, float]:
    """Load verified annual company-wide Sugar Recovery (%) benchmarks from Historical Recovery KB."""
    out: dict[int, float] = {}
    for item in HISTORICAL_RECOVERY_KB.get("reported_data", []):
        if item.get("Year") and item.get("RecoveryRate") is not None:
            out[int(item["Year"])] = float(item["RecoveryRate"])
    for yr, item in (HISTORICAL_RECOVERY_KB.get("additional_verified_data") or {}).items():
        if item.get("RecoveryRate") is not None:
            out[int(yr)] = float(item["RecoveryRate"])
    return out


ANALYTICS_KNOWLEDGE_BASE: dict[str, Any] = {
    "knowledge_base_name": "analytics",
    "name": "analytics",
    "title": "Sakthi Sugars Analytics Knowledge Base",
    "version": "1.0.0",
    "description": (
        "Authoritative calculation rules, table mappings, UI widget contracts, "
        "fallbacks, and data caveats governing the Sakthi Sugars AI Analytics workspace."
    ),
    "filters_and_scope": {
        "supported_units": {
            "ALL": "All Units (SNR + SGA + MOD)",
            **ANALYTICS_UNIT_LABELS,
        },
        "unit_short_labels": ANALYTICS_UNIT_SHORT_LABELS,
        "division_scope": (
            "Optional single division name (e.g. BHAVANI, SAKTHINAGAR, ANTHIYUR) filtered cleanly "
            "with LTRIM(RTRIM(<div_col>)) = :division_name and grouped under its parent Unit in the UI. "
            "All 36 divisions align across Registration, Plotwise Supply, Weighment, and Target tables."
        ),
        "default_season_rule": (
            "Defaults to MAX(CAST(wgt_season AS INT)) from dbo.mis_cms_weighment (latest active crushing season, e.g. 2025 -> 2025-26) "
            "so all crushing, trend, funnel, division, and variety views load with rich operational data, while newer "
            "standing/planting seasons from dbo.MIS_CMS_Registration (e.g. 2026-27) remain selectable."
        ),
        "financial_year_and_periods": {
            "financial_years": "Indian FY (Apr–Mar) from dbo.Trn_Date_Mst; 'ALL' matches the full selected season without calendar cropping.",
            "presets": ANALYTICS_PERIOD_PRESETS,
            "custom_validation": "When period='CUSTOM', start_year/start_month through end_year/end_month is inclusive and end must be >= start.",
        },
        "sql_compatibility_and_caveats": [
            "CLR FORMAT() is disabled on SQL Server MIS_AI (Error 6511). Always use YEAR()/MONTH() or DATEPART(ISO_WEEK, dt).",
            "dbo.MIS_CMS_Plotwise_Supply.season is VARCHAR(20) (:season_str / TRY_CAST), whereas Registration.season, weighment.wgt_season, Target_data.season, and Plot_DisposalExtent.Season are numeric (:season).",
            "Exclude dbo.MIS_CMS_Cane_Divertion from diversion totals due to duplicated wgt_uid rows in season 2024.",
            "Monthly/unit Sugar Production and monthly Sugar Recovery % do not exist in MIS_AI; Recovery displays verified company-wide Annual Report benchmarks from historical_sugar_recovery_rate_kb.py.",
            "No rupee equipment-loan or land-development-loan principal ledger exists in MIS_AI (Insuranceamt is 0); Farmer Financing uses Registration loan/drip/bank flags in Acres & Farmers, paired with Ops Spend in INR Cr from weighment & setts receipts.",
        ],
    },
    "functionalities": {
        "season_progress": {
            "widget": "Row 1 Left Banner — Season / Financial Year Progress (with Q1–Q4 Quarters)",
            "source_tables": ["dbo.Trn_Date_Mst", "dbo.mis_cms_weighment", "dbo.MIS_CMS_Registration"],
            "formulas": {
                "cycle_modes": "Season runs Oct–Sep (Q1: Oct–Dec, Q2: Jan–Mar, Q3: Apr–Jun, Q4: Jul–Sep); Financial Year runs Apr–Mar (Q1: Apr–Jun, Q2: Jul–Sep, Q3: Oct–Dec, Q4: Jan–Mar).",
                "total_days": "COUNT(*) FROM dbo.Trn_Date_Mst WHERE CrushingSeason/FinancialYear = :year_str (defaults to 365).",
                "elapsed_days": "MAX(0, MIN(total_days, DATEDIFF(day, period_start, MAX(WeighmentDate)) + 1)).",
                "active_days": "COUNT(DISTINCT CAST(WeighmentDate AS DATE)) in active cycle.",
                "progress_pct": "ROUND(MIN(100.0, (elapsed_days / MAX(1, total_days)) * 100.0), 1).",
                "quarters": "Q1–Q4 elapsed_days, total_days, progress_pct, active_days, and crushed_mt aligned to Season (Oct–Sep) or FY (Apr–Mar).",
                "standing_season_fallback": (
                    "If no weighments exist (e.g. 2026-27), compute elapsed_days & active_days from "
                    "dbo.MIS_CMS_Registration."
                ),
            },
        },
        "target_achievement": {
            "widget": "Row 1 Right Banner — Target Achievement (with Q1–Q4 Quarterly Breakdown)",
            "source_tables": ["dbo.MIS_CMS_Target_data", "dbo.MIS_CMS_Registration"],
            "formulas": {
                "actual_acres": "SUM(ISNULL(R.Extent, 0)) for selected Season or FY Apr–Mar date window.",
                "target_acres": "SUM(ISNULL(T.Plant_extent, 0) + ISNULL(T.Ratoon_extent, 0)) for selected Season or FY Apr–Mar date window.",
                "achievement_pct": "ROUND((actual_acres / NULLIF(target_acres, 0)) * 100.0, 1).",
                "delta_pct": "ROUND(achievement_pct(current) - achievement_pct(previous), 1).",
                "quarters": "Q1–Q4 target_acres, actual_acres, and achievement_pct grouped by Target_Date / RegisteredDate quarter.",
            },
        },
        "crushing_trend": {
            "widget": "Row 2 Left — Cane Crushing Trend (Dual-Axis Line Graph)",
            "granularities": ["monthly", "weekly (ISO_WEEK)", "yearly"],
            "metrics": {
                "crushed": "Primary Line = SUM(W.NetWeight) from dbo.mis_cms_weighment; Overlay Line = Plot Yield (Monthly/Weekly) or Recovery % (Yearly company-wide).",
                "supply": "Primary Line = SUM(P.Crushed_Qty) from dbo.MIS_CMS_Plotwise_Supply; grouped by PlotOverDate (Monthly/Weekly) or Season/FY (Yearly).",
                "recovery": "Company-wide Annual Report Sugar Recovery (%) series from 2021 onward (historical_sugar_recovery_rate_kb.py).",
                "yield": "Primary Line = Surveyed Harvested Extent (Acres) and Overlay Line = SUM(P.Crushed_Qty) / NULLIF(SUM(P.Extent), 0) from dbo.MIS_CMS_Plotwise_Supply.",
            },
            "trimming_rule": "Monthly series spans from the first month with weighment (>0) to the last month with weighment; Yearly filters out 0-weighment seasons when crushing seasons exist.",
        },
        "conversion_funnel": {
            "widget": "Row 2 Center — Cane Conversion Funnel",
            "stages": [
                {"step": 1, "key": "target", "label": "Target Area", "source": "dbo.MIS_CMS_Target_data", "formula": "SUM(Plant_extent + Ratoon_extent)"},
                {"step": 2, "key": "registered", "label": "Registered", "source": "dbo.MIS_CMS_Registration", "formula": "SUM(Extent) + COUNT(DISTINCT RyotM_UID)"},
                {"step": 3, "key": "plot_over", "label": "Plot-Over / Harvested", "source": "dbo.MIS_CMS_Registration", "formula": "SUM(Extent) WHERE PlotOverDate > '1900-01-01' AND PlotOverDate <= CAST(GETDATE() AS DATE)"},
                {"step": 4, "key": "surveyed", "label": "Surveyed Supply", "source": "dbo.MIS_CMS_Plotwise_Supply", "formula": "SUM(Extent) & SUM(Total_Qty)"},
                {"step": 5, "key": "crushed", "label": "Crushed", "source": "dbo.mis_cms_weighment", "formula": "Deduplicated SUM(extent) by PlotM_UID & SUM(NetWeight)"},
            ],
            "conversion_rule": "Stage conversion_pct = ROUND((stage[i].value / stage[i-1].value) * 100.0, 1).",
        },
        "key_insights": {
            "widget": "Row 2 Right — Key Insights (AI)",
            "insight_slots": [
                "YoY Cane Supply % change vs prior season with leading division callout (or standing-season planting progress).",
                "Current season Target Achievement % and percentage-point variance vs previous season (or 3-season area shift).",
                "YoY Plot Yield (T/Acre) % improvement/decline vs prior season.",
                "Current Standing Balance Area awaiting harvest + Perished / Crop Loss Acres alert.",
            ],
            "chat_handoff": "Supports launching AI Chat with the active filtered Season, Unit, and Division context.",
        },
        "target_vs_actual": {
            "widget": "Row 3 Left — Target vs Actual",
            "source_tables": ["dbo.MIS_CMS_Target_data", "dbo.MIS_CMS_Registration"],
            "rows": [
                "Plant Registration: R.PlantRatoon = 'P' vs SUM(T.Plant_extent)",
                "Ratoon Registration: R.PlantRatoon LIKE 'R%' vs SUM(T.Ratoon_extent)",
                "Total Cane Registration: SUM(R.Extent) vs SUM(T.Plant_extent + T.Ratoon_extent)",
                "Harvested / Plot-Over: SUM(R.Extent WHERE valid PlotOverDate) vs Total Registered Extent",
            ],
            "status_thresholds": "good >= 92.0%, warn >= 75.0%, low < 75.0%.",
        },
        "division_wise_performance": {
            "widget": "Row 3 Center — Unit (Top 3) / Division Performance (Top 5 & Bottom 5 Tabs + View All Modal)",
            "source_tables": ["dbo.MIS_CMS_Registration", "dbo.MIS_CMS_Plotwise_Supply"],
            "scope_behavior": (
                "When Unit='ALL' and Division='ALL', aggregates and ranks Top 3 Units (mode='unit'). "
                "When a specific Unit or Division is selected, ranks Top 5 and Bottom 5 least-performing Divisions (mode='division')."
            ),
            "join_pattern": "CTE Reg FULL OUTER JOIN CTE Sup on trimmed unit_code (and division name when mode='division').",
            "ranking_order": "ORDER BY cane_crushed_mt DESC, registered_area DESC.",
            "columns": ["Rank", "Unit", "Division", "Registered Area (Acres)", "Farmers", "Surveyed Area (Acres)", "Cane Crushed (MT)", "Yield (T/Acre)"],
        },
        "balance_area_and_disposal_type": {
            "widget": "Row 3 Right — Balance Area / Disposal Type (Donut)",
            "source_tables": ["dbo.MIS_CMS_Registration", "dbo.MIS_CMS_Plot_DisposalExtent"],
            "buckets": {
                "Supplied to Crushing": "SUM(odextent WHERE UPPER(DisposalType) = 'SUPPLY TO CRUSHING')",
                "Balance Area (Standing)": "SUM(Extent WHERE PlotOverDate IS NULL OR PlotOverDate = '1900-01-01' OR PlotOverDate > GETDATE())",
                "Perished / Crop Loss": "SUM(odextent WHERE UPPER(DisposalType) = 'PERISHED')",
                "Setts & Other Disposals": "CUT FOR SETTS + O.D + LOCAL CRUSHING + DIVERT TO OTHER FACTORY + CROP TRANSFER",
            },
            "fallback": "If Plot_DisposalExtent is empty for a scope/season, plot Standing Balance Area vs Plot-Over / Harvested from MIS_CMS_Registration.",
        },
        "season_performance_comparison": {
            "widget": "Row 4 Left — Season Performance Comparison",
            "season_selection": "Last 3 operational crushing seasons from dbo.mis_cms_weighment <= selected_season (unfiltered by period preset for YoY comparability; respects Unit & Division filters).",
            "metrics": [
                "Cane Supply (MT) from dbo.MIS_CMS_Plotwise_Supply (Crushed_Qty)",
                "Cane Crushing (MT) from dbo.mis_cms_weighment (NetWeight)",
                "Yield (T/Acre) from dbo.MIS_CMS_Plotwise_Supply",
                "Registered Area (Acres) from dbo.MIS_CMS_Registration",
                "Registered Farmers (COUNT(DISTINCT RyotM_UID)) from dbo.MIS_CMS_Registration",
                "Newly Registered Farmers (SUM(new_farmer_nos) from deduplicated half-FY snapshots; includes brand-new and returning re-registered farmers) from dbo.MIS_CMS_FARMER_COUNT_DATA1",
                "Exit Farmers (SUM(discontined_nos) from deduplicated half-FY snapshots; farmers registered in consecutive years who did not re-register) from dbo.MIS_CMS_FARMER_COUNT_DATA1",
            ],
            "change_formula": "YoY Change (%) per season (2nd and 3rd columns) = ROUND(((val[i] - val[i-1]) / NULLIF(val[i-1], 0)) * 100.0, 1).",
        },
        "variety_wise_performance": {
            "widget": "Row 4 Center — Variety-wise Performance",
            "source_tables": ["dbo.MIS_CMS_Plotwise_Supply", "dbo.MIS_CMS_Registration"],
            "grouping": "Top 4 varieties ordered by crushed_mt DESC (or area_acres DESC) + aggregated 'Others' row.",
            "standing_fallback": "Automatically falls back to dbo.MIS_CMS_Registration.varietyname (mode='registration') when Plotwise_Supply has no rows yet.",
        },
        "crop_loan_and_ops_spend_overview": {
            "widget": "Row 4 Right — Crop Loan & Support / Ops Spend Overview (Donut)",
            "modes": {
                "financing": {
                    "unit": "Acres & Farmers",
                    "source": "dbo.MIS_CMS_Registration",
                    "precedence_sql": ANALYTICS_FINANCING_CASE_SQL,
                    "buckets": ["Crop Loan", "Drip Irrigation", "Bank-Linked", "Others / Direct"],
                },
                "ops_spend": {
                    "unit": "INR Crores (dividing Rupees by 10,000,000)",
                    "sources": ["dbo.mis_cms_weighment", "dbo.MIS_CMS_Setts_Supply_Receipt"],
                    "components": [
                        "Cutting Charges = SUM(ISNULL(W.NetWeight, 0) * ISNULL(W.CuttingRate, 0))",
                        "Transport Charges = SUM(ISNULL(W.NetWeight, 0) * ISNULL(W.TransportRate, 0))",
                        "Setts Seed Value = SUM(ISNULL(S.Rec_Qtyintonnes, 0) * ISNULL(S.Rec_Rate, 0))",
                        "Setts Trans. & Subsidy = SUM(ISNULL(S.Rec_tr_amount, 0) + ISNULL(S.Rec_tr_subs_amount, 0))",
                    ],
                },
            },
        },
        "csv_export": {
            "widget": "Topbar Export Button",
            "sections": [
                "Active Filter Header",
                "Target vs Actual",
                "Cane Conversion Funnel",
                "All Divisions Performance",
                "Variety-wise Performance",
            ],
        },
    },
}


def get_analytics_knowledge_context() -> str:
    """Return a concise prompt-ready summary of the Analytics Knowledge Base ('analytics')."""
    lines = [
        "=== ANALYTICS KNOWLEDGE BASE ('analytics') ===",
        "Filters: Season (latest active wgt_season or 2026 standing), FY (Apr-Mar/ALL), Unit (SNR, SGA, MOD, ALL), Division, Period (FULL, CUSTOM).",
        "Metrics & Modules:",
        "- Season Progress & Target Achievement: crushing span + Target % = Registration Extent / Target (Plant_extent + Ratoon_extent) * 100.",
        "- Cane Crushing Trend & Comparison: Monthly/Weekly/Yearly SUM(NetWeight) from mis_cms_weighment; Yield = SUM(Crushed_Qty)/SUM(Extent) from Plotwise_Supply; Recovery from Sugar_Data.xlsx.",
        "- Cane Conversion Funnel & Target vs Actual: Target_data (Plant+Ratoon) -> Registered/Plot-Over (Registration) -> Surveyed (Plotwise_Supply) -> Crushed (mis_cms_weighment).",
        "- Unit/Division & Variety Performance: CTE FULL OUTER JOIN of Registration & Plotwise_Supply ordered by Cane Crushed (MT) DESC.",
        "- Balance Area / Disposal Type: Standing Balance (Registration) + Plot_DisposalExtent (Crushing, Perished, Setts, Others).",
        f"- Crop Loan & Support / Ops Spend Overview: Registration Financing [{ANALYTICS_FINANCING_CASE_SQL}]; Ops Spend sums Cutting/Transport from mis_cms_weighment + Setts from MIS_CMS_Setts_Supply_Receipt.",
        "Caveats: Avoid SQL FORMAT() (CLR disabled) and avoid summing MIS_CMS_Cane_Divertion due to duplicate 2024 rows.",
    ]
    return "\n".join(lines)

