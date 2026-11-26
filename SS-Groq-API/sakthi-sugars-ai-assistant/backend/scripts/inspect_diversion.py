import os
import sys

backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from database import create_db_engine
from sqlalchemy import text

engine = create_db_engine()

with engine.connect() as conn:
    print("--- UNITS IN CANE DIVERSION ---")
    reg_u = conn.execute(text("SELECT DISTINCT Registered_unit_name FROM dbo.MIS_CMS_Cane_Divertion")).fetchall()
    print("Registered_unit_name:", [r[0] for r in reg_u])
    div_u = conn.execute(text("SELECT DISTINCT Diverted_unit_name FROM dbo.MIS_CMS_Cane_Divertion")).fetchall()
    print("Diverted_unit_name:", [r[0] for r in div_u])

