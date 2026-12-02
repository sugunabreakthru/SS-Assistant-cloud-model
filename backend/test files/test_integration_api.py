"""
Integration test for FastAPI chat endpoint and chart visualization responses.
"""

import sys
from pathlib import Path
from fastapi.testclient import TestClient
import unittest
from unittest.mock import MagicMock, patch

_BACKEND_DIR = str(Path(__file__).resolve().parent.parent)
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from main import app
from visualization.chart_selector import ChartSelector, sanitize_data_for_json, select_visualization


class TestChatVisualizationAPI(unittest.TestCase):

    def setUp(self):
        self.client = TestClient(app)

    def test_root_and_health(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "online")

        health = self.client.get("/api/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.json()["status"], "ok")

    def test_greeting_endpoint_response_structure(self):
        # General greeting does not invoke database
        response = self.client.post(
            "/api/chat",
            json={"message": "Hello, how are you?", "conversation_id": "test-session"},
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data.get("success"))
        self.assertIn("answer", data)
        self.assertIn("data", data)
        self.assertIn("visualization", data)
        self.assertIsNone(data["visualization"])
        self.assertEqual(data["data"], [])

    @patch("orchestrator.orchestrator.AIOrchestrator.process_question")
    def test_seasonal_crushing_comparison_response(self, mock_process):
        # Mock seasonal crushing comparison query result
        mock_process.return_value = {
            "status": "success",
            "conversation_id": "test-season-comp",
            "question": "Compare the crushing quantity of Unit 1, Unit 2 and Unit 4 for the current season and previous season.",
            "contextualized_question": "Compare the crushing quantity of Unit 1, Unit 2 and Unit 4 for current and previous season",
            "intent": "Cane Crushing Comparison",
            "sql": "SELECT Location_cd AS unit, season, SUM(NetWeight) AS crushing_quantity FROM dbo.mis_cms_weighment GROUP BY Location_cd, season",
            "answer": "Unit 1 recorded the highest crushing quantity with 135,000 tonnes in the current season.",
            "data": [
                {"unit": "SNR", "season": "2024", "crushing_quantity": 120000},
                {"unit": "SNR", "season": "2025", "crushing_quantity": 135000},
                {"unit": "SGA", "season": "2024", "crushing_quantity": 80000},
                {"unit": "SGA", "season": "2025", "crushing_quantity": 90000},
                {"unit": "MOD", "season": "2024", "crushing_quantity": 75000},
                {"unit": "MOD", "season": "2025", "crushing_quantity": 82000},
            ],
            "columns": ["unit", "season", "crushing_quantity"],
            "visualization": {
                "type": "grouped_bar",
                "title": "Season-wise Crushing Comparison",
                "xKey": "unit",
                "yKey": "crushing_quantity",
                "seriesKey": "season",
                "unit": "Tonnes",
                "xAxisLabel": "Unit",
                "yAxisLabel": "Tonnes",
                "suggestedTypes": ["grouped_bar", "stacked_bar", "bar", "table"],
            },
            "row_count": 6,
            "response_time_ms": 320,
            "success": True,
        }

        response = self.client.post(
            "/api/chat",
            json={
                "message": "Compare the crushing quantity of Unit 1, Unit 2 and Unit 4 for the current season and previous season.",
                "conversation_id": "test-season-comp",
            },
        )
        self.assertEqual(response.status_code, 200)
        res_json = response.json()
        self.assertTrue(res_json["success"])
        self.assertIn("answer", res_json)
        self.assertEqual(len(res_json["data"]), 6)
        self.assertEqual(res_json["visualization"]["type"], "grouped_bar")
        self.assertEqual(res_json["visualization"]["unit"], "Tonnes")


if __name__ == "__main__":
    unittest.main()
