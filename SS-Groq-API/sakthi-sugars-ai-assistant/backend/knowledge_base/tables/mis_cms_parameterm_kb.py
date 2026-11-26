"""
Table Knowledge Base: dbo.MIS_CMS_ParameterM
System parameter master tracking parameter types, names, and configuration values.
"""

from typing import Any

TABLE_METADATA: dict[str, Any] = {
    "database": "MIS_AI",
    "schema": "dbo",
    "table_name": "MIS_CMS_ParameterM",
    "table_identifier": "mis_cms_parameterm",
    "purpose": "Master parameter lookup table defining system parameter categories, parameter names, and active status IDs.",
    "primary_key": ["UID"],
    "foreign_keys": [],
    "row_granularity": "One row per system parameter value.",

    # Verified columns matching live SQL Server schema
    "columns": {
        "UID": {"type": "INT", "nullable": False, "description": "Primary key parameter ID."},
        "ParametertypeM_UID": {"type": "INT", "nullable": True, "description": "Foreign key to parameter type category master."},
        "Parametername": {"type": "VARCHAR(150)", "nullable": True, "description": "Name or textual description of the parameter."},
        "Statusid": {"type": "INT", "nullable": True, "description": "Active/inactive status identifier (1 = Active)."},
    },

    "business_terms": [
        "parameter master", "system parameters", "parameter types", "configuration values"
    ],

    "verified_metrics": {
        "parameter_count": "COUNT(*)",
    },

    "valid_filters": [
        "ParametertypeM_UID", "Parametername", "Statusid"
    ],

    "aggregation_rules": [
        "FILTER ACTIVE PARAMETERS: Statusid = 1.",
    ],

    "common_mistakes": [
        "This is an internal metadata lookup table. Do not use for operational business metrics like cane crushing or registration.",
    ],

    "sql_examples": [
        {
            "description": "Lookup active parameters",
            "sql": "SELECT P.UID, P.Parametername, P.ParametertypeM_UID FROM dbo.MIS_CMS_ParameterM AS P WHERE P.Statusid = 1;"
        }
    ],

    "duplicate_warnings": "Contains one entry per parameter."
}

