"""
Table Knowledge Base: dbo.MIS_CMS_Cane_Divertion
Authoritative sugarcane diversion tracking between factory units and external mills.
"""

from typing import Any

TABLE_METADATA: dict[str, Any] = {
    "database": "MIS_AI",
    "schema": "dbo",
    "table_name": "MIS_CMS_Cane_Divertion",
    "table_identifier": "mis_cms_cane_diversion",
    "purpose": "Authoritative log of sugarcane diverted away from registered factory command units to other Sakthi Sugars units or outside sugar mills.",
    "primary_key": [],
    "foreign_keys": [],
    "row_granularity": "One row per diverted load delivery.",

    # Verified columns matching live SQL Server schema
    "columns": {
        "Company_cd": {"type": "VARCHAR(10)", "nullable": True, "description": "Company code ('SSL')."},
        "Location_cd": {"type": "VARCHAR(10)", "nullable": True, "description": "Operating unit code ('SNR', 'SGA', 'MOD')."},
        "Registered_unit_name": {"type": "VARCHAR(100)", "nullable": True, "description": "Origin factory unit where cane was originally registered."},
        "Diverted_unit_name": {"type": "VARCHAR(100)", "nullable": True, "description": "Destination factory unit or external mill receiving the diverted cane."},
        "season": {"type": "DECIMAL(38,0)", "nullable": True, "description": "Diversion season year (values: 2022 to 2025)."},
        "weighmentdate": {"type": "DATETIME", "nullable": True, "description": "Date of diverted cane weighment."},
        "netweight": {"type": "FLOAT", "nullable": True, "description": "Diverted sugarcane quantity in TONNES."},
        "ryotno": {"type": "VARCHAR(50)", "nullable": True, "description": "Farmer ryot number."},
        "plotno": {"type": "VARCHAR(50)", "nullable": True, "description": "Plot agreement number."},
        "division": {"type": "VARCHAR(100)", "nullable": True, "description": "Command division name."},
        "section": {"type": "VARCHAR(100)", "nullable": True, "description": "Section name."},
        "varietyname": {"type": "VARCHAR(100)", "nullable": True, "description": "Variety name."},
        "PlantRatoon": {"type": "VARCHAR(20)", "nullable": True, "description": "Plant/Ratoon type."},
    },

    "business_terms": [
        "cane diversion", "diverted cane", "diverted quantity", "diverted unit",
        "registered unit", "inter-unit diversion", "cane transfer to mill"
    ],

    "verified_metrics": {
        "total_diverted_tonnes": "SUM(D.netweight) in Tonnes",
        "diverted_loads_count": "COUNT(*)",
    },

    "valid_filters": [
        "season (2022 to 2025)",
        "Registered_unit_name",
        "Diverted_unit_name",
        "weighmentdate (DATETIME range)",
        "division", "section"
    ],

    "aggregation_rules": [
        "TOTAL DIVERTED CANE: SUM(D.netweight) in Tonnes.",
        "GROUP BY ORIGIN & DESTINATION: GROUP BY D.Registered_unit_name, D.Diverted_unit_name.",
    ],

    "common_mistakes": [
        "UNNECESSARY USE FOR GENERAL SUPPLY: Only use this table when the user specifically mentions 'diverted', 'diversion', or inter-factory transfers. Normal factory receipts are in mis_cms_weighment.",
    ],

    "sql_examples": [
        {
            "description": "Total diverted cane by origin and destination unit for 2025 season",
            "sql": "SELECT D.Registered_unit_name, D.Diverted_unit_name, SUM(D.netweight) AS DivertedTonnes FROM dbo.MIS_CMS_Cane_Divertion AS D WHERE D.season = 2025 GROUP BY D.Registered_unit_name, D.Diverted_unit_name ORDER BY DivertedTonnes DESC;"
        }
    ],

    "duplicate_warnings": "Contains individual diverted delivery weighments. Aggregate by registered unit, diverted unit, or season."
}

