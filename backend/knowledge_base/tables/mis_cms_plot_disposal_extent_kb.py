"""
Table Knowledge Base: dbo.MIS_CMS_Plot_DisposalExtent
Authoritative field disposal types, perished crops, local crushing, and crop loss analytics.
"""

from typing import Any

TABLE_METADATA: dict[str, Any] = {
    "database": "MIS_AI",
    "schema": "dbo",
    "table_name": "MIS_CMS_Plot_DisposalExtent",
    "table_identifier": "mis_cms_plot_disposal_extent",
    "purpose": "Authoritative plot disposal extent tracking for off-mill disposals and field crop losses: perished/died crops, cane cut for seed setts, local crushing/jaggery manufacturing, otherwise disposal (O.D), and field transfers.",
    "primary_key": [],
    "foreign_keys": [],
    "row_granularity": "One row per plot disposal event.",

    # Verified columns matching live SQL Server schema
    "columns": {
        "Company_cd": {"type": "VARCHAR(10)", "nullable": True, "description": "Company code ('SSL')."},
        "Location_cd": {"type": "VARCHAR(10)", "nullable": True, "description": "Factory unit code ('SNR', 'SGA', 'MOD')."},
        "Season": {"type": "DECIMAL(38,0)", "nullable": True, "description": "Crop season year (values: 2017, 2022 to 2026)."},
        "DocumentDate": {"type": "DATETIME", "nullable": True, "description": "Disposal inspection/recording date."},
        "DisposalType": {"type": "VARCHAR(100)", "nullable": True, "description": "Disposal classification: 'PERISHED', 'CUT FOR SETTS', 'LOCAL CRUSHING', 'O.D', 'DIVERT TO OTHER FACTORY', 'CROP TRANSFER', 'SUPPLY TO CRUSHING'."},
        "odextent": {"type": "DECIMAL(38,2)", "nullable": True, "description": "Disposed or lost cane area in ACRES."},
        "PlotM_UID": {"type": "INT", "nullable": True, "description": "Surrogate master plot ID."},
        "RyotM_UID": {"type": "INT", "nullable": True, "description": "Surrogate master farmer ID."},
        "division": {"type": "VARCHAR(100)", "nullable": True, "description": "Command division name."},
        "section": {"type": "VARCHAR(100)", "nullable": True, "description": "Section name."},
        "varietyname": {"type": "VARCHAR(100)", "nullable": True, "description": "Cane variety name."},
        "plantratoon": {"type": "VARCHAR(20)", "nullable": True, "description": "Crop cycle ('P' for Plant, 'R-1', etc.)."},
    },

    "business_terms": [
        "perished cane", "perished crop", "crop loss", "died crop", "drought loss", "flood loss",
        "local crushing", "jaggery", "country sugar", "cut for setts", "otherwise disposal", "odextent", "plot disposal extent"
    ],

    "verified_metrics": {
        "total_disposal_extent": "SUM(D.odextent) in Acres",
        "perished_extent": "SUM(CASE WHEN D.DisposalType = 'PERISHED' THEN D.odextent ELSE 0 END) in Acres",
        "local_crushing_extent": "SUM(CASE WHEN D.DisposalType = 'LOCAL CRUSHING' THEN D.odextent ELSE 0 END) in Acres",
        "affected_plots_count": "COUNT(DISTINCT D.PlotM_UID)",
    },

    "valid_filters": [
        "Location_cd ('SNR', 'SGA', 'MOD')",
        "Season (2017, 2022 to 2026)",
        "DisposalType ('PERISHED', 'LOCAL CRUSHING', 'CUT FOR SETTS', etc.)",
        "division", "section", "DocumentDate"
    ],

    "aggregation_rules": [
        "DISPOSAL EXTENT: SUM(D.odextent) in Acres.",
        "PERISHED CROPS: Filter WHERE D.DisposalType = 'PERISHED'.",
        "LOCAL CRUSHING: Filter WHERE D.DisposalType = 'LOCAL CRUSHING'.",
        "GROUP BY DIVISION: GROUP BY D.division.",
        "GROUP BY DISPOSAL TYPE: GROUP BY D.DisposalType.",
    ],

    "common_mistakes": [
        "CONFUSING DISPOSAL EXTENT WITH REGISTRATION: This table tracks off-mill crop disposal and loss acreage, NOT total registered cane area.",
    ],

    "sql_examples": [
        {
            "description": "Perished crop extent by division for 2025 season",
            "sql": "SELECT D.division, SUM(D.odextent) AS PerishedExtentAcres, COUNT(DISTINCT D.PlotM_UID) AS PlotsCount FROM dbo.MIS_CMS_Plot_DisposalExtent AS D WHERE D.DisposalType = 'PERISHED' AND D.Season = 2025 GROUP BY D.division ORDER BY PerishedExtentAcres DESC;"
        },
        {
            "description": "Disposal breakdown across all disposal types for 2025 season",
            "sql": "SELECT D.DisposalType, SUM(D.odextent) AS TotalExtentAcres, COUNT(DISTINCT D.PlotM_UID) AS PlotsCount FROM dbo.MIS_CMS_Plot_DisposalExtent AS D WHERE D.Season = 2025 GROUP BY D.DisposalType ORDER BY TotalExtentAcres DESC;"
        }
    ],

    "duplicate_warnings": "Contains individual field plot disposal assessment records. Group by season, division, or disposal type."
}

