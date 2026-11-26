import os
import sys

backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from schema.excel_metadata_service import excel_metadata_service

print("Sheets loaded:", list(excel_metadata_service._cache.keys()))
reg_cols = excel_metadata_service.get_table_columns("mis_cms_registration")
print(f"mis_cms_registration columns: {len(reg_cols)}")
for c in ["season", "extent", "plotoverdate", "registereddate", "location_cd"]:
    print(" - ", c, ":", reg_cols.get(c))

wgt_cols = excel_metadata_service.get_table_columns("mis_cms_weighment")
print(f"\nmis_cms_weighment columns: {len(wgt_cols)}")
for c in ["wgt_season", "netweight", "weighmentdate", "location_cd"]:
    print(" - ", c, ":", wgt_cols.get(c))

