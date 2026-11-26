import os
import sys
import time

sys.stdout.reconfigure(encoding="utf-8")

backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from test_dynamic_business_filters import init_test_orchestrator

orch = init_test_orchestrator()

print("\n[TEST SCENARIO 9]")
conv9 = f"test-scen-9-quick-{int(time.time())}"
t1 = orch.process_question("Show cane crushing by division.", conversation_id=conv9)
print("Turn 1 status:", t1.get("status"))
assert t1.get("status") == "clarification_needed"

t2 = orch.process_question("AMMAPET", conversation_id=conv9)
print("Turn 2 status:", t2.get("status"))
print("Turn 2 SQL   :", t2.get("sql"))
assert t2.get("status") == "success"

t3 = orch.process_question("What was the registered cane extent for this division?", conversation_id=conv9)
print("Turn 3 status :", t3.get("status"))
print("Turn 3 Context:", t3.get("contextualized_question"))
print("Turn 3 SQL    :", t3.get("sql"))
assert t3.get("status") == "success"
print("✓ Scenario 9 PASSED!")
