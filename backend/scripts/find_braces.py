filepath = r"sakthi-sugars-ai-assistant\backend\orchestrator\question_understanding.py"
with open(filepath, "r", encoding="utf-8") as f:
    lines = f.readlines()

for i, line in enumerate(lines[35:128], 36):
    if "{" in line or "}" in line:
        print(f"Line {i}: {line.strip()}")

