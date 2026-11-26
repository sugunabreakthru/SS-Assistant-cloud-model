import os
import sys

sys.stdout.reconfigure(encoding="utf-8")

backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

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

db_engine = create_db_engine()
pg_engine = create_postgres_engine()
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

q = "Give a Variety - Age- Yield Slab for the FY - 3 units separately."
print(f"Testing Question: '{q}'\n")

res = orch.process_question(q, conversation_id="test_variety_yield_slab_dynamic")

print("STATUS :", res.get("status"))
print("SUCCESS:", res.get("success"))
print("\nGENERATED SQL:")
print(res.get("sql"))
print("\nROW COUNT:", len(res.get("data", [])))
if res.get("data"):
    print("SAMPLE ROWS (first 3):")
    for r in res["data"][:3]:
        print(" ", r)
print("\nANSWER PREVIEW:")
print(res.get("answer", "")[:400])
