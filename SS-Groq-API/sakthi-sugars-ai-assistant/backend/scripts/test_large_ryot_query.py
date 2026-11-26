import os
import sys

backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from database import create_db_engine
from sqlalchemy import text

engine = create_db_engine()

with engine.connect() as conn:
    print("--- 1. RYOT-LEVEL HOLDING > 5 ACRES (ALL SEASONS) ---")
    q1 = text("""
        WITH RyotHolding AS (
            SELECT 
                R.RyotM_UID,
                SUM(R.Extent) AS TotalExtent,
                MAX(CAST(R.Dripflag AS INT)) AS HasDrip
            FROM dbo.MIS_CMS_Registration AS R
            GROUP BY R.RyotM_UID
        )
        SELECT 
            COUNT(*) AS TotalLargeRyots,
            SUM(CASE WHEN HasDrip = 0 THEN 1 ELSE 0 END) AS LargeRyotsWithoutDrip,
            SUM(CASE WHEN HasDrip = 1 THEN 1 ELSE 0 END) AS LargeRyotsWithDrip
        FROM RyotHolding
        WHERE TotalExtent > 5.0
    """)
    print(conn.execute(q1).fetchall())

    print("\n--- 2. RYOT-LEVEL HOLDING > 5 ACRES (BY SEASON) ---")
    q2 = text("""
        WITH RyotHolding AS (
            SELECT 
                R.season,
                R.RyotM_UID,
                SUM(R.Extent) AS TotalExtent,
                MAX(CAST(R.Dripflag AS INT)) AS HasDrip
            FROM dbo.MIS_CMS_Registration AS R
            WHERE R.season IN (2025, 2026)
            GROUP BY R.season, R.RyotM_UID
        )
        SELECT 
            season,
            COUNT(*) AS TotalLargeRyots,
            SUM(CASE WHEN HasDrip = 0 THEN 1 ELSE 0 END) AS LargeRyotsWithoutDrip,
            SUM(CASE WHEN HasDrip = 1 THEN 1 ELSE 0 END) AS LargeRyotsWithDrip
        FROM RyotHolding
        WHERE TotalExtent > 5.0
        GROUP BY season
        ORDER BY season DESC
    """)
    print(conn.execute(q2).fetchall())

    print("\n--- 3. PLOT-LEVEL EXTENT > 5 ACRES (WHERE Extent > 5.0) ---")
    q3 = text("""
        SELECT 
            COUNT(DISTINCT R.RyotM_UID) AS LargeRyotsPlotLevel
        FROM dbo.MIS_CMS_Registration AS R
        WHERE R.Extent > 5.0
          AND (R.Dripflag = 0 OR R.Dripflag IS NULL)
    """)
    print(conn.execute(q3).fetchall())

