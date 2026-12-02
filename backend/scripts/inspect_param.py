import os
import sys

backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from database import create_db_engine
from sqlalchemy import text

engine = create_db_engine()

with engine.connect() as conn:
    print("--- PARAMETER M SAMPLE ---")
    rows = conn.execute(text("SELECT TOP 20 * FROM dbo.MIS_CMS_ParameterM")).fetchall()
    for r in rows:
        print(r)

