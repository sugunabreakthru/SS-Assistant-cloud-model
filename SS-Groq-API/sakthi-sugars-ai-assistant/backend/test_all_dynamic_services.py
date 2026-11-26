import os
import sys

sys.stdout.reconfigure(encoding="utf-8")

backend_dir = os.path.dirname(os.path.abspath(__file__))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from database import create_db_engine
from business.filter_service import FilterResolutionService
from schema.excel_metadata_service import excel_metadata_service
from schema.schema_service import SchemaService
from orchestrator.question_understanding import get_understanding_system_prompt
from business.knowledge import (
    BUSINESS_DOMAINS,
    is_recovery_rate_question,
    get_recovery_rate_data,
)

print("=" * 70)
print("COMPREHENSIVE VERIFICATION: ALL DYNAMIC SERVICES FROM LIVE DB")
print("=" * 70)

engine = create_db_engine()
svc = FilterResolutionService(engine=engine)

# TEST 1: Dynamic Units
print("\n[TEST 1] Dynamic Factory Units:")
units = svc.get_units()
unit_codes = [u.get("code") for u in units if not u.get("is_all")]
print("  Active unit codes:", unit_codes)
assert set(unit_codes) == {"SNR", "SGA", "MOD"}, f"Unexpected unit codes: {unit_codes}"
assert units[0]["value"] == "ALL", "First unit option must be ALL"
print("  ✓ PASSED: Units dynamically retrieved from live DB.")

# TEST 2: Dynamic Crop Types
print("\n[TEST 2] Dynamic Crop Types (PlantRatoon):")
crops = svc.get_crop_types()
print(f"  Total crop types found: {len(crops)}")
crop_values = [c["value"] for c in crops]
assert "ALL" in crop_values and "P" in crop_values and "R" in crop_values and "R-1" in crop_values
print("  Sample crop types:", [c["label"] for c in crops[:6]])
print("  ✓ PASSED: Crop types dynamically retrieved from live DB.")

# TEST 3: Dynamic Varieties
print("\n[TEST 3] Dynamic Sugarcane Varieties:")
vars_ = svc.get_varieties()
print(f"  Total varieties listed: {len(vars_)}")
assert len(vars_) >= 20, "Should have at least 20 varieties"
assert vars_[0]["value"] == "ALL", "First variety must be ALL"
top_var = vars_[1]
print(f"  Top variety: {top_var['label']} (plot count: {top_var.get('plot_count')})")
assert "86032" in top_var["value"], f"Expected 86032 top variety, got {top_var}"
assert top_var.get("plot_count", 0) > 50000, "86032 must have >50,000 plots"
print("  ✓ PASSED: Varieties with live plot counts dynamically retrieved from DB.")

# TEST 4: Dynamic Harvesting Methods
print("\n[TEST 4] Dynamic Harvesting Methods:")
harv = svc.get_harvesting_methods()
harv_vals = [h["value"] for h in harv]
print("  Harvesting method values:", harv_vals)
assert "ALL" in harv_vals and "H" in harv_vals and "M" in harv_vals
print("  ✓ PASSED: Harvesting methods dynamically retrieved from DB.")

# TEST 5: Dynamic Crushing & Registration Seasons
print("\n[TEST 5] Dynamic Sugar Seasons:")
w_seasons = svc.get_seasons("cane_crushing")
r_seasons = svc.get_seasons("cane_registration")
w_vals = [s["value"] for s in w_seasons if isinstance(s.get("value"), int)]
r_vals = [s["value"] for s in r_seasons if isinstance(s.get("value"), int)]
print(f"  Weighment (Crushing) seasons: {w_vals}")
print(f"  Registration seasons        : {r_vals}")
assert 2025 in w_vals and 2024 in w_vals and 2023 in w_vals
assert 2026 in r_vals and 2025 in r_vals and 2024 in r_vals and 2023 in r_vals
print("  ✓ PASSED: Crushing and Registration seasons dynamically separated and retrieved from DB.")

# TEST 6: Dynamic Financial Years
print("\n[TEST 6] Dynamic Financial Years from Trn_Date_Mst:")
fys = svc.get_financial_years()
fy_vals = [f["value"] for f in fys if f.get("year")]
print(f"  Active financial years: {fy_vals}")
assert "2025" in fy_vals and "2024" in fy_vals and "2023" in fy_vals
print("  ✓ PASSED: Financial years dynamically queried from Trn_Date_Mst bounded by live records.")

# TEST 7: Dynamic Excel Schema & Column Descriptions
print("\n[TEST 7] Dynamic Column Metadata from Table_Column_Description.xlsx:")
reg_doc = excel_metadata_service.get_table_columns("mis_cms_registration")
wgt_doc = excel_metadata_service.get_table_columns("mis_cms_weighment")
print(f"  Registration documented columns: {len(reg_doc)}")
print(f"  Weighment documented columns   : {len(wgt_doc)}")
assert "season" in reg_doc and "Planting season" in reg_doc["season"]["remarks"]
assert "wgt_season" in wgt_doc and "Crushing season" in wgt_doc["wgt_season"]["remarks"]
assert "extent" in reg_doc and "extent" in reg_doc["extent"]["description"]
print("  ✓ PASSED: Excel metadata and business remarks loaded dynamically.")

# TEST 8: Dynamic Schema Service Enrichment
print("\n[TEST 8] Dynamic Schema Service with Column Descriptions:")
ss = SchemaService(engine=engine)
schema_ctx = ss.build_relevant_schema_context("Show cane crushing by division for 2024")
assert "Crushing season" in schema_ctx, "Schema context must contain Excel remarks"
assert "Unit/Factory Code" in schema_ctx, "Schema context must contain Excel column descriptions"
print("  ✓ PASSED: Schema service enriches column definitions dynamically.")

# TEST 9: Dynamic Question Understanding Prompt Builder
print("\n[TEST 9] Dynamic Question Understanding System Prompt:")
prompt = get_understanding_system_prompt()
assert "DATABASE METADATA & FACTS (DYNAMIC LIVE DB):" in prompt
assert "2023, 2024, 2025" in prompt
assert "'SNR'" in prompt and "'SGA'" in prompt and "'MOD'" in prompt
print("  ✓ PASSED: Question understanding prompt dynamically injects live DB facts.")

# TEST 10: Historical Sugar Recovery Rates (Explicit User Exception Preserved)
print("\n[TEST 10] Historical Sugar Recovery Rates (KB Exception):")
assert is_recovery_rate_question("What is the sugar recovery rate for 2023?")
rec_data = {item["Year"]: item["RecoveryRate"] for item in get_recovery_rate_data()}
assert rec_data[2023] == 9.41, f"Expected 9.41%, got {rec_data}"
rec_all = BUSINESS_DOMAINS["historical_sugar_recovery_rate"]["historical_data"]
years_covered = {d["Year"]: d["RecoveryRate"] for d in rec_all}
expected_rec = {2021: 8.96, 2022: 9.34, 2023: 9.41, 2024: 8.96, 2025: 8.18}
assert years_covered == expected_rec, f"Recovery rates mismatch! Got {years_covered}, expected {expected_rec}"
print("  ✓ PASSED: Historical Sugar Recovery Rates strictly preserved in Knowledge Base as requested.")

print("\n" + "=" * 70)
print("ALL 10 DYNAMIC ARCHITECTURE TESTS PASSED SUCCESSFULLY (100%)!")
print("=" * 70)
