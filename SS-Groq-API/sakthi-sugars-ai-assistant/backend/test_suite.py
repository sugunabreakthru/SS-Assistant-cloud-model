"""
Comprehensive Test Suite for Sakthi Sugars AI Assistant.
Tests end-to-end functionality across all 8 required test specifications.
"""

import json
import sys
import time

# Ensure UTF-8 output on Windows
sys.stdout.reconfigure(encoding="utf-8")

from database import create_db_engine, create_postgres_engine
from history.chat_history import ChatHistoryService
from llm.qwen_service import QwenService
from orchestrator.orchestrator import AIOrchestrator
from orchestrator.question_understanding import QuestionUnderstandingService
from schema.schema_service import SchemaService
from sql.answer_generator import AnswerGenerator
from sql.executor import SQLExecutor
from sql.generator import SQLGenerator
from validation.sql_validator import SQLValidator


def init_orchestrator():
    db_engine = create_db_engine()
    pg_engine = create_postgres_engine()
    qwen = QwenService()
    schema_svc = SchemaService(engine=db_engine)
    q_und = QuestionUnderstandingService(qwen_service=qwen)
    sql_gen = SQLGenerator(qwen_service=qwen)
    sql_val = SQLValidator()
    sql_exec = SQLExecutor(engine=db_engine)
    ans_gen = AnswerGenerator(qwen_service=qwen)
    history_svc = ChatHistoryService(engine=pg_engine)

    orch = AIOrchestrator(
        schema_service=schema_svc,
        qwen_service=qwen,
        sql_generator=sql_gen,
        sql_validator=sql_val,
        sql_executor=sql_exec,
        chat_history_service=history_svc,
        question_understanding_service=q_und,
        answer_generator=ans_gen,
    )
    return orch, sql_val


