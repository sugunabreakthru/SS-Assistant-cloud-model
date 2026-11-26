import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from database import create_db_engine
from sqlalchemy import inspect, text

def run_inspection():
    engine = create_db_engine()
    insp = inspect(engine)
    print("=== SEARCHING FOR HARVEST / SPACING COLUMNS ===")
    
    tables = insp.get_table_names(schema='dbo')
    views = insp.get_view_names(schema='dbo')
    
    print(f"Tables in dbo: {tables}")
    print(f"Views in dbo: {views}")
    
    found_cols = []
    for t in tables:
        cols = insp.get_columns(t, schema='dbo')
        for c in cols:
            name = c['name'].lower()
            if any(term in name for term in ['harv', 'har_', 'spac', 'flag', 'size', 'type', 'plant']):
                found_cols.append((t, c['name'], str(c['type'])))
                
    for t, cname, ctype in found_cols:
        print(f"dbo.{t} -> {cname} ({ctype})")
        
    print("\n=== DETAILED COLUMN ANALYSIS ===")
    with engine.connect() as conn:
        for t, cname, ctype in found_cols:
            try:
                # Get distinct values for these columns
                distinct_res = conn.execute(text(f"SELECT DISTINCT TOP 15 [{cname}] FROM dbo.[{t}] WHERE [{cname}] IS NOT NULL")).fetchall()
                vals = [r[0] for r in distinct_res]
                count_null = conn.execute(text(f"SELECT COUNT(*) FROM dbo.[{t}] WHERE [{cname}] IS NULL")).scalar()
                count_total = conn.execute(text(f"SELECT COUNT(*) FROM dbo.[{t}]")).scalar()
                print(f"\nTable dbo.{t}, Column: {cname} ({ctype}):")
                print(f"  Total rows: {count_total}, Null rows: {count_null}")
                print(f"  Sample distinct values (top 15): {vals}")
            except Exception as e:
                print(f"Error querying {t}.{cname}: {e}")

if __name__ == "__main__":
    run_inspection()
