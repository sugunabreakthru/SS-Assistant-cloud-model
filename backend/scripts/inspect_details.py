import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from database import create_db_engine
from sqlalchemy import text

def check_details():
    engine = create_db_engine()
    with engine.connect() as conn:
        print("=== 1. SEARCH FOR ANY COLUMN LIKE '%HARV%' ACROSS ALL TABLES ===")
        res = conn.execute(text("""
            SELECT TABLE_SCHEMA, TABLE_NAME, COLUMN_NAME, DATA_TYPE, CHARACTER_MAXIMUM_LENGTH
            FROM INFORMATION_SCHEMA.COLUMNS
            WHERE COLUMN_NAME LIKE '%harv%' OR COLUMN_NAME LIKE '%har_%' OR COLUMN_NAME LIKE '%spac%'
            ORDER BY TABLE_NAME, COLUMN_NAME
        """)).fetchall()
        for r in res:
            print(f"{r[0]}.{r[1]} -> {r[2]} ({r[3]} {r[4]})")

        print("\n=== 2. CHECK PARAMETERM FOR HARVEST LOOKUPS ===")
        try:
            res = conn.execute(text("""
                SELECT TOP 50 *
                FROM dbo.MIS_CMS_ParameterM
                WHERE ParameterName LIKE '%harv%' 
                   OR ParameterName LIKE '%mech%' 
                   OR ParameterName LIKE '%manual%'
                   OR ParameterCode LIKE '%harv%'
                   OR ParameterCode LIKE '%mech%'
                   OR ParameterCode LIKE '%H%'
            """)).fetchall()
            for r in res:
                print(dict(r._mapping))
        except Exception as e:
            print(f"Error querying ParameterM: {e}")

        print("\n=== 3. CHECK Harvester_flag IN MIS_CMS_Plotwise_Supply ===")
        res = conn.execute(text("""
            SELECT Harvester_flag, COUNT(*) as cnt
            FROM dbo.MIS_CMS_Plotwise_Supply
            GROUP BY Harvester_flag
        """)).fetchall()
        for r in res:
            print(dict(r._mapping))

        print("\n=== 4. CHECK har_size IN mis_cms_weighment ===")
        res = conn.execute(text("""
            SELECT har_size, COUNT(*) as cnt
            FROM dbo.mis_cms_weighment
            GROUP BY har_size
        """)).fetchall()
        for r in res:
            print(dict(r._mapping))

        print("\n=== 5. CHECK SpecialType IN MIS_CMS_Registration ===")
        res = conn.execute(text("""
            SELECT SpecialType, spltype_PID, COUNT(*) as cnt
            FROM dbo.MIS_CMS_Registration
            GROUP BY SpecialType, spltype_PID
        """)).fetchall()
        for r in res:
            print(dict(r._mapping))

        print("\n=== 6. CHECK ALL DISTINCT PlantSpacing VALUES ===")
        for tbl in ['MIS_CMS_Registration', 'MIS_CMS_Plotwise_Supply', 'mis_cms_weighment']:
            col = 'PlantSpacing' if tbl != 'mis_cms_weighment' else 'plantspacing'
            res = conn.execute(text(f"""
                SELECT [{col}], COUNT(*) as cnt
                FROM dbo.[{tbl}]
                GROUP BY [{col}]
                ORDER BY cnt DESC
            """)).fetchall()
            print(f"\n--- {tbl}.{col} values ---")
            for r in res:
                print(dict(r._mapping))

        print("\n=== 7. CORRELATE Harvester_flag in Plotwise_Supply vs SpecialType / har_size ===")
        # Check if PlotNo / PlotM_UID connects Plotwise_Supply to Registration or Weighment
        res = conn.execute(text("""
            SELECT TOP 10 
                P.Harvester_flag, 
                P.SpecialType as P_SpecialType,
                R.SpecialType as R_SpecialType,
                P.PlantSpacing as P_Spacing,
                R.PlantSpacing as R_Spacing
            FROM dbo.MIS_CMS_Plotwise_Supply P
            LEFT JOIN dbo.MIS_CMS_Registration R 
                ON P.PlotNo = R.PlotNo AND P.season = R.season
            WHERE P.Harvester_flag IS NOT NULL
        """)).fetchall()
        for r in res:
            print(dict(r._mapping))

        print("\n=== 8. CHECK Harvester_flag values vs SpecialType in Plotwise_Supply ===")
        res = conn.execute(text("""
            SELECT Harvester_flag, SpecialType, COUNT(*) as cnt
            FROM dbo.MIS_CMS_Plotwise_Supply
            GROUP BY Harvester_flag, SpecialType
        """)).fetchall()
        for r in res:
            print(dict(r._mapping))

        print("\n=== 9. CHECK Harvester_flag vs har_size in weighment ===")
        # Check weighment joining Plotwise_Supply or Registration
        res = conn.execute(text("""
            SELECT TOP 10 
                W.PlotM_UID, W.har_size, W.plantspacing,
                P.Harvester_flag, P.SpecialType
            FROM dbo.mis_cms_weighment W
            JOIN dbo.MIS_CMS_Plotwise_Supply P ON W.PlotM_UID = P.PlotNo
            WHERE W.har_size IS NOT NULL
        """)).fetchall()
        print("Joined on PlotM_UID = PlotNo:", len(res))
        for r in res:
            print(dict(r._mapping))

if __name__ == "__main__":
    check_details()
