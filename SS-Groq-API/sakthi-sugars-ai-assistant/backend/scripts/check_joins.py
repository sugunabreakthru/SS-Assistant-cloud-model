import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from database import create_db_engine
from sqlalchemy import text

def check_joins():
    engine = create_db_engine()
    with engine.connect() as conn:
        print("=== CHECK RELATIONSHIP BETWEEN Plotwise_Supply AND Registration ===")
        res = conn.execute(text("""
            SELECT TOP 5
                P.season, P.PlotNo, P.FarmerNo, P.Harvester_flag, P.PlantSpacing as P_Spacing,
                R.PlotM_UID, R.PlotNo as R_PlotNo, R.SpecialType, R.PlantSpacing as R_Spacing
            FROM dbo.MIS_CMS_Plotwise_Supply P
            JOIN dbo.MIS_CMS_Registration R ON P.PlotNo = R.PlotNo AND P.season = R.season
            WHERE P.Harvester_flag = 'H'
        """)).fetchall()
        for r in res:
            print(dict(r._mapping))

        print("\n=== DOES Plotwise_Supply ALONE HAVE ALL FIELD DATA? ===")
        res = conn.execute(text("""
            SELECT 
                COUNT(*) as total_rows,
                COUNT(DISTINCT PlotNo) as distinct_plots,
                COUNT(DISTINCT Division_Name) as distinct_divisions,
                COUNT(DISTINCT Section_Name) as distinct_sections,
                COUNT(DISTINCT season) as distinct_seasons
            FROM dbo.MIS_CMS_Plotwise_Supply
            WHERE Harvester_flag = 'H'
        """)).fetchall()
        print("Plotwise_Supply fields:", [dict(r._mapping) for r in res])

        print("\n=== CHECK SEASONS IN Plotwise_Supply ===")
        res = conn.execute(text("""
            SELECT season, COUNT(*) as cnt, COUNT(DISTINCT PlotNo) as distinct_plots
            FROM dbo.MIS_CMS_Plotwise_Supply
            GROUP BY season
            ORDER BY season
        """)).fetchall()
        for r in res:
            print(dict(r._mapping))

        print("\n=== CHECK DIVISIONS IN Plotwise_Supply ===")
        res = conn.execute(text("""
            SELECT Division_Name, COUNT(*) as cnt, COUNT(DISTINCT PlotNo) as distinct_plots
            FROM dbo.MIS_CMS_Plotwise_Supply
            WHERE Harvester_flag = 'H'
            GROUP BY Division_Name
            ORDER BY distinct_plots DESC
        """)).fetchall()
        for r in res:
            print(dict(r._mapping))

if __name__ == "__main__":
    check_joins()
