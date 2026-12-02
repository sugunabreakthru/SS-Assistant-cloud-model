import os
import re

base_dir = r"sakthi-sugars-ai-assistant\backend"
ignore_dirs = [".venv", "__pycache__"]

matches = []
for root, dirs, files in os.walk(base_dir):
    dirs[:] = [d for d in dirs if d not in ignore_dirs]
    for file in files:
        if not file.endswith(".py"):
            continue
        filepath = os.path.join(root, file)
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                content = f.read()
            if "filter_service" in content or "FilterResolutionService" in content:
                matches.append(os.path.relpath(filepath, base_dir))
        except Exception:
            pass

print("Files referencing FilterResolutionService / filter_service:")
for m in matches:
    print(" - ", m)

