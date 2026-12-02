import os
import sys

backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from database import create_db_engine
from sqlalchemy import text

engine = create_db_engine()

with engine.connect() as conn:
    query = text("""
        SELECT DISTINCT FinancialYear 
        FROM dbo.Trn_Date_Mst 
        WHERE Trn_Date >= (SELECT MIN(RegisteredDate) FROM dbo.MIS_CMS_Registration)
          AND Trn_Date <= (SELECT MAX(RegisteredDate) FROM dbo.MIS_CMS_Registration)
        ORDER BY FinancialYear DESC
    """)
    active_fys = [r[0] for r in conn.execute(query).fetchall()]
    print("Active Financial Years based on data bounds:", active_fys)
