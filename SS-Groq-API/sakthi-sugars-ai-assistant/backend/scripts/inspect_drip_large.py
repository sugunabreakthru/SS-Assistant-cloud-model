import os
import sys

backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from database import create_db_engine
from sqlalchemy import text
from schema.excel_metadata_service import EXCEL_PATH
import zipfile
import xml.etree.ElementTree as ET

# 1. Search Table_Column_Description.xlsx for "drip", "large", "ryot"
with zipfile.ZipFile(EXCEL_PATH, 'r') as z:
    shared_strings = []
    if 'xl/sharedStrings.xml' in z.namelist():
        ss_root = ET.fromstring(z.read('xl/sharedStrings.xml'))
        for si in ss_root.findall('{http://schemas.openxmlformats.org/spreadsheetml/2006/main}si'):
            t = si.find('{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t')
            if t is not None and t.text:
                shared_strings.append(t.text)
            else:
                text_parts = [r.find('{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t').text for r in si.findall('{http://schemas.openxmlformats.org/spreadsheetml/2006/main}r') if r.find('{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t') is not None and r.find('{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t').text]
                shared_strings.append("".join(text_parts))

print("=== STRINGS IN EXCEL MATCHING 'DRIP' OR 'LARGE' OR 'RYOT' ===")
for s in shared_strings:
    sl = s.lower()
    if "drip" in sl or "large" in sl or ("ryot" in sl and any(w in sl for w in [">", "<", "acre", "group", "class", "cat", "hold"])):
        print(" - ", s)

# 2. Check Dripflag in MIS_CMS_Registration
engine = create_db_engine()
with engine.connect() as conn:
    print("\n=== DRIPFLAG VALUES IN dbo.MIS_CMS_Registration ===")
    drip_vals = conn.execute(text("SELECT Dripflag, COUNT(*) FROM dbo.MIS_CMS_Registration GROUP BY Dripflag")).fetchall()
    print(drip_vals)

    print("\n=== DRIPTYPE_PID VALUES IN dbo.MIS_CMS_Registration ===")
    drip_pids = conn.execute(text("SELECT DripType_PID, COUNT(*) FROM dbo.MIS_CMS_Registration GROUP BY DripType_PID")).fetchall()
    print(drip_pids)

