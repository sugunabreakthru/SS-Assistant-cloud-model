import os
import sys

backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from database import create_db_engine
from sqlalchemy import text

engine = create_db_engine()

with engine.connect() as conn:
    print("=== 1. DYNAMIC UNITS ===")
    units_q = text("""
        SELECT DISTINCT LTRIM(RTRIM(Location_cd)) AS unit_code
        FROM dbo.MIS_CMS_Registration
        WHERE Location_cd IS NOT NULL AND LTRIM(RTRIM(Location_cd)) != ''
        ORDER BY unit_code
    """)
    units = [r[0] for r in conn.execute(units_q).fetchall()]
    print("Units found:", units)

    print("\n=== 2. DYNAMIC CROP TYPES ===")
    crop_q = text("""
        SELECT DISTINCT LTRIM(RTRIM(PlantRatoon)) AS crop_code
        FROM dbo.MIS_CMS_Registration
        WHERE PlantRatoon IS NOT NULL AND LTRIM(RTRIM(PlantRatoon)) != ''
    """)
    raw_crops = [r[0] for r in conn.execute(crop_q).fetchall()]
    print("Raw crop types:", raw_crops)

    print("\n=== 3. DYNAMIC VARIETIES ===")
    var_q = text("""
        SELECT TOP 20 
            LTRIM(RTRIM(VarietyName)) AS variety_name,
            COUNT(*) AS plot_count
        FROM dbo.MIS_CMS_Registration
        WHERE VarietyName IS NOT NULL AND LTRIM(RTRIM(VarietyName)) != ''
        GROUP BY LTRIM(RTRIM(VarietyName))
        ORDER BY plot_count DESC
    """)
    varieties = [(r[0], r[1]) for r in conn.execute(var_q).fetchall()]
    print("Top varieties:", varieties)

    print("\n=== 4. DYNAMIC HARVESTING METHODS ===")
    harv_q = text("""
        SELECT DISTINCT LTRIM(RTRIM(Harvester_flag)) AS flag
        FROM dbo.MIS_CMS_Plotwise_Supply
        WHERE Harvester_flag IS NOT NULL AND LTRIM(RTRIM(Harvester_flag)) != ''
    """)
    harv_flags = [r[0] for r in conn.execute(harv_q).fetchall()]
    print("Harvester flags:", harv_flags)

    print("\n=== 5. DYNAMIC SEASONS ===")
    reg_seasons_q = text("""
        SELECT DISTINCT CAST(season AS INT) AS s_year
        FROM dbo.MIS_CMS_Registration
        WHERE season IS NOT NULL
        ORDER BY s_year DESC
    """)
    reg_seasons = [r[0] for r in conn.execute(reg_seasons_q).fetchall()]
    print("Registration seasons:", reg_seasons)

    wgt_seasons_q = text("""
        SELECT DISTINCT CAST(wgt_season AS INT) AS s_year
        FROM dbo.mis_cms_weighment
        WHERE wgt_season IS NOT NULL
        ORDER BY s_year DESC
    """)
    wgt_seasons = [r[0] for r in conn.execute(wgt_seasons_q).fetchall()]
    print("Weighment seasons:", wgt_seasons)

    print("\n=== 6. DYNAMIC FINANCIAL YEARS ===")
    fy_q = text("""
        SELECT DISTINCT CAST(FinancialYear AS INT) AS fy_year
        FROM dbo.Trn_Date_Mst
        WHERE Trn_Date >= (SELECT MIN(RegisteredDate) FROM dbo.MIS_CMS_Registration)
          AND Trn_Date <= (SELECT MAX(RegisteredDate) FROM dbo.MIS_CMS_Registration)
          AND FinancialYear IS NOT NULL
        ORDER BY fy_year DESC
    """)
    fys = [r[0] for r in conn.execute(fy_q).fetchall()]
    print("Financial years:", fys)

