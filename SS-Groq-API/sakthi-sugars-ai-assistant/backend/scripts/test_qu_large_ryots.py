import os
import sys

backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from llm.qwen_service import QwenService
from orchestrator.question_understanding import QuestionUnderstandingService

qwen = QwenService()
qu = QuestionUnderstandingService(qwen_service=qwen)

q = "Get me the Large Ryots in Numbers , who have no Drip facility at their disposal"
res = qu.understand(q)

print("QUESTION UNDERSTANDING RESULT:")
for k, v in res.items():
    print(f" {k}: {v}")
