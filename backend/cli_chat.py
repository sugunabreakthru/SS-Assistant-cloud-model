"""
Interactive Terminal Interface for Sakthi Sugars AI Assistant.
Allows asking questions directly in the terminal with rich formatting,
displaying Intent, Context, Generated SQL, Row Count, and Grounded Answers.
"""

import argparse
import json
import sys
import time
import uuid

# Ensure UTF-8 output and real-time line buffering on Windows terminal
sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)

from business.knowledge import KNOWLEDGE_BASE_VERSION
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


def init_system():
    print("⏳ Initializing Sakthi Sugars AI Assistant pipeline...")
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

    orchestrator = AIOrchestrator(
        schema_service=schema_svc,
        qwen_service=qwen,
        sql_generator=sql_gen,
        sql_validator=sql_val,
        sql_executor=sql_exec,
        chat_history_service=history_svc,
        question_understanding_service=q_und,
        answer_generator=ans_gen,
    )
    print("✅ Pipeline ready! Connected to SQL Server (MIS_AI) & OpenRouter (Qwen3).")
    return orchestrator


def format_table_preview(rows: list, max_rows: int = 5):
    if not rows:
        return "  (No rows returned)"
    cols = list(rows[0].keys())
    header = " | ".join(cols)
    separator = "-+-".join("-" * len(c) for c in cols)
    lines = [f"  {header}", f"  {separator}"]
    for r in rows[:max_rows]:
        row_str = " | ".join(str(r.get(c, "")) for c in cols)
        lines.append(f"  {row_str}")
    if len(rows) > max_rows:
        lines.append(f"  ... ({len(rows) - max_rows} more rows)")
    return "\n".join(lines)


def process_and_display(orchestrator: AIOrchestrator, question: str, conversation_id: str):
    print("\n" + "=" * 70, flush=True)
    print(f"❓ QUESTION: {question}", flush=True)
    print("=" * 70, flush=True)

    t0 = time.time()
    result = orchestrator.process_question(
        question=question,
        conversation_id=conversation_id,
    )
    elapsed = time.time() - t0

    # 1. Intent & Context
    intent = result.get("intent", "N/A")
    context_q = result.get("contextualized_question", question)
    print(f"🎯 Intent             : {intent}", flush=True)
    if context_q != question:
        print(f"🔄 Contextualized Q   : {context_q}", flush=True)

    # 2. Generated SQL
    sql = result.get("sql")
    if sql:
        print("\n📝 GENERATED SQL:", flush=True)
        for line in sql.strip().split("\n"):
            print(f"   {line}", flush=True)
    else:
        print("\n📝 GENERATED SQL      : None (Direct / Conversational Answer)", flush=True)

    # 3. Data Preview / Row Count
    row_count = result.get("row_count", 0)
    if sql:
        print(f"\n📊 SQL RESULT COUNT   : {row_count} row(s)", flush=True)
        rows = result.get("data", [])
        if rows:
            print("\n📋 DATA PREVIEW:", flush=True)
            print(format_table_preview(rows), flush=True)

    # 4. Final Grounded Answer
    answer = result.get("answer", "No answer generated.")
    print("\n💬 FINAL ANSWER:", flush=True)
    print("-" * 70, flush=True)
    print(answer, flush=True)
    print("-" * 70, flush=True)

    # 5. Execution Summary
    status = "SUCCESS" if result.get("success") else f"FAILED ({result.get('status')})"
    print(f"⏱️  Latency: {elapsed:.2f}s | Status: {status} | Conv ID: {conversation_id[:8]}...", flush=True)
    print("=" * 70, flush=True)


def interactive_session(orchestrator: AIOrchestrator):
    conversation_id = f"term-{uuid.uuid4().hex[:8]}"
    print("\n" + "#" * 70)
    print(f"  SAKTHI SUGARS AI ASSISTANT — INTERACTIVE TERMINAL (KB {KNOWLEDGE_BASE_VERSION})")
    print("  Type your question below. Type 'exit' to quit, 'clear' for new session.")
    print("#" * 70 + "\n")

    while True:
        try:
            user_input = input("\nSugarBot ❯ ").strip()
            if not user_input:
                continue

            if user_input.lower() in ("exit", "quit", "q"):
                print("👋 Exiting terminal session. Goodbye!")
                break

            if user_input.lower() == "clear":
                conversation_id = f"term-{uuid.uuid4().hex[:8]}"
                print(f"🧹 Started fresh conversation session: {conversation_id}")
                continue

            process_and_display(orchestrator, user_input, conversation_id)

        except KeyboardInterrupt:
            print("\n👋 Session interrupted. Goodbye!")
            break
        except Exception as e:
            print(f"\n❌ Error: {e}")


def main():
    parser = argparse.ArgumentParser(description="Sakthi Sugars AI Assistant CLI")
    parser.add_argument("question", nargs="?", type=str, help="Single question to ask")
    args = parser.parse_args()

    orchestrator = init_system()

    if args.question:
        process_and_display(orchestrator, args.question, f"cli-{uuid.uuid4().hex[:8]}")
        return

    # Default: Start interactive session
    interactive_session(orchestrator)


if __name__ == "__main__":
    main()
