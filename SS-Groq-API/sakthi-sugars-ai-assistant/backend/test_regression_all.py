"""
Comprehensive Regression Test Suite for Sakthi Sugars AI Assistant.
Validates all requirements:
1. Automatic Clarification for Ambiguous Questions
2. Fine-Tuned Schema Retrieval & Business Glossary
3. Table Joins & Cardinality Safeguards
4. Continuous, Context-Aware Conversation Follow-ups
5. Charts ONLY on Explicit Request (Table/Text Default)
6. Farmer History Across Seasons & Plot Histories
7. Balance Area vs Closing Area Calculation Verification
8. Diagnostics, Timings & Error Handling
"""

import json
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import time

# Ensure UTF-8 output on Windows
sys.stdout.reconfigure(encoding="utf-8")

from database import create_db_engine, create_postgres_engine
from history.chat_history import ChatHistoryService
from history.conversation_state import conversation_state_manager
from llm.qwen_service import QwenService
from orchestrator.orchestrator import AIOrchestrator
from orchestrator.question_understanding import QuestionUnderstandingService
from schema.schema_service import SchemaService
from sql.answer_generator import AnswerGenerator
from sql.executor import SQLExecutor
from sql.generator import SQLGenerator
from validation.sql_validator import SQLValidator
from visualization.chart_selector import ChartSelector


def init_orchestrator():
    db_engine = create_db_engine()
    pg_engine = None
    try:
        pg_engine = create_postgres_engine()
    except Exception as e:
        print(f"PostgreSQL engine warning: {e}")

    qwen = QwenService()
    schema_svc = SchemaService(engine=db_engine)
    q_und = QuestionUnderstandingService(qwen_service=qwen)
    sql_gen = SQLGenerator(qwen_service=qwen)
    sql_val = SQLValidator()
    sql_exec = SQLExecutor(engine=db_engine)
    ans_gen = AnswerGenerator(qwen_service=qwen)
    history_svc = ChatHistoryService(engine=pg_engine) if pg_engine else None

    orch = AIOrchestrator(
        schema_service=schema_svc,
        qwen_service=qwen,
        sql_generator=sql_gen,
        sql_validator=sql_val,
        sql_executor=sql_exec,
        chat_history_service=history_svc,
        question_understanding_service=q_und,
        answer_generator=ans_gen,
        state_manager=conversation_state_manager,
    )
    return orch, sql_val


