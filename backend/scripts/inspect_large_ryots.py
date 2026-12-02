import os
import sys

backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from database import create_db_engine
from sqlalchemy import text
from schema.excel_metadata_service import excel_metadata_service

engine = create_db_engine()

# 1. Check Excel metadata for all columns in MIS_CANE_REGISTRATION that mention 'group', 'category', 'ryot', 'type', 'large', 'small', 'farmer'
reg_cols = excel_metadata_service.get_table_columns("mis_cms_registration")
print("=== REGISTRATION COLUMNS MATCHING CATEGORY / TYPE / GROUP / RYOT ===")
for cname, meta in reg_cols.items():
    combined = f"{cname} {meta['description']} {meta['remarks']}".lower()
    if any(k in combined for k in ["group", "cat", "ryot", "type", "large", "small", "class", "extent"]):
        print(f" - {meta['name']} ({meta['type']}): desc='{meta['description']}', remarks='{meta['remarks']}'")

# 2. Check MIS_CMS_FARMER_COUNT_DATA1
fc_cols = excel_metadata_service.get_table_columns("mis_cms_farmer_count_data1")
print("\n=== FARMER COUNT DATA1 COLUMNS ===")
for cname, meta in fc_cols.items():
    print(f" - {meta['name']} ({meta['type']}): desc='{meta['description']}', remarks='{meta['remarks']}'")

# 3. Check live columns in dbo.MIS_CMS_Registration
with engine.connect() as conn:
    cols = conn.execute(text("SELECT COLUMN_NAME, DATA_TYPE FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME = 'MIS_CMS_Registration'")).fetchall()
    print("\n=== ALL LIVE COLUMNS IN dbo.MIS_CMS_Registration ===")
    for c, dt in cols:
        if any(k in c.lower() for k in ["group", "cat", "ryot", "type", "class", "size", "large", "holding"]):
            print(f" - {c} ({dt})")

    # Check distinct values of any candidate category columns
    print("\n=== SAMPLE EXTENT DISTRIBUTION PER RYOT IN REGISTRATION ===")
    sample = conn.execute(text("""
        SELECT TOP 10 
            RyotM_UID,
            SUM(Extent) AS TotalExtent,
            CASE 
                WHEN SUM(Extent) < 2.5 THEN 'Small (<2.5 Acres)'
                WHEN SUM(Extent) <= 5.0 THEN 'Medium (2.5 - 5 Acres)'
                ELSE 'Large (>5 Acres)'
            END AS HoldingCategory
        FROM dbo.MIS_CMS_Registration
        WHERE season = 2025
        GROUP BY RyotM_UID
        ORDER BY TotalExtent DESC
    """)).fetchall()
    for s in sample:
        print(" ", s)

    # Check ParameterM for 'LARGE', 'SMALL', 'MEDIUM', 'RYOT'
    print("\n=== PARAMETER M FOR RYOT / HOLDING / LARGE / SMALL ===")
    params = conn.execute(text("SELECT * FROM dbo.MIS_CMS_ParameterM WHERE Parametername LIKE '%LARGE%' OR Parametername LIKE '%SMALL%' OR Parametername LIKE '%MEDIUM%' OR Parametername LIKE '%RYOT%' OR Parametername LIKE '%ACRE%'")).fetchall()
    for p in params:
        print(" ", p)
