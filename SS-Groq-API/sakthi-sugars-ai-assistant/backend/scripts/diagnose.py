import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from database import create_db_engine
from sqlalchemy import inspect, text

def inspect_db():
    engine = create_db_engine()
    insp = inspect(engine)
    print("=== TABLES & COLUMNS ===")
    for table_name in insp.get_table_names(schema='dbo'):
        cols = [f"{c['name']} ({c['type']})" for c in insp.get_columns(table_name, schema='dbo')]
        print(f"\nTABLE dbo.{table_name}:")
        print("  " + "\n  ".join(cols))
    
    print("\n=== SAMPLE DATA CHECK ===")
    with engine.connect() as conn:
        for t in ["mis_cms_weighment", "MIS_CMS_Registration", "MIS_CMS_Plotwise_Supply", "MIS_CMS_MD_Registration_Review", "MIS_CMS_FARMER_COUNT_DATA1", "MIS_CMS_Target_data", "MIS_CMS_Setts_Supply_Receipt", "MIS_CMS_Cane_Divertion", "MIS_Rainfall_data"]:
            try:
                res = conn.execute(text(f"SELECT TOP 2 * FROM dbo.{t}"))
                print(f"\n--- dbo.{t} sample columns & values ---")
                rows = [dict(r._mapping) for r in res]
                if rows:
                    print("Keys:", list(rows[0].keys()))
                    print("Sample row 1:", rows[0])
                else:
                    print("Empty table")
            except Exception as e:
                print(f"Error reading {t}: {e}")

if __name__ == "__main__":
    inspect_db()
