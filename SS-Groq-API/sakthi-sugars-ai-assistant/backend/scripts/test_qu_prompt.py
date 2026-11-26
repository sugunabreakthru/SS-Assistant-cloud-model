import os
import sys

backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from orchestrator.question_understanding import get_understanding_system_prompt

prompt = get_understanding_system_prompt()
print("Generated dynamic system prompt preview (first 400 chars):")
print(prompt[:400])
print("\n... Check dynamic section:")
for line in prompt.split("\n"):
    if "DATABASE METADATA & FACTS" in line or "Available Weighment Seasons" in line or "Units:" in line:
        print(" > ", line)

