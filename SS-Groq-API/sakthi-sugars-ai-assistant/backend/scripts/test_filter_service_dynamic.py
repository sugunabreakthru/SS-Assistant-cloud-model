import os
import sys

backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from database import create_db_engine
from business.filter_service import FilterResolutionService

engine = create_db_engine()
svc = FilterResolutionService(engine=engine)

print("--- UNITS ---")
units = svc.get_units()
for u in units:
    print(u)

print("\n--- CROP TYPES ---")
crops = svc.get_crop_types()
for c in crops[:6]:
    print(c)
print(f"... total {len(crops)} crop types")

print("\n--- VARIETIES ---")
vars_ = svc.get_varieties()
for v in vars_[:6]:
    print(v)
print(f"... total {len(vars_)} varieties")

print("\n--- HARVESTING METHODS ---")
harv = svc.get_harvesting_methods()
for h in harv:
    print(h)

print("\n--- SEASONS (crushing) ---")
seasons_c = svc.get_seasons("cane_crushing")
for s in seasons_c:
    print(s)

print("\n--- SEASONS (registration) ---")
seasons_r = svc.get_seasons("cane_registration")
for s in seasons_r:
    print(s)

print("\n--- FINANCIAL YEARS ---")
fys = svc.get_financial_years()
for f in fys:
    print(f)

