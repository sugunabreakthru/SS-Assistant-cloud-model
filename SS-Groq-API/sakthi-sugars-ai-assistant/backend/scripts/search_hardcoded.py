import os
import re

search_patterns = [
    r"\b202[0-9]\b",
    r"\b['\"]SNR['\"]",
    r"\b['\"]SGA['\"]",
    r"\b['\"]MOD['\"]",
    r"28-sep",
    r"10/9/2026",
    r"8\.96",
]

base_dir = r"sakthi-sugars-ai-assistant\backend"
ignore_dirs = [".venv", "__pycache__", "tests"]

matches = {}

for root, dirs, files in os.walk(base_dir):
    dirs[:] = [d for d in dirs if d not in ignore_dirs]
    for file in files:
        if not file.endswith(".py"):
            continue
        filepath = os.path.join(root, file)
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                lines = f.readlines()
            for line_no, line in enumerate(lines, 1):
                for p in search_patterns:
                    if re.search(p, line):
                        rel = os.path.relpath(filepath, base_dir)
                        matches.setdefault(rel, []).append((line_no, line.strip()))
                        break
        except Exception as e:
            pass

print(f"Found matches across {len(matches)} files:")
for rel, list_matches in matches.items():
    print(f"\n--- {rel} ({len(list_matches)} matches) ---")
    for lno, text in list_matches[:5]:
        print(f"  Line {lno}: {text}")
    if len(list_matches) > 5:
        print(f"  ... and {len(list_matches) - 5} more lines")

