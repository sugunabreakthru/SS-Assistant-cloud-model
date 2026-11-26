import os
import sys

backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from database import create_db_engine
from schema.schema_service import SchemaService

engine = create_db_engine()
ss = SchemaService(engine=engine)

res = ss.build_relevant_schema_context("Show cane crushing by division for 2024")
print("Context preview:")
print(res[:600])

