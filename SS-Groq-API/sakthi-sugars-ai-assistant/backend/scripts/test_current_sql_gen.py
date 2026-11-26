import os
import sys

backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from database import create_db_engine
from llm.qwen_service import QwenService
from schema.schema_service import SchemaService
from sql.generator import SQLGenerator
from knowledge_base.knowledge_retriever import knowledge_retriever

engine = create_db_engine()
qwen = QwenService()
schema_svc = SchemaService(engine=engine)
sql_gen = SQLGenerator(qwen_service=qwen)

q = "Get me the Large Ryots in Numbers , who have no Drip facility at their disposal"
schema_ctx = schema_svc.build_relevant_schema_context(q)
ret = knowledge_retriever.retrieve_for_question(q)
business_ctx = ret.get("prompt_context", "")

sql = sql_gen.generate_sql(question=q, schema_context=schema_ctx, business_context=business_ctx)
print("CURRENT GENERATED SQL:")
print(sql)

