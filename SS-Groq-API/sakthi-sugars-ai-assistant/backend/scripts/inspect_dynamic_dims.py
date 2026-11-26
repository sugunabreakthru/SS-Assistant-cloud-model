import os
import sys

backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from database import create_db_engine
from sqlalchemy import text

engine = create_db_engine()

with engine.connect() as conn:
    print("--- UNITS IN REGISTRATION ---")
    r1 = conn.execute(text("SELECT DISTINCT Location_cd FROM dbo.MIS_CMS_Registration WHERE Location_cd IS NOT NULL")).fetchall()
    print([r[0] for r in r1])

    print("--- WEIGHMENT COLUMNS ---")
    w_cols = conn.execute(text("SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME = 'mis_cms_weighment'")).fetchall()
    print([c[0] for c in w_cols])

    print("--- CROP TYPES (PlantRatoon) ---")
    r2 = conn.execute(text("SELECT DISTINCT PlantRatoon FROM dbo.MIS_CMS_Registration WHERE PlantRatoon IS NOT NULL")).fetchall()
    print([r[0] for r in r2])

    print("--- REGISTRATION SEASONS ---")
    r3 = conn.execute(text("SELECT DISTINCT season FROM dbo.MIS_CMS_Registration ORDER BY season DESC")).fetchall()
    print([r[0] for r in r3])

    print("--- WEIGHMENT SEASONS ---")
    r4 = conn.execute(text("SELECT DISTINCT wgt_season FROM dbo.mis_cms_weighment ORDER BY wgt_season DESC")).fetchall()
    print([r[0] for r in r4])

    print("--- TOP 20 VARIETIES ---")
    r5 = conn.execute(text("SELECT TOP 20 VarietyName, COUNT(*) as c FROM dbo.MIS_CMS_Registration WHERE VarietyName IS NOT NULL GROUP BY VarietyName ORDER BY c DESC")).fetchall()
    print([r[0] for r in r5])

    print("--- HARVESTER FLAGS IN SUPPLY ---")
    r6 = conn.execute(text("SELECT DISTINCT Harvester_flag FROM dbo.MIS_CMS_Plotwise_Supply WHERE Harvester_flag IS NOT NULL")).fetchall()
    print([r[0] for r in r6])

    print("--- SPECIAL TYPES IN REGISTRATION ---")
    r7 = conn.execute(text("SELECT DISTINCT SpecialType FROM dbo.MIS_CMS_Registration WHERE SpecialType IS NOT NULL")).fetchall()
    print([r[0] for r in r7])

    print("--- MIN / MAX DATES IN WEIGHMENT ---")
    r8 = conn.execute(text("SELECT MIN(WeighmentDate), MAX(WeighmentDate) FROM dbo.mis_cms_weighment")).fetchall()
    print(r8)

    print("--- MIN / MAX DATES IN REGISTRATION ---")
    r9 = conn.execute(text("SELECT MIN(RegisteredDate), MAX(RegisteredDate) FROM dbo.MIS_CMS_Registration")).fetchall()
    print(r9)
