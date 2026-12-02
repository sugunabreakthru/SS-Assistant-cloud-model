"""
Table Knowledge Base: dbo.MIS_CMS_MD_Registration_Review
Authoritative executive management review of standing crop balance area and monthly registration status.
"""

from typing import Any

TABLE_METADATA: dict[str, Any] = {
    "database": "MIS_AI",
    "schema": "dbo",
    "table_name": "MIS_CMS_MD_Registration_Review",
    "table_identifier": "mis_cms_md_registration_review",
    "purpose": "Company-level monthly executive review tracking reported standing crop balance area (Bal_extent) by factory branch unit, report date (Rep_date), month name (Monname), and financial year (FY_Code).",
    "primary_key": [],
    "foreign_keys": [],
    "row_granularity": "One row per reporting month per factory unit.",

    # Verified columns matching live SQL Server schema
    "columns": {
        "Company_cd": {"type": "VARCHAR(10)", "nullable": True, "description": "Company code ('SSL')."},
        "Location_cd": {"type": "VARCHAR(10)", "nullable": True, "description": "Factory unit code ('SNR', 'SGA', 'MOD')."},
        "Rep_date": {"type": "DATETIME", "nullable": True, "description": "Review snapshot date."},
        "FY_Code": {"type": "INT", "nullable": True, "description": "Financial year code."},
        "Monname": {"type": "VARCHAR(50)", "nullable": True, "description": "Review month name (e.g. 'Jan', 'Feb', 'Sep')."},
        "Bal_extent": {"type": "DECIMAL(38,2)", "nullable": True, "description": "Reported standing crop balance area in ACRES."},
        "Reg_Month": {"type": "DATE", "nullable": True, "description": "Registration month date."},
    },

    "business_terms": [
        "md registration review", "monthly balance area", "reported balance extent",
        "balance area for the day", "executive balance report"
    ],

    "verified_metrics": {
        "review_balance_extent": "SUM(M.Bal_extent) in Acres",
    },

    "valid_filters": [
        "Location_cd ('SNR', 'SGA', 'MOD')",
        "Rep_date (DATETIME snapshot)",
        "FY_Code", "Monname"
    ],

    "aggregation_rules": [
        "LATEST REPORTED BALANCE EXTENT: SELECT TOP 1 M.Rep_date, SUM(M.Bal_extent) AS TotalBalanceAreaAcres FROM dbo.MIS_CMS_MD_Registration_Review AS M WHERE M.Rep_date = (SELECT MAX(Rep_date) FROM dbo.MIS_CMS_MD_Registration_Review) GROUP BY M.Rep_date.",
    ],

    "common_mistakes": [
        "OMITTING Rep_date: Omitting Rep_date filter will accumulate balance area across all historical monthly review snapshots.",
    ],

    "sql_examples": [
        {
            "description": "Current balance area from executive review table",
            "sql": "SELECT M.Location_cd AS UnitCode, SUM(M.Bal_extent) AS BalanceAreaAcres FROM dbo.MIS_CMS_MD_Registration_Review AS M WHERE M.Rep_date = (SELECT MAX(Rep_date) FROM dbo.MIS_CMS_MD_Registration_Review) GROUP BY M.Location_cd;"
        }
    ],

    "duplicate_warnings": "Contains monthly snapshots. Filter by latest Rep_date."
}

