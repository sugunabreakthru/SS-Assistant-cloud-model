import re

filepath = r"sakthi-sugars-ai-assistant\backend\sql\answer_generator.py"
with open(filepath, "r", encoding="utf-8") as f:
    lines = f.readlines()

for i, line in enumerate(lines, 1):
    for pat in [r"\b202[0-9]\b", r"10/9/2026"]:
        if re.search(pat, line):
            print(f"Line {i}: {line.strip()}")
            break

