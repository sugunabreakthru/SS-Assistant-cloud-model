"""
Table Knowledge Base: dbo.MIS_CMS_Target_data
Authoritative planting and cane registration targets by division, section, and week.
"""

from typing import Any

TABLE_METADATA: dict[str, Any] = {
    "database": "MIS_AI",
    "schema": "dbo",
    "table_name": "MIS_CMS_Target_data",
    "table_identifier": "mis_cms_target_data",
    "purpose": "Authoritative planting and registration targets set for each division and section across operating seasons, broken down by plant extent and ratoon extent.",
    "primary_key": ["uid", "Target_Date"],
    "foreign_keys": [],
    "row_granularity": "One row per target allocation date per section/division.",

    # Verified columns matching live SQL Server schema
    "columns": {
        "uid": {"type": "INT", "nullable": False, "description": "Target record primary key component."},
        "Target_Date": {"type": "DATETIME", "nullable": False, "description": "Target allocation date."},
        "Company_cd": {"type": "VARCHAR(10)", "nullable": True, "description": "Company code ('SSL')."},
        "Location_CD": {"type": "VARCHAR(10)", "nullable": True, "description": "Factory unit code ('SNR', 'SGA', 'MOD')."},
        "season": {"type": "INT", "nullable": True, "description": "Planting target season year (e.g. 2024, 2025)."},
        "division_name": {"type": "VARCHAR(100)", "nullable": True, "description": "Farming division name."},
        "divcd": {"type": "VARCHAR(20)", "nullable": True, "description": "Division code."},
        "section_name": {"type": "VARCHAR(100)", "nullable": True, "description": "Section name."},
        "sectcd": {"type": "VARCHAR(20)", "nullable": True, "description": "Section code."},
        "Plant_extent": {"type": "FLOAT", "nullable": True, "description": "Target plant cane extent in ACRES."},
        "Ratoon_extent": {"type": "FLOAT", "nullable": True, "description": "Target ratoon cane extent in ACRES."},
        "Target_To_date": {"type": "DATETIME", "nullable": True, "description": "Cumulative target end date."},
        "Weekno": {"type": "INT", "nullable": True, "description": "Planting calendar week number."},
    },

    "business_terms": [
        "planting target", "target vs achievement", "registration target",
        "plant extent target", "ratoon extent target", "divisionwise target"
    ],

    "verified_metrics": {
        "target_plant_extent": "SUM(T.Plant_extent) in Acres",
        "target_ratoon_extent": "SUM(T.Ratoon_extent) in Acres",
        "total_target_extent": "SUM(T.Plant_extent + T.Ratoon_extent) in Acres",
    },

    "valid_filters": [
        "Location_CD ('SNR', 'SGA', 'MOD')",
        "season (INT)",
        "division_name / divcd",
        "section_name / sectcd",
        "Target_Date (DATETIME date range)"
    ],

    "aggregation_rules": [
        "TOTAL TARGET AREA: SUM(T.Plant_extent + T.Ratoon_extent) in Acres.",
        "GROUP BY DIVISION: GROUP BY T.division_name.",
        "GROUP BY SEASON: GROUP BY T.season.",
    ],

    "common_mistakes": [
        "DO NOT CONFUSE WITH ACTUAL REGISTRATION: This table contains targets only. Actual registered extent achieved is in dbo.MIS_CMS_Registration.",
    ],

    "sql_examples": [
        {
            "description": "Division-wise total target extent for 2025 season",
            "sql": "SELECT T.division_name, SUM(T.Plant_extent + T.Ratoon_extent) AS TotalTargetExtentAcres FROM dbo.MIS_CMS_Target_data AS T WHERE T.season = 2025 GROUP BY T.division_name ORDER BY TotalTargetExtentAcres DESC;"
        }
    ],

    "duplicate_warnings": "Targets are recorded on periodic dates. Filter by season and aggregate by division or section."
}

