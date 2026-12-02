import sys
from pathlib import Path
import zipfile
import xml.etree.ElementTree as ET

backend_dir = Path(__file__).resolve().parents[1]
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from schema.excel_metadata_service import EXCEL_PATH

with zipfile.ZipFile(EXCEL_PATH, 'r') as z:
    # Read workbook.xml to get sheet names
    wb_xml = z.read('xl/workbook.xml')
    root = ET.fromstring(wb_xml)
    ns = {'main': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    sheets = root.find('main:sheets', ns)
    print("Sheets in workbook:")
    for s in sheets:
        print(" - ", s.attrib.get('name'))

