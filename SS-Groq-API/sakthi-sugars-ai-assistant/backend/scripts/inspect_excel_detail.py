import sys
from pathlib import Path
import zipfile
import xml.etree.ElementTree as ET

backend_dir = Path(__file__).resolve().parents[1]
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from schema.excel_metadata_service import EXCEL_PATH

with zipfile.ZipFile(EXCEL_PATH, 'r') as z:
    shared_strings = []
    if 'xl/sharedStrings.xml' in z.namelist():
        ss_root = ET.fromstring(z.read('xl/sharedStrings.xml'))
        for si in ss_root.findall('{http://schemas.openxmlformats.org/spreadsheetml/2006/main}si'):
            t = si.find('{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t')
            if t is not None and t.text:
                shared_strings.append(t.text)
            else:
                # might have multiple r/t
                text_parts = [r.find('{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t').text for r in si.findall('{http://schemas.openxmlformats.org/spreadsheetml/2006/main}r') if r.find('{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t') is not None and r.find('{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t').text]
                shared_strings.append("".join(text_parts))

    wb_xml = z.read('xl/workbook.xml')
    root = ET.fromstring(wb_xml)
    ns = {'main': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    sheets = root.find('main:sheets', ns)
    
    # map sheet r:id to target file in xl/worksheets/
    rels_xml = z.read('xl/_rels/workbook.xml.rels')
    rels_root = ET.fromstring(rels_xml)
    rel_map = {}
    for rel in rels_root.findall('{http://schemas.openxmlformats.org/package/2006/relationships}Relationship'):
        rel_map[rel.attrib['Id']] = rel.attrib['Target']

    for s in sheets:
        s_name = s.attrib.get('name')
        r_id = s.attrib.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id')
        target_path = 'xl/' + rel_map[r_id]
        sheet_root = ET.fromstring(z.read(target_path))
        rows = sheet_root.findall('{http://schemas.openxmlformats.org/spreadsheetml/2006/main}sheetData/{http://schemas.openxmlformats.org/spreadsheetml/2006/main}row')
        print(f"\n================ SHEET: {s_name} (rows: {len(rows)}) ================")
        for r in rows[:5]:
            row_vals = []
            for c in r.findall('{http://schemas.openxmlformats.org/spreadsheetml/2006/main}c'):
                v = c.find('{http://schemas.openxmlformats.org/spreadsheetml/2006/main}v')
                if v is not None and v.text:
                    if c.attrib.get('t') == 's':
                        idx = int(v.text)
                        row_vals.append(shared_strings[idx] if idx < len(shared_strings) else "")
                    else:
                        row_vals.append(v.text)
                else:
                    row_vals.append("")
            print(row_vals)

