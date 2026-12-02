"""
Table Knowledge Base: dbo.MIS_CMS_FARMER_COUNT_DATA1
Authoritative daily farmer master statistics, active farmer counts, discontinued/exit farmers, and net closing extent.
"""

from typing import Any

TABLE_METADATA: dict[str, Any] = {
    "database": "MIS_AI",
    "schema": "dbo",
    "table_name": "MIS_CMS_FARMER_COUNT_DATA1",
    "table_identifier": "mis_cms_farmer_count",
    "purpose": "Daily and periodic reporting table tracking the net active farmer base: opening numbers/extents, additions from new farmers and renewals, plot-overs, discontinued/exit farmers, and net closing farmer counts (closing_nos) and extents (closing_extent).",
    "primary_key": [],
    "foreign_keys": [],
    "row_granularity": "One row per section/division per reporting date (rep_date).",

    # Verified columns matching live SQL Server schema
    "columns": {
        "company_cd": {"type": "VARCHAR(10)", "nullable": True, "description": "Company code ('SSL')."},
        "location_cd": {"type": "VARCHAR(10)", "nullable": True, "description": "Factory unit code ('SNR', 'SGA', 'MOD')."},
        "rep_date": {"type": "DATETIME", "nullable": True, "description": "Reporting date snapshot. For current active numbers, filter on MAX(rep_date)."},
        "Group_cd": {"type": "VARCHAR(10)", "nullable": True, "description": "Group code ('A', 'B', 'C')."},
        "Opening_extent": {"type": "DECIMAL(38,2)", "nullable": True, "description": "Active farmer acreage at beginning of reporting period."},
        "Opening_nos": {"type": "DECIMAL(38,2)", "nullable": True, "description": "Active farmer count at beginning of reporting period."},
        "new_farmer_extent": {"type": "DECIMAL(38,2)", "nullable": True, "description": "Newly registered farmer acreage added during period."},
        "new_farmer_nos": {"type": "DECIMAL(38,2)", "nullable": True, "description": "Newly registered farmer count added during period."},
        "renewal_plant_extent": {"type": "DECIMAL(38,2)", "nullable": True, "description": "Renewed plant crop acreage during period."},
        "renewal_ratoon_extent": {"type": "DECIMAL(38,2)", "nullable": True, "description": "Renewed ratoon crop acreage during period."},
        "plotover_extent": {"type": "DECIMAL(38,2)", "nullable": True, "description": "Harvest completed plot-over acreage deducted during period."},
        "plotover_nos": {"type": "DECIMAL(38,2)", "nullable": True, "description": "Plot-over farmer count deducted during period."},
        "discontined_extent": {"type": "DECIMAL(38,2)", "nullable": True, "description": "Discontinued / exit farmer acreage removed during period."},
        "discontined_nos": {"type": "DECIMAL(38,2)", "nullable": True, "description": "Discontinued / exit farmer count removed during period."},
        "closing_extent": {"type": "DECIMAL(38,2)", "nullable": True, "description": "Net active farmer acreage at close of reporting date. Formula: Opening + New + Renewals - PlotOver - Discontinued."},
        "closing_nos": {"type": "DECIMAL(38,2)", "nullable": True, "description": "Net active farmer count at close of reporting date. Note: This represents active farmers!"},
        "divcode": {"type": "VARCHAR(20)", "nullable": True, "description": "Division code."},
        "divname": {"type": "VARCHAR(100)", "nullable": True, "description": "Division name (e.g. 'ERODE - U1', 'THIRUPPACHETHI')."},
        "seccode": {"type": "VARCHAR(20)", "nullable": True, "description": "Section code."},
        "secname": {"type": "VARCHAR(100)", "nullable": True, "description": "Section name."},
        "empname": {"type": "VARCHAR(150)", "nullable": True, "description": "Field officer employee name."},
    },

    "business_terms": [
        "closing area", "closing extent", "active farmers", "net farmer count",
        "new farmers", "discontinued farmers", "exit farmers", "opening extent",
        "opening nos", "closing nos", "farmer extent report"
    ],

    "verified_metrics": {
        "active_farmers_count": "SUM(F.closing_nos) on latest rep_date",
        "closing_area_acres": "SUM(F.closing_extent) on latest rep_date",
        "new_farmers_count": "SUM(F.new_farmer_nos)",
        "discontinued_farmers_count": "SUM(F.discontined_nos)",
        "discontinued_extent_acres": "SUM(F.discontined_extent)",
    },

    "valid_filters": [
        "location_cd ('SNR', 'SGA', 'MOD')",
        "rep_date (DATETIME snapshot)",
        "divname / divcode",
        "secname / seccode"
    ],

    "aggregation_rules": [
        "CURRENT ACTIVE STATS: Must filter by latest reporting date: WHERE F.rep_date = (SELECT MAX(rep_date) FROM dbo.MIS_CMS_FARMER_COUNT_DATA1).",
        "ACTIVE FARMERS: SUM(F.closing_nos). Columns Active_Farmers or Total_Farmers DO NOT EXIST!",
        "CLOSING EXTENT: SUM(F.closing_extent) in Acres.",
        "GROUP BY DIVISION: GROUP BY F.divname on latest rep_date.",
    ],

    "common_mistakes": [
        "NON-EXISTENT COLUMNS: Columns Active_Farmers, Total_Farmers, and Registered_Farmers DO NOT exist in SQL Server! Use closing_nos!",
        "DO NOT CONFUSE WITH STANDING CROP BALANCE AREA: closing_extent is the active farmer base extent. Standing crop balance area in the field is from dbo.MIS_CMS_Registration.",
        "MISSING rep_date FILTER: Omitting rep_date filter will sum across all historical daily snapshots, inflating numbers by hundreds of times! Always filter rep_date = (SELECT MAX(rep_date)...).",
    ],

    "sql_examples": [
        {
            "description": "Current active farmers and closing area by division",
            "sql": "SELECT F.divname AS Division, SUM(F.closing_nos) AS ActiveFarmers, SUM(F.closing_extent) AS ClosingAreaAcres FROM dbo.MIS_CMS_FARMER_COUNT_DATA1 AS F WHERE F.rep_date = (SELECT MAX(rep_date) FROM dbo.MIS_CMS_FARMER_COUNT_DATA1) GROUP BY F.divname ORDER BY ClosingAreaAcres DESC;"
        },
        {
            "description": "Total discontinued / exit farmers and extent",
            "sql": "SELECT F.divname, SUM(F.discontined_nos) AS DiscontinuedFarmers, SUM(F.discontined_extent) AS DiscontinuedExtentAcres FROM dbo.MIS_CMS_FARMER_COUNT_DATA1 AS F WHERE F.rep_date = (SELECT MAX(rep_date) FROM dbo.MIS_CMS_FARMER_COUNT_DATA1) GROUP BY F.divname;"
        }
    ],

    "duplicate_warnings": "Contains daily reporting snapshots for each section. Failing to filter by rep_date causes severe duplicate accumulation."
}

