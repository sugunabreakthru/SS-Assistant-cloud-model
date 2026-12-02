import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from database import create_db_engine
from sqlalchemy import text

def deep_inspect():
    engine = create_db_engine()
    with engine.connect() as conn:
        print("=== 1. COLUMNS OF MIS_CMS_Plotwise_Supply ===")
        res = conn.execute(text("""
            SELECT COLUMN_NAME, DATA_TYPE, CHARACTER_MAXIMUM_LENGTH
            FROM INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_NAME = 'MIS_CMS_Plotwise_Supply'
        """)).fetchall()
        for r in res:
            print(f"  {r[0]} ({r[1]} {r[2]})")

        print("\n=== 2. COLUMNS OF MIS_CMS_Registration ===")
        res = conn.execute(text("""
            SELECT COLUMN_NAME, DATA_TYPE, CHARACTER_MAXIMUM_LENGTH
            FROM INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_NAME = 'MIS_CMS_Registration'
        """)).fetchall()
        for r in res:
            print(f"  {r[0]} ({r[1]} {r[2]})")

        print("\n=== 3. COLUMNS OF mis_cms_weighment ===")
        res = conn.execute(text("""
            SELECT COLUMN_NAME, DATA_TYPE, CHARACTER_MAXIMUM_LENGTH
            FROM INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_NAME = 'mis_cms_weighment'
        """)).fetchall()
        for r in res:
            print(f"  {r[0]} ({r[1]} {r[2]})")

        print("\n=== 4. CHECK Harvester_flag IN MIS_CMS_Plotwise_Supply ===")
        # What does Harvester_flag mean?
        # Check against SpecialType
        res = conn.execute(text("""
            SELECT Harvester_flag, SpecialType, COUNT(*) as cnt
            FROM dbo.MIS_CMS_Plotwise_Supply
            GROUP BY Harvester_flag, SpecialType
            ORDER BY Harvester_flag, cnt DESC
        """)).fetchall()
        for r in res:
            print(dict(r._mapping))

        print("\n=== 5. CHECK Harvester_flag and PlantSpacing in MIS_CMS_Plotwise_Supply ===")
        res = conn.execute(text("""
            SELECT Harvester_flag, PlantSpacing, COUNT(*) as cnt
            FROM dbo.MIS_CMS_Plotwise_Supply
            GROUP BY Harvester_flag, PlantSpacing
            ORDER BY Harvester_flag, cnt DESC
        """)).fetchall()
        for r in res:
            print(dict(r._mapping))

        print("\n=== 6. CHECK SpecialType and PlantSpacing in MIS_CMS_Registration ===")
        res = conn.execute(text("""
            SELECT SpecialType, PlantSpacing, COUNT(*) as cnt
            FROM dbo.MIS_CMS_Registration
            GROUP BY SpecialType, PlantSpacing
            ORDER BY SpecialType, cnt DESC
        """)).fetchall()
        for r in res:
            print(dict(r._mapping))

        print("\n=== 7. CHECK UNIQUE FIELD/PLOT IDENTIFIERS ===")
        # Check PlotNo vs PlotM_UID in MIS_CMS_Plotwise_Supply
        res = conn.execute(text("""
            SELECT 
                COUNT(*) as total_rows,
                COUNT(DISTINCT PlotNo) as distinct_PlotNo,
                COUNT(DISTINCT FarmerNo) as distinct_FarmerNo
            FROM dbo.MIS_CMS_Plotwise_Supply
        """)).fetchall()
        print("Plotwise_Supply:", [dict(r._mapping) for r in res])

        # Check in MIS_CMS_Registration
        res = conn.execute(text("""
            SELECT 
                COUNT(*) as total_rows,
                COUNT(DISTINCT PlotM_UID) as distinct_PlotM_UID,
                COUNT(DISTINCT PlotNo) as distinct_PlotNo
            FROM dbo.MIS_CMS_Registration
        """)).fetchall()
        print("Registration:", [dict(r._mapping) for r in res])

        print("\n=== 8. CHECK IF ANY OTHER TABLE HAS Harvester or harvest_flags ===")
        res = conn.execute(text("""
            SELECT TABLE_NAME, COLUMN_NAME
            FROM INFORMATION_SCHEMA.COLUMNS
            WHERE COLUMN_NAME LIKE '%harv%'
        """)).fetchall()
        for r in res:
            print(dict(r._mapping))

if __name__ == "__main__":
    deep_inspect()
