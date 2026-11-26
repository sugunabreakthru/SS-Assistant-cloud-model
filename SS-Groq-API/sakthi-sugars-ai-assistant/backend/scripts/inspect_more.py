import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from database import create_db_engine
from sqlalchemy import text

def inspect_more():
    engine = create_db_engine()
    with engine.connect() as conn:
        print("=== mis_cms_weighment COLUMNS ===")
        cols = conn.execute(text("SELECT COLUMN_NAME, DATA_TYPE FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME='mis_cms_weighment'")).fetchall()
        for c in cols:
            print(f"  {c[0]} ({c[1]})")

        print("\n=== FINANCIAL YEAR DEFINITION IN Trn_Date_Mst ===")
        # Look at how Trn_Date relates to FinancialYear and CrushingSeason
        res = conn.execute(text("""
            SELECT TOP 20 Trn_Date, FinancialYear, CrushingSeason, PlantingSeason 
            FROM Trn_Date_Mst 
            WHERE Trn_Date BETWEEN '2023-01-01' AND '2025-05-01' 
              AND (DAY(Trn_Date) = 1 OR DAY(Trn_Date) = 31)
            ORDER BY Trn_Date
        """)).fetchall()
        for r in res:
            print(dict(r._mapping))

        print("\n=== DATE RANGES IN mis_cms_weighment ===")
        d_range = conn.execute(text("""
            SELECT MIN(WeighmentDate) as min_date, MAX(WeighmentDate) as max_date, COUNT(*) as cnt
            FROM mis_cms_weighment
        """)).fetchall()
        print(dict(d_range[0]._mapping))

        print("\n=== CHECK SECTIONS IN MIS_CMS_Registration ===")
        secs = conn.execute(text("""
            SELECT DISTINCT divcd, division, sectcd, section 
            FROM MIS_CMS_Registration 
            WHERE division IS NOT NULL 
            ORDER BY division, section
        """)).fetchall()
        print(f"Total section combos: {len(secs)}")
        for s in secs[:10]:
            print(dict(s._mapping))

if __name__ == "__main__":
    inspect_more()
