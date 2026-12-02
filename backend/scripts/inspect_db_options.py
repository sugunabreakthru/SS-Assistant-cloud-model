import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from database import create_db_engine
from sqlalchemy import text

def inspect_db():
    engine = create_db_engine()
    with engine.connect() as conn:
        print("=== BASE TABLES ===")
        tables = conn.execute(text("SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_TYPE='BASE TABLE' ORDER BY TABLE_NAME")).fetchall()
        for t in tables:
            print(t[0])

        print("\n=== COLUMNS RELATED TO DIVISION, SECTION, UNIT, SEASON, YEAR ===")
        cols = conn.execute(text("""
            SELECT TABLE_NAME, COLUMN_NAME, DATA_TYPE
            FROM INFORMATION_SCHEMA.COLUMNS
            WHERE COLUMN_NAME LIKE '%div%'
               OR COLUMN_NAME LIKE '%sec%'
               OR COLUMN_NAME LIKE '%unit%'
               OR COLUMN_NAME LIKE '%season%'
               OR COLUMN_NAME LIKE '%year%'
               OR COLUMN_NAME LIKE '%crop%'
               OR COLUMN_NAME LIKE '%var%'
            ORDER BY TABLE_NAME, COLUMN_NAME
        """)).fetchall()
        for c in cols:
            print(f"{c[0]}.{c[1]} ({c[2]})")

if __name__ == "__main__":
    inspect_db()