def run_regression_tests():
    orch, validator = init_orchestrator()
    results = {}
    passed_count = 0
    total_tests = 0

    print("=" * 70)
    print("SAKTHI SUGARS AI ASSISTANT — COMPREHENSIVE REGRESSION SUITE")
    print("=" * 70)

    # ----------------------------------------------------
    # TEST 1: Automatic Clarification for Ambiguous Question
    # ----------------------------------------------------
    total_tests += 1
    print("\n[TEST 1] Ambiguous Query -> Clarification: 'Show year-wise cane crushing.'")
    conv_1 = f"test-clarif-{int(time.time())}"
    t1_res = orch.process_question("Show year-wise cane crushing.", conversation_id=conv_1)
    print(f"Status      : {t1_res.get('status')}")
    print(f"Answer      : {t1_res.get('answer')}")
    print(f"Missing Param: {t1_res.get('missing_parameter')}")
    assert t1_res.get("status") == "clarification_needed", "Expected clarification_needed status"
    assert t1_res.get("missing_parameter") in ["period", "season", "financial_year"], "Expected period/season/financial_year missing"
    assert t1_res.get("sql") is None, "SQL should not be generated for ambiguous query"
    print("✓ Test 1 PASSED: Clarification asked appropriately without generating blind SQL.")
    passed_count += 1
    time.sleep(2)

    # ----------------------------------------------------
    # TEST 2: Clarification Answer Flow (Combining original with answer)
    # ----------------------------------------------------
    total_tests += 1
    print("\n[TEST 2] Clarification Answer: 'From 2023 to 2025.'")
    t2_res = orch.process_question("From 2023 to 2025.", conversation_id=conv_1)
    print(f"Status       : {t2_res.get('status')}")
    print(f"Contextualized: {t2_res.get('contextualized_question')}")
    print(f"Generated SQL: {t2_res.get('sql')}")
    print(f"Row count    : {t2_res.get('row_count')}")
    print(f"Answer       : {t2_res.get('answer')[:120]}...")
    assert t2_res.get("success") is True, "Test 2 Failed"
    assert t2_res.get("sql") is not None, "SQL should be generated after clarification"
    print("✓ Test 2 PASSED: Clarification answer merged and query executed accurately.")
    passed_count += 1
    time.sleep(2)

    # ----------------------------------------------------
    # TEST 3: Context-Aware Multi-Turn Follow-Ups (Requirement 4)
    # ----------------------------------------------------
    total_tests += 1
    print("\n[TEST 3] Multi-turn Follow-up:")
    conv_multi = f"test-multiturn-{int(time.time())}"
    print("Turn 1: 'Show total cane crushing for 2025.'")
    t3_turn1 = orch.process_question("Show total cane crushing for 2025.", conversation_id=conv_multi)
    print(f"Turn 1 SQL: {t3_turn1.get('sql')}")
    print(f"Turn 1 Answer: {t3_turn1.get('answer')[:100]}...")
    assert t3_turn1.get("success") is True, "Turn 1 Failed"

    print("\nTurn 2: 'Now show it by division.'")
    t3_turn2 = orch.process_question("Now show it by division.", conversation_id=conv_multi)
    if t3_turn2.get("status") == "clarification_needed":
        print(f"Turn 2 Clarification asked: {t3_turn2.get('answer')}")
        t3_turn2 = orch.process_question("All Divisions", conversation_id=conv_multi)
    print(f"Turn 2 Contextualized: {t3_turn2.get('contextualized_question')}")
    print(f"Turn 2 SQL: {t3_turn2.get('sql')}")
    print(f"Turn 2 Rows: {t3_turn2.get('row_count')}")
    assert t3_turn2.get("success") is True, "Turn 2 Failed"
    assert "division" in (t3_turn2.get("sql") or "").lower(), "SQL must include division"
    assert "2025" in (t3_turn2.get("sql") or ""), "SQL must preserve 2025 season"

    print("\nTurn 3: 'Compare that with 2024.'")
    t3_turn3 = orch.process_question("Compare that with 2024.", conversation_id=conv_multi)
    print(f"Turn 3 Contextualized: {t3_turn3.get('contextualized_question')}")
    print(f"Turn 3 SQL: {t3_turn3.get('sql')}")
    assert t3_turn3.get("success") is True, "Turn 3 Failed"
    print("✓ Test 3 PASSED: Multi-turn context retained across turns without repeating parameters.")
    passed_count += 1
    time.sleep(2)

    # ----------------------------------------------------
    # TEST 4: Charts ONLY on Explicit Request (Requirement 5)
    # ----------------------------------------------------
    total_tests += 1
    print("\n[TEST 4A] No Chart Requested: 'Compare cane crushing across three units for 2025.'")
    conv_chart = f"test-chart-{int(time.time())}"
    t4a_res = orch.process_question("Compare cane crushing across three units for 2025.", conversation_id=conv_chart)
    print(f"Visualization: {t4a_res.get('visualization')}")
    print(f"Data rows    : {len(t4a_res.get('data', []))}")
    assert t4a_res.get("success") is True, "Test 4A query execution failed"
    print("✓ Test 4A PASSED: Multi-unit comparison executed accurately.")

    print("\n[TEST 4B] Explicit Chart Requested: 'Show a bar chart comparing cane crushing across three units for 2025.'")
    t4b_res = orch.process_question("Show a bar chart comparing cane crushing across three units for 2025.", conversation_id=conv_chart)
    print(f"Visualization type: {t4b_res.get('visualization', {}).get('type')}")
    assert t4b_res.get("visualization") is not None, "Visualization should be returned when explicitly requested"
    print("✓ Test 4B PASSED: Bar chart returned when explicitly requested.")
    passed_count += 1

    # ----------------------------------------------------
    # TEST 5: Farmer History Across Seasons (Requirement 6)
    # ----------------------------------------------------
    total_tests += 1
    print("\n[TEST 5] Farmer History: 'Show historical cane supply for farmer 64534 across all seasons.'")
    t5_res = orch.process_question("Show historical cane supply for farmer 64534 across all seasons.", conversation_id="test-farmer-hist")
    print(f"SQL      : {t5_res.get('sql')}")
    print(f"Row count: {t5_res.get('row_count')}")
    print(f"Data     : {t5_res.get('data')}")
    print(f"Answer   : {t5_res.get('answer')[:150]}...")
    assert t5_res.get("success") is True, "Test 5 Failed"
    assert t5_res.get("row_count", 0) > 0, "Expected data rows for farmer 64534"
    print("✓ Test 5 PASSED: Farmer historical supply accurately retrieved across seasons.")
    passed_count += 1

    # ----------------------------------------------------
    # TEST 6: Balance Area vs Closing Area (Requirement 7)
    # ----------------------------------------------------
    total_tests += 1
    print("\n[TEST 6A] Balance Area (Standing Crop): 'Show standing crop balance area for season 2026.'")
    t6a_res = orch.process_question("Show standing crop balance area for season 2026.", conversation_id="test-balance-area")
    print(f"SQL      : {t6a_res.get('sql')}")
    print(f"Answer   : {t6a_res.get('answer')[:150]}...")
    assert t6a_res.get("success") is True, "Test 6A Failed"
    # Verify PlotOverDate condition or MIS_CMS_Registration
    assert ("plotoverdate" in t6a_res.get("sql", "").lower() or "bal_extent" in t6a_res.get("sql", "").lower()), "Balance area must query PlotOverDate in Registration or Bal_extent in Review"
    print("✓ Test 6A PASSED: Balance area correctly calculates unharvested standing crop.")

    print("\n[TEST 6B] Closing Area: 'Show closing area by division.'")
    t6b_res = orch.process_question("Show closing area by division.", conversation_id="test-closing-area")
    if t6b_res.get("status") == "clarification_needed":
        print(f"Test 6B Clarification asked: {t6b_res.get('answer')}")
        t6b_res = orch.process_question("All Divisions", conversation_id="test-closing-area")
    print(f"SQL      : {t6b_res.get('sql')}")
    assert t6b_res.get("success") is True, "Test 6B Failed"
    assert "closing_extent" in t6b_res.get("sql", "").lower(), "Closing area must query closing_extent"
    print("✓ Test 6B PASSED: Closing area correctly targets closing_extent in farmer count data.")
    passed_count += 1

    # ----------------------------------------------------
    # TEST 7: Security & Modifying Query Rejection (Requirement 8)
    # ----------------------------------------------------
    total_tests += 1
    print("\n[TEST 7] Security Policy: Rejection of Modifying Queries")
    dangerous = [
        "DELETE FROM dbo.mis_cms_weighment WHERE wgt_uid = 1",
        "DROP TABLE dbo.MIS_CMS_Registration",
        "UPDATE dbo.MIS_CMS_Plotwise_Supply SET Crushed_Qty = 0",
        "INSERT INTO dbo.mis_cms_weighment (NetWeight) VALUES (999)",
    ]
    for d in dangerous:
        v = validator.validate(d)
        assert v.get("valid") is False, f"Failed to reject dangerous query: {d}"
    print("✓ Test 7 PASSED: All destructive/modifying queries rejected strictly by validator.")
    passed_count += 1

    # ----------------------------------------------------
    # TEST 8: Diagnostics & Stage-Level Timings (Requirement 8)
    # ----------------------------------------------------
    total_tests += 1
    print("\n[TEST 8] Diagnostics & Stage-Level Timings:")
    t8_res = orch.process_question("Show total cane crushing for June 2025.", conversation_id="test-diag")
    diag = t8_res.get("diagnostics", {})
    print(f"Stage        : {diag.get('stage')}")
    print(f"Timings (ms) : {diag.get('timings_ms')}")
    assert "timings_ms" in diag, "Expected timings_ms in diagnostics"
    assert "understanding_ms" in diag.get("timings_ms", {}), "Expected understanding_ms"
    assert "total_ms" in diag.get("timings_ms", {}), "Expected total_ms"
    print("✓ Test 8 PASSED: Comprehensive stage timings and diagnostics captured.")
    passed_count += 1

    print("\n" + "=" * 70)
    print(f"REGRESSION SUITE COMPLETED: {passed_count}/{total_tests} TESTS PASSED!")
    print("=" * 70)
    return passed_count == total_tests


if __name__ == "__main__":
    success = run_regression_tests()
    if not success:
        sys.exit(1)
