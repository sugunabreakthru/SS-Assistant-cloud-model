"""
Table Knowledge Base: dbo.MIS_CMS_Setts_Supply_Receipt
Authoritative seed cane (setts) distribution, receipt, and seed transport subsidies.
"""

from typing import Any

TABLE_METADATA: dict[str, Any] = {
    "database": "MIS_AI",
    "schema": "dbo",
    "table_name": "MIS_CMS_Setts_Supply_Receipt",
    "table_identifier": "mis_cms_setts_supply_receipt",
    "purpose": "Authoritative registry for sugarcane setts (seed cane) distribution: supplier ryot records, receiver ryot records, delivered setts quantities (tonnes/numbers), rates, and transport subsidies.",
    "primary_key": ["sup_uid", "Rec_uid"],
    "foreign_keys": [],
    "row_granularity": "One row per setts supply and receipt transaction pair.",

    # Verified columns matching live SQL Server schema
    "columns": {
        "sup_uid": {"type": "INT", "nullable": False, "description": "Setts supply transaction primary key."},
        "Rec_uid": {"type": "INT", "nullable": False, "description": "Setts receipt transaction primary key."},
        "company_cd": {"type": "VARCHAR(10)", "nullable": True, "description": "Company code ('SSL')."},
        "Location_cd": {"type": "VARCHAR(10)", "nullable": True, "description": "Factory unit code ('SNR', 'SGA', 'MOD')."},
        "Sup_season": {"type": "DECIMAL(38,0)", "nullable": True, "description": "Setts supply season year."},
        "Rec_Season": {"type": "DECIMAL(38,0)", "nullable": True, "description": "Setts receipt season year."},
        "sup_docdate": {"type": "DATETIME", "nullable": True, "description": "Date setts were dispatched/supplied."},
        "Rec_Docdate": {"type": "DATETIME", "nullable": True, "description": "Date setts were received by farmer."},
        "sup_Qtyintonnes": {"type": "FLOAT", "nullable": True, "description": "Quantity of seed cane supplied in Tonnes."},
        "sup_Qtyinnumbers": {"type": "FLOAT", "nullable": True, "description": "Quantity of setts supplied in numbers (stalks/buds)."},
        "Rec_Qtyintonnes": {"type": "FLOAT", "nullable": True, "description": "Quantity of seed cane received in Tonnes."},
        "sup_division": {"type": "VARCHAR(100)", "nullable": True, "description": "Supply origin division name."},
        "Rec_division": {"type": "VARCHAR(100)", "nullable": True, "description": "Receiving destination division name."},
        "sup_varietname": {"type": "VARCHAR(100)", "nullable": True, "description": "Setts cane variety name."},
        "Rec_tr_subs_amount": {"type": "FLOAT", "nullable": True, "description": "Transport subsidy amount credited to receiver ryot in INR."},
        "SettsSupplier_RyotM_UID": {"type": "INT", "nullable": True, "description": "Supplier ryot master UID."},
        "SettsReceiver_RyotM_UID": {"type": "INT", "nullable": True, "description": "Receiver ryot master UID."},
    },

    "business_terms": [
        "setts", "setts supply", "setts receipt", "seed cane", "seed distribution",
        "setts transport subsidy", "setts tonnes", "seed ryots"
    ],

    "verified_metrics": {
        "total_setts_supplied_tonnes": "SUM(S.sup_Qtyintonnes) in Tonnes",
        "total_setts_received_tonnes": "SUM(S.Rec_Qtyintonnes) in Tonnes",
        "total_transport_subsidy_amount": "SUM(S.Rec_tr_subs_amount) in INR",
        "beneficiary_ryots_count": "COUNT(DISTINCT S.SettsReceiver_RyotM_UID) WHERE S.Rec_tr_subs_amount > 0",
    },

    "valid_filters": [
        "Location_cd ('SNR', 'SGA', 'MOD')",
        "Sup_season / Rec_Season",
        "sup_division / Rec_division",
        "sup_docdate / Rec_Docdate",
        "SettsReceiver_RyotM_UID"
    ],

    "aggregation_rules": [
        "TOTAL SETTS SUPPLIED: SUM(S.sup_Qtyintonnes) in Tonnes.",
        "TOTAL TRANSPORT SUBSIDY: SUM(S.Rec_tr_subs_amount) in INR.",
        "GROUP BY DIVISION: GROUP BY S.sup_division or S.Rec_division.",
    ],

    "common_mistakes": [
        "CONFUSING SUPPLY AND CRUSHING: Setts represents seed distribution, NOT sugarcane crushed for sugar production at the mill.",
    ],

    "sql_examples": [
        {
            "description": "Total seed setts supplied by division for 2025 season",
            "sql": "SELECT S.sup_division, SUM(S.sup_Qtyintonnes) AS TotalSettsTonnes FROM dbo.MIS_CMS_Setts_Supply_Receipt AS S WHERE S.Sup_season = 2025 GROUP BY S.sup_division ORDER BY TotalSettsTonnes DESC;"
        },
        {
            "description": "Ryots receiving setts transport subsidy by division",
            "sql": "SELECT S.Rec_division, COUNT(DISTINCT S.SettsReceiver_RyotM_UID) AS BeneficiaryRyots, SUM(S.Rec_tr_subs_amount) AS TotalTransportSubsidyAmt FROM dbo.MIS_CMS_Setts_Supply_Receipt AS S WHERE S.Rec_tr_subs_amount > 0 GROUP BY S.Rec_division;"
        }
    ],

    "duplicate_warnings": "Contains individual seed dispatch trip tickets. Group by season, division, or receiving farmer."
}

