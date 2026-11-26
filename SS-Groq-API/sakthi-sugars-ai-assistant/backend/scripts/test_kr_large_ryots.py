import os
import sys

backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from knowledge_base.knowledge_retriever import knowledge_retriever

q = "Get me the Large Ryots in Numbers , who have no Drip facility at their disposal"
ret = knowledge_retriever.retrieve_for_question(q)

print("KNOWLEDGE RETRIEVER RESULT:")
print("Primary table:", ret.get("primary_table", {}).get("full_table_name"))
print("Selected table IDs:", ret.get("selected_table_ids"))
print("\nPROMPT CONTEXT PREVIEW:")
print(ret.get("prompt_context", "")[:800])

