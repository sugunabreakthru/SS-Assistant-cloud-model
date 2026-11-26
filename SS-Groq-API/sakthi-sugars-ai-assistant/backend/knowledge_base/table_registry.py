"""
Central Table Registry for Sakthi Sugars Database.
Lightweight catalog used to identify the authoritative table without loading detailed knowledge bases into LLM prompts.
"""

from typing import Any
from .tables import (
    mis_cms_weighment_kb,
    mis_cms_registration_kb,
    mis_cms_plotwise_supply_kb,
    mis_cms_farmer_count_kb,
    mis_rainfall_data_kb,
    mis_cms_target_data_kb,
    mis_cms_setts_supply_receipt_kb,
    mis_cms_cane_diversion_kb,
    mis_cms_plot_disposal_extent_kb,
    mis_cms_md_registration_review_kb,
    trn_date_mst_kb,
    mis_cms_parameterm_kb,
    historical_sugar_recovery_rate_kb,
)

TABLE_REGISTRY: dict[str, dict[str, Any]] = {
    "mis_cms_weighment": {
        "table_id": "mis_cms_weighment",
        "full_table_name": "dbo.mis_cms_weighment",
        "is_sql_table": True,
        "short_purpose": "Authoritative weighbridge transaction log for sugarcane receipts, cane crushing, factory supply channels (Registered, Unregistered, Broker, Other Mills), transport logistics, and cutting/transport rates.",
        "important_columns": [
            "NetWeight", "wgt_season", "WeighmentDate", "plottype", "Location_cd",
            "division", "section", "village", "taluk", "ryotno", "ryotname",
            "vehtype", "har_size", "BurntCane", "DieselQty", "CuttingRate", "TransportRate"
        ],
        "supported_business_topics": [
            "cane_crushing", "cane_crushed", "cane_supply", "total_cane_supplied", "factory_receipts",
            "supply_channels", "registered_supply", "unregistered_supply", "broker_supply",
            "other_mills_supply", "crushing_season", "weighbridge", "transport_logistics", "burnt_cane"
        ],
        "related_table_ids": ["mis_cms_plotwise_supply", "mis_cms_registration", "trn_date_mst", "mis_rainfall_data", "mis_cms_cane_diversion"],
        "module": mis_cms_weighment_kb,
        "keywords": [
            "crushing", "crushed", "weighment", "weighbridge", "cane supply", "cane supplied", "total cane supplied",
            "total cane crushing", "sugar production", "sugar produced", "plottype", "supply channel",
            "broker", "other mills", "oth.mill", "unregistered", "tare weight", "gross weight", "net weight",
            "burnt cane", "vehtype", "transport rate", "cutting rate", "wgt_season"
        ],
    },
    "mis_cms_registration": {
        "table_id": "mis_cms_registration",
        "full_table_name": "dbo.MIS_CMS_Registration",
        "is_sql_table": True,
        "short_purpose": "Authoritative master agreement registry for sugarcane farmer registrations, committed acreage/extent, cane varieties, plant/ratoon stages, standing crop balance area, irrigation facilities, agricultural loans, and financial/seasonal year-wise extent calculations.",
        "important_columns": [
            "RyotM_UID", "PlotM_UID", "Extent", "season", "location_cd",
            "division", "section", "village", "taluk", "varietyname",
            "PlantRatoon", "DateOfPlantRatoon", "PlotOverDate", "Dripflag", "irrigation", "RegisteredDate", "CropLoanFeasibility_UID"
        ],
        "supported_business_topics": [
            "registered_farmers", "farmer_registration", "registered_extent", "registered_area", "acreage",
            "standing_crop_balance_area", "balance_area", "cane_agreements", "drip_irrigation", "crop_loans",
            "plant_cane", "ratoon_cane", "varieties", "financial_year_extent", "seasonal_year_extent",
            "planting_extent", "ratoon_extent", "year_wise_extent", "unit_wise_registration"
        ],
        "related_table_ids": ["mis_cms_weighment", "mis_cms_plotwise_supply", "trn_date_mst", "mis_cms_setts_supply_receipt", "mis_cms_md_registration_review"],
        "module": mis_cms_registration_kb,
        "keywords": [
            "registered farmer", "registered farmers", "farmers registered", "farmer registration",
            "cane registration", "unit-wise cane registration", "season-wise registration",
            "season wise registration", "registration data",
            "how many farmers are registered", "how many farmers registered", "registered in unit",
            "registered area", "registered extent", "cane extent", "cultivated area", "acreage", "acres",
            "extent", "standing crop", "balance area", "bal_extent", "unharvested", "drip", "dripflag",
            "borewell", "irrigation", "crop loan", "fertilizer loan", "planting agreement",
            "financial year", "seasonal year", "fy", "sy", "planting extent", "ratoon extent",
            "financial year-wise", "seasonal year-wise", "season-wise extent", "year-wise extent",
            "compare financial year", "compare seasonal year"
        ],
    },
    "mis_cms_plotwise_supply": {
        "table_id": "mis_cms_plotwise_supply",
        "full_table_name": "dbo.MIS_CMS_Plotwise_Supply",
        "is_sql_table": True,
        "short_purpose": "Plot-level agricultural survey records tracking cane yield per acre (Crushed_Qty / Extent in Tonnes/Acre), plot disposal breakdown across crushed, diverted, and seed setts, high-yield farmers (>40T/acre), and field eligibility for mechanized harvesting (Harvester_flag = 'H').",
        "important_columns": [
            "FarmerNo", "Farmer_name", "PlotNo", "PlotOverDate", "season", "Location_cd",
            "Division_Name", "Section_Name", "Extent", "Crushed_Qty",
            "Diverted_Qty", "Setts_Qty", "Total_Qty", "Harvester_flag", "PlantSpacing", "SpecialType"
        ],
        "supported_business_topics": [
            "plotwise_yield", "cane_supplied_extent_yield", "unit_wise_yield", "past_5_years_yield", "average_yield", "yield_per_acre", "tonnes_per_acre", "high_yield_farmers",
            "consistently_high_yields", "yield_slabs", "plot_disposal", "crushed_qty", "diverted_qty",
            "setts_qty", "mechanized_harvesting", "harvester_flag", "sectionwise_figures"
        ],
        "related_table_ids": ["mis_cms_weighment", "mis_cms_registration"],
        "module": mis_cms_plotwise_supply_kb,
        "keywords": [
            "yield", "yields", "cane supplied, extent and the yield", "cane supplied extent and yield", "past 5 years cane supplied", "yield of the 3 units", "average yield", "yield per acre", "tonnes per acre", "t/acre",
            "high yield", "high yields", "consistently high yield", "consistently high yields",
            "yield slab", "40t", "more than 40", "plotwise", "plot yield", "farmer yield",
            "harvester_flag", "harvester flag", "harvest_flags", "mechanized harvesting", "mechanised harvesting",
            "eligible for mechanized", "facilitating mechanized", "machine harvesting", "manual harvesting",
            "spacing", "4.5 ft", "4.5 feet", "4.5ft", "sectionwise figures", "cane supplied-extent-avg yield"
        ],
    },
    "mis_cms_farmer_count": {
        "table_id": "mis_cms_farmer_count",
        "full_table_name": "dbo.MIS_CMS_FARMER_COUNT_DATA1",
        "is_sql_table": True,
        "short_purpose": "Daily and periodic reporting table tracking the net active farmer base: opening numbers/extents, additions from new farmers and renewals, plot-overs, discontinued/exit farmers, and net closing farmer counts (closing_nos) and extents (closing_extent).",
        "important_columns": [
            "rep_date", "location_cd", "divname", "secname", "closing_nos",
            "closing_extent", "new_farmer_nos", "discontined_nos", "Opening_nos", "Opening_extent", "discontined_extent"
        ],
        "supported_business_topics": [
            "active_farmers_count", "closing_area", "closing_extent", "discontinued_farmers", "exit_farmers",
            "new_farmers", "net_farmer_count", "farmer_master_extension"
        ],
        "related_table_ids": ["mis_cms_registration"],
        "module": mis_cms_farmer_count_kb,
        "keywords": [
            "closing area", "closing extent", "active farmers", "active farmer", "net farmer count",
            "discontinued farmers", "exit farmers", "left sugarcane", "stopped cultivating",
            "new farmers added", "opening extent", "opening nos", "closing nos", "farmer extent report"
        ],
    },
    "mis_rainfall_data": {
        "table_id": "mis_rainfall_data",
        "full_table_name": "dbo.MIS_Rainfall_data",
        "is_sql_table": True,
        "short_purpose": "Daily rainfall, temperature, and humidity records measured across Sakthi Sugars factory agricultural divisions and command areas.",
        "important_columns": [
            "DocumentDate", "season", "Location_cd", "DivShortname", "Location",
            "Rainfallcms", "Minimumtemp", "Maximumtemp", "Humidity"
        ],
        "supported_business_topics": [
            "rainfall", "weather", "temperature", "humidity", "rainfall_comparison", "weather_correlation"
        ],
        "related_table_ids": ["mis_cms_weighment"],
        "module": mis_rainfall_data_kb,
        "keywords": [
            "rainfall", "rain", "rainfallcms", "weather", "temperature", "humidity",
            "rainfall comparison", "rainfall by division", "rainfall increased", "cane supply decreased"
        ],
    },
    "mis_cms_target_data": {
        "table_id": "mis_cms_target_data",
        "full_table_name": "dbo.MIS_CMS_Target_data",
        "is_sql_table": True,
        "short_purpose": "Authoritative planting and registration targets set for each division and section across operating seasons, broken down by plant extent and ratoon extent.",
        "important_columns": [
            "Target_Date", "season", "Location_CD", "division_name", "section_name",
            "Plant_extent", "Ratoon_extent", "Target_To_date", "Weekno"
        ],
        "supported_business_topics": [
            "planting_target", "target_vs_achievement", "target_extent", "divisionwise_target"
        ],
        "related_table_ids": ["mis_cms_registration"],
        "module": mis_cms_target_data_kb,
        "keywords": [
            "target", "targets", "planting target", "target vs achievement", "target to date", "achievement"
        ],
    },
    "mis_cms_setts_supply_receipt": {
        "table_id": "mis_cms_setts_supply_receipt",
        "full_table_name": "dbo.MIS_CMS_Setts_Supply_Receipt",
        "is_sql_table": True,
        "short_purpose": "Authoritative registry for sugarcane setts (seed cane) distribution: supplier ryot records, receiver ryot records, delivered setts quantities (tonnes/numbers), rates, and transport subsidies.",
        "important_columns": [
            "Sup_season", "Rec_Season", "sup_docdate", "Rec_Docdate", "sup_Qtyintonnes",
            "Rec_Qtyintonnes", "sup_division", "Rec_division", "Rec_tr_subs_amount", "SettsReceiver_RyotM_UID"
        ],
        "supported_business_topics": [
            "setts_supply", "setts_receipt", "seed_cane", "seed_distribution", "setts_transport_subsidy"
        ],
        "related_table_ids": ["mis_cms_registration", "mis_cms_plotwise_supply"],
        "module": mis_cms_setts_supply_receipt_kb,
        "keywords": [
            "setts", "setts supply", "setts receipt", "seed cane", "seed distribution",
            "setts transport subsidy", "seed setts", "setts tonnes"
        ],
    },
    "mis_cms_cane_diversion": {
        "table_id": "mis_cms_cane_diversion",
        "full_table_name": "dbo.MIS_CMS_Cane_Divertion",
        "is_sql_table": True,
        "short_purpose": "Authoritative log of sugarcane diverted away from registered factory command units to other Sakthi Sugars units or outside sugar mills.",
        "important_columns": [
            "Registered_unit_name", "Diverted_unit_name", "season", "weighmentdate",
            "netweight", "division", "section"
        ],
        "supported_business_topics": [
            "cane_diversion", "diverted_cane", "inter_unit_diversion", "mill_diversion"
        ],
        "related_table_ids": ["mis_cms_weighment"],
        "module": mis_cms_cane_diversion_kb,
        "keywords": [
            "diversion", "diverted", "diverted cane", "diverted quantity", "diverted unit", "registered unit"
        ],
    },
    "mis_cms_plot_disposal_extent": {
        "table_id": "mis_cms_plot_disposal_extent",
        "full_table_name": "dbo.MIS_CMS_Plot_DisposalExtent",
        "is_sql_table": True,
        "short_purpose": "Authoritative plot disposal extent tracking for off-mill disposals and field crop losses: perished/died crops, cane cut for seed setts, local crushing/jaggery manufacturing, otherwise disposal (O.D), and field transfers.",
        "important_columns": [
            "Season", "DocumentDate", "DisposalType", "odextent", "division", "section", "varietyname"
        ],
        "supported_business_topics": [
            "perished_cane", "crop_loss", "local_crushing", "jaggery", "plot_disposal_loss", "otherwise_disposal"
        ],
        "related_table_ids": ["mis_cms_registration"],
        "module": mis_cms_plot_disposal_extent_kb,
        "keywords": [
            "perished", "perished cane", "perished crop", "crop loss", "died crop",
            "local crushing", "jaggery", "country sugar", "otherwise disposal", "odextent"
        ],
    },
    "mis_cms_md_registration_review": {
        "table_id": "mis_cms_md_registration_review",
        "full_table_name": "dbo.MIS_CMS_MD_Registration_Review",
        "is_sql_table": True,
        "short_purpose": "Company-level monthly executive review tracking reported standing crop balance area (Bal_extent) by factory branch unit, report date (Rep_date), month name (Monname), and financial year (FY_Code).",
        "important_columns": [
            "Rep_date", "Location_cd", "FY_Code", "Monname", "Bal_extent"
        ],
        "supported_business_topics": [
            "executive_balance_review", "monthly_balance_area", "reported_balance_extent"
        ],
        "related_table_ids": ["mis_cms_registration"],
        "module": mis_cms_md_registration_review_kb,
        "keywords": [
            "md registration review", "monthly balance area", "reported balance extent", "balance area for the day"
        ],
    },
    "trn_date_mst": {
        "table_id": "trn_date_mst",
        "full_table_name": "dbo.Trn_Date_Mst",
        "is_sql_table": True,
        "short_purpose": "Authoritative calendar date master table mapping transaction calendar dates to operational crushing seasons, planting seasons, Indian financial years, and planting weeks.",
        "important_columns": [
            "Trn_Date", "CrushingSeason", "PlantingSeason", "FinancialYear", "PlantingWeek"
        ],
        "supported_business_topics": [
            "calendar_master", "financial_year_calendar", "crushing_season_calendar", "planting_week"
        ],
        "related_table_ids": ["mis_cms_weighment", "mis_cms_registration"],
        "module": trn_date_mst_kb,
        "keywords": [
            "crop calendar", "crushing season mapping", "planting season mapping", "financial year mapping", "trn_date"
        ],
    },
    "mis_cms_parameterm": {
        "table_id": "mis_cms_parameterm",
        "full_table_name": "dbo.MIS_CMS_ParameterM",
        "is_sql_table": True,
        "short_purpose": "Master parameter lookup table defining system parameter categories, parameter names, and active status IDs.",
        "important_columns": [
            "UID", "ParametertypeM_UID", "Parametername", "Statusid"
        ],
        "supported_business_topics": [
            "system_parameters", "parameter_lookup"
        ],
        "related_table_ids": [],
        "module": mis_cms_parameterm_kb,
        "keywords": [
            "parameter master", "system parameters", "parameter types"
        ],
    },
    "historical_sugar_recovery_rate": {
        "table_id": "historical_sugar_recovery_rate",
        "full_table_name": "Annual Report (Sugar_Data.xlsx)",
        "is_sql_table": False,
        "short_purpose": "Officially published annual sugar recovery rates (%) representing the percentage of sugar recovered from sugarcane processed at Sakthi Sugars mills (2021 to 2025/2026). Stored in KB, not SQL Server.",
        "important_columns": [
            "Year", "RecoveryRate"
        ],
        "supported_business_topics": [
            "sugar_recovery_rate", "recovery_percentage", "historical_recovery_trend"
        ],
        "related_table_ids": [],
        "module": historical_sugar_recovery_rate_kb,
        "keywords": [
            "sugar recovery rate", "recovery rate", "recovery %", "recovery percentage",
            "sugar recovery", "recovery trend", "highest recovery rate", "lowest recovery rate", "recovery"
        ],
    },
}


def get_table_metadata(table_id: str) -> dict[str, Any] | None:
    """Retrieve metadata for a table by table ID or full table name."""
    clean_id = table_id.replace("dbo.", "").strip().lower()
    for tid, meta in TABLE_REGISTRY.items():
        if tid == clean_id or meta["full_table_name"].lower() == table_id.lower():
            return meta
    return None


def list_all_tables() -> list[str]:
    """List all registered table IDs."""
    return list(TABLE_REGISTRY.keys())

