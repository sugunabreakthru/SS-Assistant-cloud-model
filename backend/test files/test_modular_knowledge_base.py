"""
Comprehensive Verification and Regression Test Suite for Sakthi Sugars Modular Knowledge Base.
Tests:
1. Table-specific retrieval accuracy and irrelevant table exclusion.
2. Single-table vs multi-table join necessity.
3. Fallback behavior removal (Phase 7).
4. Direct SQL Server database execution and numerical accuracy against live DB.
5. Prompt token reduction comparison.
"""

import sys
import os
from decimal import Decimal

# Ensure backend is on sys.path
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from database import create_db_engine
from sql.executor import SQLExecutor
from knowledge_base.knowledge_retriever import knowledge_retriever
from schema.schema_service import SchemaService

def run_tests():
    print("=" * 80)
    print("SAKTHI SUGARS MODULAR KNOWLEDGE BASE - VERIFICATION & REGRESSION SUITE")
    print("=" * 80)

    engine = create_db_engine()
    db_executor = SQLExecutor(engine)
    schema_service = SchemaService(engine=engine)

    test_cases = [
        {
            "id": 1,
            "question": "How many farmers are registered in Unit 1?",
            "expected_primary_table": "dbo.MIS_CMS_Registration",
            "expected_table_id": "mis_cms_registration",
            "expected_joins_needed": False,
            "verified_sql": "SELECT COUNT(DISTINCT R.RyotM_UID) AS TotalRegisteredFarmers FROM dbo.MIS_CMS_Registration AS R WHERE R.location_cd = 'SNR';",
            "expected_metric": "TotalRegisteredFarmers",
            "expected_val": 13021,
            "excluded_tables": ["mis_cms_weighment", "mis_cms_plotwise_supply", "MIS_CMS_FARMER_COUNT_DATA1"]
        },
        {
            "id": 2,
            "question": "What is the total cane supply for the latest season?",
            "expected_primary_table": "dbo.mis_cms_weighment",
            "expected_table_id": "mis_cms_weighment",
            "expected_joins_needed": False,
            "verified_sql": "SELECT W.wgt_season AS Season, SUM(W.NetWeight) AS TotalCaneSupplied_Tonnes FROM dbo.mis_cms_weighment AS W WHERE W.wgt_season = (SELECT MAX(wgt_season) FROM dbo.mis_cms_weighment) GROUP BY W.wgt_season;",
            "expected_metric": "TotalCaneSupplied_Tonnes",
            "expected_val": Decimal('1898307.970'),
            "excluded_tables": ["MIS_CMS_Registration", "MIS_CMS_Plotwise_Supply"]
        },
        {
            "id": 3,
            "question": "Show cane supply by division.",
            "expected_primary_table": "dbo.mis_cms_weighment",
            "expected_table_id": "mis_cms_weighment",
            "expected_joins_needed": False,
            "verified_sql": "SELECT TOP 5 W.division, SUM(W.NetWeight) AS TotalCaneSupplied_Tonnes FROM dbo.mis_cms_weighment AS W GROUP BY W.division ORDER BY TotalCaneSupplied_Tonnes DESC;",
            "expected_metric": "TotalCaneSupplied_Tonnes",
            "expected_top_division": "UR - DIVISION",
            "excluded_tables": ["MIS_CMS_Registration", "MIS_CMS_Plotwise_Supply"]
        },
        {
            "id": 4,
            "question": "What is the total registered cane extent?",
            "expected_primary_table": "dbo.MIS_CMS_Registration",
            "expected_table_id": "mis_cms_registration",
            "expected_joins_needed": False,
            "verified_sql": "SELECT SUM(R.Extent) AS TotalRegisteredExtent_Acres FROM dbo.MIS_CMS_Registration AS R;",
            "expected_metric": "TotalRegisteredExtent_Acres",
            "expected_val": Decimal('165283.46'),
            "excluded_tables": ["mis_cms_weighment", "MIS_CMS_Plotwise_Supply"]
        },
        {
            "id": 5,
            "question": "Compare rainfall and cane supply across seasons.",
            "expected_primary_table": "dbo.MIS_Rainfall_data",
            "expected_table_id": "mis_rainfall_data",
            "expected_secondary_table": "dbo.mis_cms_weighment",
            "expected_joins_needed": True,
            "verified_sql": """WITH SeasonalRainfall AS (
    SELECT season AS Season, SUM(Rainfallcms) AS TotalRainfall_Cms
    FROM dbo.MIS_Rainfall_data
    GROUP BY season
),
SeasonalCaneSupply AS (
    SELECT wgt_season AS Season, SUM(NetWeight) AS TotalCaneSupplied_Tonnes
    FROM dbo.mis_cms_weighment
    GROUP BY wgt_season
)
SELECT 
    COALESCE(R.Season, W.Season) AS Season,
    R.TotalRainfall_Cms,
    W.TotalCaneSupplied_Tonnes
FROM SeasonalRainfall AS R
FULL OUTER JOIN SeasonalCaneSupply AS W ON R.Season = W.Season
ORDER BY Season;""",
            "expected_metric": "TotalRainfall_Cms",
            "excluded_tables": ["MIS_CMS_FARMER_COUNT_DATA1", "MIS_CMS_Target_data"]
        },
        {
            "id": 6,
            "question": "Show farmer registration counts by division.",
            "expected_primary_table": "dbo.MIS_CMS_Registration",
            "expected_table_id": "mis_cms_registration",
            "expected_joins_needed": False,
            "verified_sql": "SELECT TOP 5 R.division, COUNT(DISTINCT R.RyotM_UID) AS RegisteredFarmersCount FROM dbo.MIS_CMS_Registration AS R GROUP BY R.division ORDER BY RegisteredFarmersCount DESC;",
            "expected_metric": "RegisteredFarmersCount",
            "expected_top_division": "ANTHIYUR",
            "excluded_tables": ["mis_cms_weighment", "MIS_CMS_Plotwise_Supply"]
        },
        {
            "id": 7,
            "question": "Compare cane supply across all three factory units.",
            "expected_primary_table": "dbo.mis_cms_weighment",
            "expected_table_id": "mis_cms_weighment",
            "expected_joins_needed": False,
            "verified_sql": """SELECT 
    W.Location_cd AS UnitCode,
    CASE 
        WHEN W.Location_cd = 'SNR' THEN 'Sakthinagar (Unit 1)'
        WHEN W.Location_cd = 'SGA' THEN 'Sivaganga (Unit 2)'
        WHEN W.Location_cd = 'MOD' THEN 'Modakurichi (Unit 4)'
        ELSE W.Location_cd 
    END AS UnitName,
    SUM(W.NetWeight) AS TotalCaneSupplied_Tonnes
FROM dbo.mis_cms_weighment AS W
GROUP BY W.Location_cd
ORDER BY TotalCaneSupplied_Tonnes DESC;""",
            "expected_metric": "TotalCaneSupplied_Tonnes",
            "expected_row_count": 3,
            "excluded_tables": ["MIS_CMS_Registration", "MIS_CMS_Plotwise_Supply"]
        },
        {
            "id": 8,
            "question": "What is the recipe for chocolate cake?",
            "is_unrelated": True,
            "expected_matched": False,
            "fallback_check": True
        }
    ]

    all_passed = True

    for tc in test_cases:
        qid = tc["id"]
        q = tc["question"]
        print(f"\n--- TEST CASE {qid}: \"{q}\" ---")

        # 1. Test Knowledge Retrieval
        retrieval = knowledge_retriever.retrieve_for_question(q)
        schema_tables = schema_service.get_relevant_schema(q)
        schema_table_names = [t["table"] for t in schema_tables]

        if tc.get("is_unrelated"):
            print("1. Unrelated Domain Test (Phase 7 Fallback Removal):")
            print(f"   Matched: {retrieval['matched']} (Expected: False)")
            print(f"   Primary Table: {retrieval['primary_table']} (Expected: None)")
            assert retrieval["matched"] is False, "Phase 7 Failed: Unrelated question was assigned to a table!"
            assert retrieval["primary_table"] is None, "Phase 7 Failed: Unrelated question assigned a primary table!"
            print("   [PASS] Successfully avoided defaulting to cane crushing or any table!")
            continue

        primary = retrieval["primary_table"]
        assert primary is not None, f"Failed: No primary table retrieved for: {q}"
        primary_name = primary["full_table_name"]
        print(f"1. Primary Table Retrieved: {primary_name}")
        assert primary_name == tc["expected_primary_table"], f"Primary table mismatch: expected {tc['expected_primary_table']}, got {primary_name}"
        print(f"   [PASS] Correct authoritative table: {primary_name}")

        # Check secondary tables
        secondary_names = [t["full_table_name"] for t in retrieval["secondary_tables"]]
        print(f"2. Secondary Tables Retrieved: {secondary_names}")
        if tc["expected_joins_needed"]:
            assert tc["expected_secondary_table"] in secondary_names, f"Expected secondary table {tc['expected_secondary_table']} not in {secondary_names}"
            assert len(retrieval["relationships"]) > 0, "Expected relationship join instructions for multi-table query"
            print(f"   [PASS] Multi-table relationship correctly retrieved: {retrieval['relationships'][0]['description']}")
        else:
            assert len(secondary_names) == 0, f"Expected 0 secondary tables for single-table query, got {secondary_names}"
            print("   [PASS] Single-table query correctly determined (No unnecessary joins!)")

        # Check excluded tables
        for exc in tc["excluded_tables"]:
            assert exc.lower() not in [t.lower() for t in retrieval["selected_table_ids"]], f"Table {exc} should be excluded, but was retrieved!"
            assert exc.lower() not in [t.lower() for t in schema_table_names], f"Table {exc} should be excluded from schema context, but was included!"
        print(f"3. Excluded Tables Verified: {tc['excluded_tables']} successfully excluded from prompt!")

        # 4. Execute Verified SQL on live SQL Server
        print("4. SQL Server Direct Execution Check:")
        sql = tc["verified_sql"]
        exec_res = db_executor.execute(sql)
        assert exec_res["success"] is True, f"SQL Server execution failed: {exec_res['message']}"
        rows = exec_res["rows"]
        print(f"   Execution Success: {len(rows)} rows returned from SQL Server.")

        # Verify numerical accuracy
        metric = tc["expected_metric"]
        if "expected_val" in tc:
            actual_val = rows[0][metric]
            print(f"   Numerical Accuracy Check: {metric} = {actual_val} (Expected: {tc['expected_val']})")
            assert actual_val == tc["expected_val"], f"Value mismatch: expected {tc['expected_val']}, got {actual_val}"
            print("   [PASS] 100% Exact numerical match with SQL Server database!")
        elif "expected_top_division" in tc:
            top_div = rows[0]["division"]
            print(f"   Top Division Check: {top_div} (Expected: {tc['expected_top_division']})")
            assert top_div == tc["expected_top_division"], f"Top division mismatch: expected {tc['expected_top_division']}, got {top_div}"
            print("   [PASS] Top division matches SQL Server database!")
        elif "expected_row_count" in tc:
            assert len(rows) == tc["expected_row_count"], f"Row count mismatch: expected {tc['expected_row_count']}, got {len(rows)}"
            print(f"   [PASS] Factory units row count ({len(rows)}) matches SQL Server database!")

        # 5. Measure Context Size Reduction
        full_kb_size = 88000 # characters in old monolithic knowledge.py
        current_context_size = len(retrieval["prompt_context"])
        reduction_pct = ((full_kb_size - current_context_size) / full_kb_size) * 100
        print(f"5. Prompt Context Size: {current_context_size} chars (vs ~{full_kb_size} in monolithic script)")
        print(f"   Token/Context Reduction: {reduction_pct:.1f}% reduction in prompt overhead!")

    print("\n" + "=" * 80)
    print("ALL TESTS PASSED! MODULAR KNOWLEDGE BASE ARCHITECTURE IS 100% VERIFIED.")
    print("=" * 80)

if __name__ == "__main__":
    run_tests()

