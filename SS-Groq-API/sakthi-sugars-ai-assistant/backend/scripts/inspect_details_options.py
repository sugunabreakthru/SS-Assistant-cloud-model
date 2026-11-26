import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from database import create_db_engine
from sqlalchemy import text

def inspect_details():
    engine = create_db_engine()
    with engine.connect() as conn:
        print("=== 1. Trn_Date_Mst COLUMNS & SAMPLES ===")
        cols = conn.execute(text("SELECT COLUMN_NAME, DATA_TYPE FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME='Trn_Date_Mst'")).fetchall()
        for c in cols:
            print(f"  {c[0]} ({c[1]})")
        
        sample = conn.execute(text("SELECT TOP 5 * FROM Trn_Date_Mst")).fetchall()
        for s in sample:
            print(dict(s._mapping))

        print("\n=== 2. FINANCIAL YEARS IN Trn_Date_Mst ===")
        fys = conn.execute(text("SELECT DISTINCT FinancialYear FROM Trn_Date_Mst ORDER BY FinancialYear")).fetchall()
        print([f[0] for f in fys])

        print("\n=== 3. CRUSHING SEASONS & PLANTING SEASONS IN Trn_Date_Mst ===")
        cs = conn.execute(text("SELECT DISTINCT CrushingSeason FROM Trn_Date_Mst ORDER BY CrushingSeason")).fetchall()
        print("CrushingSeason:", [c[0] for c in cs])
        ps = conn.execute(text("SELECT DISTINCT PlantingSeason FROM Trn_Date_Mst ORDER BY PlantingSeason")).fetchall()
        print("PlantingSeason:", [p[0] for p in ps])

        print("\n=== 4. DISTINCT DIVISIONS IN mis_cms_weighment ===")
        divs_wgt = conn.execute(text("SELECT DISTINCT divcd, division FROM mis_cms_weighment WHERE division IS NOT NULL ORDER BY division")).fetchall()
        for d in divs_wgt:
            print(f"  divcd={d[0]} | division='{d[1]}'")

        print("\n=== 5. DISTINCT DIVISIONS IN MIS_CMS_Registration ===")
        divs_reg = conn.execute(text("SELECT DISTINCT divcd, division FROM MIS_CMS_Registration WHERE division IS NOT NULL ORDER BY division")).fetchall()
        for d in divs_reg:
            print(f"  divcd={d[0]} | division='{d[1]}'")

        print("\n=== 6. DISTINCT SEASONS ACROSS KEY TABLES ===")
        wgt_seasons = conn.execute(text("SELECT DISTINCT wgt_season FROM mis_cms_weighment ORDER BY wgt_season")).fetchall()
        print("mis_cms_weighment.wgt_season:", [s[0] for s in wgt_seasons])
        reg_seasons = conn.execute(text("SELECT DISTINCT season FROM MIS_CMS_Registration ORDER BY season")).fetchall()
        print("MIS_CMS_Registration.season:", [s[0] for s in reg_seasons])
        plot_seasons = conn.execute(text("SELECT DISTINCT season FROM MIS_CMS_Plotwise_Supply ORDER BY season")).fetchall()
        print("MIS_CMS_Plotwise_Supply.season:", [s[0] for s in plot_seasons])
        rain_seasons = conn.execute(text("SELECT DISTINCT season FROM MIS_Rainfall_data ORDER BY season")).fetchall()
        print("MIS_Rainfall_data.season:", [s[0] for s in rain_seasons])

        print("\n=== 7. DISTINCT UNITS ===")
        if 'unit' in [c[0].lower() for c in cols]:
            pass
        # Check units in mis_cms_weighment, MIS_CMS_Registration, etc.
        try:
            wgt_units = conn.execute(text("SELECT DISTINCT Factory, Unit FROM mis_cms_weighment")).fetchall()
            print("mis_cms_weighment Factory/Unit:", [dict(u._mapping) for u in wgt_units])
        except Exception as e:
            print("wgt unit error:", e)

        try:
            reg_units = conn.execute(text("SELECT DISTINCT Registered_UnitM_UID FROM MIS_CMS_Registration")).fetchall()
            print("reg units:", [u[0] for u in reg_units])
        except Exception as e:
            print("reg unit error:", e)

if __name__ == "__main__":
    inspect_details()
