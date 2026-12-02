import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from database import create_db_engine
from sqlalchemy import text

def inspect_all_dimensions():
    engine = create_db_engine()
    with engine.connect() as conn:
        print("=== 1. DIVISIONS ===")
        # Get active divisions with divcd and division name from Registration and Weighment
        divs = conn.execute(text("""
            SELECT DISTINCT LTRIM(RTRIM(division)) AS div_name, LTRIM(RTRIM(CAST(divcd AS VARCHAR))) AS div_code
            FROM MIS_CMS_Registration
            WHERE division IS NOT NULL AND division != ''
            ORDER BY div_name
        """)).fetchall()
        print(f"Total Registration Divisions: {len(divs)}")
        for d in divs[:15]:
            print(f"  {d.div_name} (code: {d.div_code})")

        print("\n=== 2. SEASONS ===")
        seasons_wgt = conn.execute(text("""
            SELECT DISTINCT CAST(wgt_season AS INT) AS season
            FROM mis_cms_weighment
            WHERE wgt_season IS NOT NULL
            ORDER BY season DESC
        """)).fetchall()
        print("Weighment seasons:", [s.season for s in seasons_wgt])

        seasons_reg = conn.execute(text("""
            SELECT DISTINCT CAST(season AS INT) AS season
            FROM MIS_CMS_Registration
            WHERE season IS NOT NULL
            ORDER BY season DESC
        """)).fetchall()
        print("Registration seasons:", [s.season for s in seasons_reg])

        print("\n=== 3. FINANCIAL YEARS ===")
        # Get financial years that match our actual data period (from 2022 to 2026)
        fys = conn.execute(text("""
            SELECT DISTINCT FinancialYear
            FROM Trn_Date_Mst
            WHERE Trn_Date BETWEEN '2022-04-01' AND '2026-03-31'
            ORDER BY FinancialYear DESC
        """)).fetchall()
        print("Active Financial Years:", [f.FinancialYear for f in fys])

        print("\n=== 4. MONTHS WITH WEIGHMENT DATA ===")
        months = conn.execute(text("""
            SELECT DISTINCT 
                YEAR(WeighmentDate) as yr, 
                MONTH(WeighmentDate) as mo,
                DATENAME(MONTH, WeighmentDate) as month_name,
                COUNT(*) as cnt
            FROM mis_cms_weighment
            GROUP BY YEAR(WeighmentDate), MONTH(WeighmentDate), DATENAME(MONTH, WeighmentDate)
            ORDER BY yr, mo
        """)).fetchall()
        for m in months:
            print(f"  {m.month_name} {m.yr} ({m.cnt} records)")

        print("\n=== 5. PLANT / RATOON CROP TYPES ===")
        pr = conn.execute(text("""
            SELECT DISTINCT PlantRatoon, COUNT(*) as cnt
            FROM mis_cms_weighment
            WHERE PlantRatoon IS NOT NULL
            GROUP BY PlantRatoon
        """)).fetchall()
        for p in pr:
            print(dict(p._mapping))

        print("\n=== 6. VARIETIES ===")
        vars = conn.execute(text("""
            SELECT TOP 15 variety, COUNT(*) as cnt
            FROM mis_cms_weighment
            WHERE variety IS NOT NULL AND variety != ''
            GROUP BY variety
            ORDER BY cnt DESC
        """)).fetchall()
        for v in vars:
            print(dict(v._mapping))

        print("\n=== 7. HARVESTING METHODS ===")
        harv = conn.execute(text("""
            SELECT Harvester_flag, COUNT(*) as cnt
            FROM dbo.MIS_CMS_Plotwise_Supply
            GROUP BY Harvester_flag
        """)).fetchall()
        for h in harv:
            print(dict(h._mapping))

        print("\n=== 8. UNITS ===")
        # Look for unit mapping in ParameterM or Registration
        units = conn.execute(text("""
            SELECT DISTINCT Registered_UnitM_UID
            FROM MIS_CMS_Registration
        """)).fetchall()
        print("UnitM_UIDs:", [u[0] for u in units])

if __name__ == "__main__":
    inspect_all_dimensions()
