"""
Table Knowledge Base: dbo.Trn_Date_Mst
Authoritative date calendar, crushing season, planting season, and financial year master.
"""

from typing import Any

TABLE_METADATA: dict[str, Any] = {
    "database": "MIS_AI",
    "schema": "dbo",
    "table_name": "Trn_Date_Mst",
    "table_identifier": "trn_date_mst",
    "purpose": "Authoritative calendar date master table mapping transaction calendar dates to operational crushing seasons, planting seasons, Indian financial years, and planting weeks.",
    "primary_key": [],
    "foreign_keys": [],
    "row_granularity": "One row per calendar day.",

    # Verified columns matching live SQL Server schema
    "columns": {
        "Trn_Date": {"type": "DATETIME", "nullable": True, "description": "Calendar transaction date."},
        "CrushingSeason": {"type": "VARCHAR(50)", "nullable": True, "description": "Crushing season name/code."},
        "PlantingSeason": {"type": "VARCHAR(50)", "nullable": True, "description": "Planting season name/code."},
        "FinancialYear": {"type": "VARCHAR(50)", "nullable": True, "description": "Indian financial year (e.g. '2024', '2025')."},
        "PlantingWeek": {"type": "INT", "nullable": True, "description": "Planting calendar week number."},
        "Company_cd": {"type": "VARCHAR(10)", "nullable": True, "description": "Company code ('SSL')."},
    },

    "business_terms": [
        "crop calendar", "crushing season mapping", "planting season mapping",
        "financial year mapping", "planting week", "calendar master", "trn_date"
    ],

    "verified_metrics": {
        "crushing_season": "T.CrushingSeason",
        "planting_season": "T.PlantingSeason",
        "financial_year": "T.FinancialYear",
    },

    "valid_filters": [
        "Trn_Date (DATETIME date range)",
        "FinancialYear", "CrushingSeason", "PlantingSeason", "PlantingWeek"
    ],

    "aggregation_rules": [
        "JOINING WITH WEIGHMENT: JOIN dbo.Trn_Date_Mst AS T ON CAST(W.WeighmentDate AS DATE) = CAST(T.Trn_Date AS DATE).",
        "JOINING WITH REGISTRATION: JOIN dbo.Trn_Date_Mst AS T ON CAST(R.RegisteredDate AS DATE) = CAST(T.Trn_Date AS DATE).",
    ],

    "common_mistakes": [
        "UNNECESSARY JOINS: Both mis_cms_weighment and MIS_CMS_Registration already have season columns directly. Only join Trn_Date_Mst if specific planting weeks or custom financial year calendar mappings are requested.",
    ],

    "sql_examples": [
        {
            "description": "Calendar mapping for a date range",
            "sql": "SELECT TOP 10 T.Trn_Date, T.CrushingSeason, T.PlantingSeason, T.FinancialYear, T.PlantingWeek FROM dbo.Trn_Date_Mst AS T WHERE T.Trn_Date >= '2025-01-01' AND T.Trn_Date <= '2025-01-10' ORDER BY T.Trn_Date;"
        }
    ],

    "duplicate_warnings": "Contains one entry per calendar date."
}

