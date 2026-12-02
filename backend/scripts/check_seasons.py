import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from database import create_db_engine
from sqlalchemy import text

def check_season_breakdown():
    engine = create_db_engine()
    with engine.connect() as conn:
        res = conn.execute(text("""
            SELECT season, COUNT(DISTINCT PlotNo) as eligible_field_count
            FROM dbo.MIS_CMS_Plotwise_Supply
            WHERE Harvester_flag = 'H'
              AND PlantSpacing IN ('4.5 FEET', '5 FEET', '5.5 FEET', '6 FEET', '6.5 FEET', '8 FEET')
            GROUP BY season
            ORDER BY season
        """)).fetchall()
        for r in res:
            print(dict(r._mapping))

if __name__ == "__main__":
    check_season_breakdown()