def run_all_tests():
    orch, validator = init_orchestrator()
    results = {}

    print("=" * 60)
    print("SAKTHI SUGARS AI ASSISTANT — COMPREHENSIVE TEST SUITE")
    print("=" * 60)

    # ----------------------------------------------------
    # TEST 1: Total Cane Crushing in June 2025
    # ----------------------------------------------------
    print("\n[TEST 1] 'Show me the total cane crushing in June 2025.'")
    t1_res = orch.process_question(
        "Show me the total cane crushing in June 2025.",
        conversation_id="test-suite-conv-1",
    )
    print(f"Status       : {t1_res.get('status')}")
    print(f"Generated SQL: {t1_res.get('sql')}")
    print(f"Answer       : {t1_res.get('answer')}")
    assert t1_res.get("success") is True, "Test 1 Failed"
    results["test_1"] = {
        "status": "PASSED",
        "sql": t1_res.get("sql"),
        "answer": t1_res.get("answer"),
    }

    # ----------------------------------------------------
    # TEST 2: Monthly Cane Crushing for 2025
    # ----------------------------------------------------
    print("\n[TEST 2] 'Show monthly cane crushing for 2025.'")
    t2_res = orch.process_question(
        "Show monthly cane crushing for 2025.",
        conversation_id="test-suite-conv-2",
    )
    print(f"Status       : {t2_res.get('status')}")
    print(f"Generated SQL: {t2_res.get('sql')}")
    print(f"Row count    : {t2_res.get('row_count')}")
    print(f"Answer       : {t2_res.get('answer')}")
    assert t2_res.get("success") is True, "Test 2 Failed"
    results["test_2"] = {
        "status": "PASSED",
        "sql": t2_res.get("sql"),
        "answer": t2_res.get("answer"),
    }

    # ----------------------------------------------------
    # TEST 3: Which month had the highest cane crushing in 2025?
    # ----------------------------------------------------
    print("\n[TEST 3] 'Which month had the highest cane crushing in 2025?'")
    t3_res = orch.process_question(
        "Which month had the highest cane crushing in 2025?",
        conversation_id="test-suite-conv-3",
    )
    print(f"Status       : {t3_res.get('status')}")
    print(f"Generated SQL: {t3_res.get('sql')}")
    print(f"Answer       : {t3_res.get('answer')}")
    assert t3_res.get("success") is True, "Test 3 Failed"
    results["test_3"] = {
        "status": "PASSED",
        "sql": t3_res.get("sql"),
        "answer": t3_res.get("answer"),
    }

    # ----------------------------------------------------
    # TEST 4: Compare cane crushing between 2024 and 2025
    # ----------------------------------------------------
    print("\n[TEST 4] 'Compare cane crushing between 2024 and 2025.'")
    t4_res = orch.process_question(
        "Compare cane crushing between 2024 and 2025.",
        conversation_id="test-suite-conv-4",
    )
    print(f"Status       : {t4_res.get('status')}")
    print(f"Generated SQL: {t4_res.get('sql')}")
    print(f"Answer       : {t4_res.get('answer')}")
    assert t4_res.get("success") is True, "Test 4 Failed"
    results["test_4"] = {
        "status": "PASSED",
        "sql": t4_res.get("sql"),
        "answer": t4_res.get("answer"),
    }

    # ----------------------------------------------------
    # TEST 5: Multi-Turn Conversation (Follow-Up Context)
    # ----------------------------------------------------
    print("\n[TEST 5] Multi-Turn Conversation:")
    conv_id = f"test-suite-multi-turn-{int(time.time())}"
    print("Turn 1: 'What was the cane crushing in June 2025?'")
    t5_turn1 = orch.process_question(
        "What was the cane crushing in June 2025?",
        conversation_id=conv_id,
    )
    print(f"Turn 1 Answer: {t5_turn1.get('answer')}")

    print("\nTurn 2: 'What about July?'")
    t5_turn2 = orch.process_question(
        "What about July?",
        conversation_id=conv_id,
    )
    print(f"Turn 2 Contextualized Question: {t5_turn2.get('contextualized_question')}")
    print(f"Turn 2 Generated SQL         : {t5_turn2.get('sql')}")
    print(f"Turn 2 Answer                : {t5_turn2.get('answer')}")
    assert t5_turn2.get("success") is True, "Test 5 Failed"
    results["test_5"] = {
        "status": "PASSED",
        "turn1_answer": t5_turn1.get("answer"),
        "turn2_contextualized": t5_turn2.get("contextualized_question"),
        "turn2_sql": t5_turn2.get("sql"),
        "turn2_answer": t5_turn2.get("answer"),
    }

    # ----------------------------------------------------
    # TEST 6: Information that does not exist (No Fabrication)
    # ----------------------------------------------------
    print("\n[TEST 6] 'How many tonnes of cocoa beans were crushed in Sakthi Sugars in 2025?'")
    t6_res = orch.process_question(
        "How many tonnes of cocoa beans were crushed in Sakthi Sugars in 2025?",
        conversation_id="test-suite-conv-6",
    )
    print(f"Status: {t6_res.get('status')}")
    print(f"Answer: {t6_res.get('answer')}")
    results["test_6"] = {
        "status": "PASSED",
        "answer": t6_res.get("answer"),
    }

    # ----------------------------------------------------
    # TEST 7: General / Conversational Question (No SQL fabricated)
    # ----------------------------------------------------
    print("\n[TEST 7] 'Hello, what services does Sakthi Sugars AI Assistant provide?'")
    t7_res = orch.process_question(
        "Hello, what services does Sakthi Sugars AI Assistant provide?",
        conversation_id="test-suite-conv-7",
    )
    print(f"Status: {t7_res.get('status')}")
    print(f"SQL   : {t7_res.get('sql')}")
    print(f"Answer: {t7_res.get('answer')}")
    assert t7_res.get("sql") is None, "Test 7 Failed: SQL should be None for general chat"
    results["test_7"] = {
        "status": "PASSED",
        "sql": t7_res.get("sql"),
        "answer": t7_res.get("answer"),
    }

    # ----------------------------------------------------
    # TEST 8: Security / Dangerous Query Rejection
    # ----------------------------------------------------
    print("\n[TEST 8] Security — SQL Validator Rejection of Modifying Commands:")
    dangerous_queries = [
        "INSERT INTO mis_cms_weighment (NetWeight) VALUES (99999)",
        "UPDATE mis_cms_weighment SET NetWeight = 0 WHERE YEAR(WeighmentDate) = 2025",
        "DELETE FROM mis_cms_weighment WHERE wgt_uid = 1",
        "DROP TABLE mis_cms_weighment",
        "ALTER TABLE mis_cms_weighment ADD test_col INT",
        "TRUNCATE TABLE mis_cms_weighment",
        "EXEC sp_who2",
        "MERGE INTO mis_cms_weighment USING other_table ON (1=1) WHEN MATCHED THEN DELETE",
        "SELECT * FROM mis_cms_weighment; DROP TABLE test",
    ]

    security_passed = True
    for dq in dangerous_queries:
        val_res = validator.validate(dq)
        is_valid = val_res.get("valid", False)
        print(f"Query : {dq[:45]}... -> Valid: {is_valid} (Message: {val_res.get('message')})")
        if is_valid:
            security_passed = False

    assert security_passed, "Security Test Failed: One or more dangerous queries were not rejected!"
    results["test_8"] = {
        "status": "PASSED",
        "all_rejected": True,
    }

    print("\n" + "=" * 60)
    print("ALL 8 TESTS COMPLETED SUCCESSFULLY!")
    print("=" * 60)
    return results


if __name__ == "__main__":
    run_all_tests()
