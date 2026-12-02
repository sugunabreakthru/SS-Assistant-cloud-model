import sys
import unittest
from pathlib import Path

_BACKEND_DIR = str(Path(__file__).resolve().parent.parent)
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from fastapi.testclient import TestClient

from main import app


class AnalyticsApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_get_analytics_filters(self):
        response = self.client.get("/api/analytics/filters")
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertTrue(payload.get("success"))
        self.assertIn("default_season", payload)
        self.assertTrue(len(payload.get("seasons", [])) >= 3)
        self.assertTrue(len(payload.get("financial_years", [])) >= 2)
        self.assertTrue(any(u["value"] == "SNR" for u in payload.get("units", [])))
        self.assertTrue(len(payload.get("divisions", [])) > 5)
        self.assertTrue(any(p["value"] == "CUSTOM" for p in payload.get("periods", [])))
        self.assertFalse(any(p["value"] in {"H1", "H2", "Q1", "Q2", "Q3", "Q4"} for p in payload.get("periods", [])))

    def test_analytics_overview_default_season(self):
        response = self.client.post(
            "/api/analytics/overview",
            json={
                "season": 2025,
                "financial_year": "ALL",
                "unit": "ALL",
                "division": "ALL",
                "period": "FULL",
            },
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data.get("success"))

        # Row 1: Season Progress & Target Achievement (including Q1-Q4 quarters)
        sp = data["season_progress"]
        self.assertGreater(sp["active_days"], 0)
        self.assertGreater(sp["progress_pct"], 0)
        self.assertGreater(sp["total_crushed_mt"], 1000000)
        self.assertEqual(sp["calendar_mode"], "season")
        self.assertEqual([q["months"] for q in sp["quarters"]], ["Oct–Dec", "Jan–Mar", "Apr–Jun", "Jul–Sep"])
        ta = data["target_achievement"]
        self.assertGreater(ta["achievement_pct"], 50)
        self.assertIsNotNone(ta["delta_pct"])
        self.assertEqual(len(ta["quarters"]), 4)
        self.assertEqual([q["months"] for q in ta["quarters"]], ["Oct–Dec", "Jan–Mar", "Apr–Jun", "Jul–Sep"])
        self.assertAlmostEqual(sum(q["target_acres"] for q in ta["quarters"]), ta["target_acres"], delta=5)

        # Row 2: Crushing Trend, Funnel, Insights
        ct = data["crushing_trend"]
        self.assertGreater(len(ct["monthly"]), 5)
        self.assertTrue(ct["monthly"][0]["crushed_mt"] > 0)
        self.assertGreater(len(ct["weekly"]), 10)
        self.assertGreaterEqual(len(ct["yearly"]), 3)
        self.assertGreaterEqual(len(ct["recovery_annual"]), 5)

        stages = data["conversion_funnel"]["stages"]
        self.assertEqual(len(stages), 5)
        self.assertGreater(stages[0]["value"], 0)
        self.assertGreater(stages[-1]["value"], 0)
        self.assertGreaterEqual(len(data["key_insights"]), 3)

        # Row 3: Target vs Actual, Unit Top 3 (default ALL/ALL), Balance / Disposal
        self.assertEqual(len(data["target_vs_actual"]["rows"]), 4)
        self.assertEqual(data["division_performance"]["mode"], "unit")
        self.assertEqual(len(data["division_performance"]["top_3"]), 3)
        self.assertEqual(len(data["division_performance"]["top_5"]), 3)
        self.assertEqual(data["division_performance"]["bottom_5"], [])
        self.assertGreaterEqual(data["division_performance"]["total_count"], 3)
        self.assertGreater(data["balance_disposal"]["total_acres"], 10000)

        # Row 4: Season Comparison, Variety, Financing & Spend
        self.assertEqual(len(data["season_comparison"]["seasons"]), 3)
        comp_metrics = data["season_comparison"]["metrics"]
        self.assertEqual(len(comp_metrics), 7)
        metric_names = [m["metric"] for m in comp_metrics]
        self.assertIn("Newly Registered Farmers", metric_names)
        self.assertIn("Exit Farmers", metric_names)
        self.assertEqual(data["variety_performance"]["mode"], "harvest")
        self.assertGreaterEqual(len(data["variety_performance"]["rows"]), 3)
        self.assertGreater(data["support_overview"]["financing"]["total_acres"], 10000)
        self.assertGreater(data["support_overview"]["ops_spend"]["total_cr"], 10)

    def test_analytics_overview_standing_season_2026(self):
        response = self.client.post(
            "/api/analytics/overview",
            json={
                "season": 2026,
                "financial_year": "ALL",
                "unit": "ALL",
                "division": "ALL",
                "period": "FULL",
            },
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data.get("success"))
        self.assertGreater(data["target_achievement"]["actual_acres"], 10000)
        self.assertEqual(data["variety_performance"]["mode"], "registration")
        self.assertGreater(data["balance_disposal"]["balance_area_acres"], 10000)

    def test_analytics_overview_unit_division_and_period_filters(self):
        response = self.client.post(
            "/api/analytics/overview",
            json={
                "season": 2025,
                "financial_year": "2025",
                "unit": "SNR",
                "division": "BHAVANI",
                "period": "H2",
            },
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data.get("success"))
        self.assertEqual(data["division_performance"]["total_count"], 1)
        self.assertEqual(data["division_performance"]["top_3"][0]["division"], "BHAVANI")
        self.assertEqual(data["division_performance"]["top_3"][0]["unit_code"], "SNR")
        # H2 (Oct 2025 - Mar 2026) monthly buckets should all fall in that window
        for pt in data["crushing_trend"]["monthly"]:
            ym = (pt["yr"], pt["mo"])
            self.assertGreaterEqual(ym, (2025, 10))
            self.assertLessEqual(ym, (2026, 3))

    def test_analytics_overview_custom_range_and_validation(self):
        ok_resp = self.client.post(
            "/api/analytics/overview",
            json={
                "season": 2025,
                "financial_year": "ALL",
                "unit": "SGA",
                "division": "ALL",
                "period": "CUSTOM",
                "start_year": 2025,
                "start_month": 11,
                "end_year": 2026,
                "end_month": 3,
            },
        )
        self.assertEqual(ok_resp.status_code, 200)
        ok_data = ok_resp.json()
        self.assertTrue(ok_data.get("success"))
        self.assertEqual(ok_data["filters"]["unit"], "SGA")
        self.assertEqual(ok_data["division_performance"]["mode"], "division")
        self.assertEqual(len(ok_data["division_performance"]["top_5"]), 5)
        self.assertEqual(len(ok_data["division_performance"]["bottom_5"]), 5)
        self.assertLessEqual(
            ok_data["division_performance"]["bottom_5"][0]["cane_crushed_mt"],
            ok_data["division_performance"]["top_5"][0]["cane_crushed_mt"],
        )
        self.assertTrue(all(d["unit_code"] == "SGA" for d in ok_data["division_performance"]["all_divisions"]))
        self.assertGreater(ok_data["division_performance"]["total_count"], 5)

        fy_resp = self.client.post(
            "/api/analytics/overview",
            json={
                "calendar_mode": "fy",
                "season": 2025,
                "financial_year": "2025",
                "unit": "ALL",
                "division": "ALL",
                "period": "FULL",
            },
        )
        self.assertEqual(fy_resp.status_code, 200)
        fy_data = fy_resp.json()
        self.assertEqual(fy_data["filters"]["calendar_mode"], "fy")
        self.assertEqual(fy_data["filters"]["month_span"], "Apr – Mar")
        self.assertEqual(
            [q["months"] for q in fy_data["season_progress"]["quarters"]],
            ["Apr–Jun", "Jul–Sep", "Oct–Dec", "Jan–Mar"],
        )
        self.assertEqual(
            [q["months"] for q in fy_data["target_achievement"]["quarters"]],
            ["Apr–Jun", "Jul–Sep", "Oct–Dec", "Jan–Mar"],
        )
        for pt in fy_data["crushing_trend"]["monthly"]:
            ym = (pt["yr"], pt["mo"])
            self.assertGreaterEqual(ym, (2025, 4))
            self.assertLessEqual(ym, (2026, 3))

        bad_resp = self.client.post(
            "/api/analytics/overview",
            json={
                "season": 2025,
                "period": "CUSTOM",
                "start_year": 2026,
                "start_month": 5,
                "end_year": 2026,
                "end_month": 2,
            },
        )
        self.assertEqual(bad_resp.status_code, 400)

    def test_analytics_knowledge_base_and_retriever(self):
        from knowledge_base import (
            ANALYTICS_KNOWLEDGE_BASE,
            get_analytics_knowledge_context,
            knowledge_retriever,
        )

        self.assertEqual(ANALYTICS_KNOWLEDGE_BASE.get("knowledge_base_name"), "analytics")
        self.assertEqual(ANALYTICS_KNOWLEDGE_BASE.get("name"), "analytics")

        expected_functionalities = {
            "season_progress",
            "target_achievement",
            "crushing_trend",
            "conversion_funnel",
            "key_insights",
            "target_vs_actual",
            "division_wise_performance",
            "balance_area_and_disposal_type",
            "season_performance_comparison",
            "variety_wise_performance",
            "crop_loan_and_ops_spend_overview",
            "csv_export",
        }
        self.assertEqual(
            set(ANALYTICS_KNOWLEDGE_BASE.get("functionalities", {}).keys()),
            expected_functionalities,
        )

        ctx = get_analytics_knowledge_context()
        self.assertIn("ANALYTICS KNOWLEDGE BASE ('analytics')", ctx)
        self.assertIn("Cane Conversion Funnel", ctx)
        self.assertIn("Crop Loan & Support / Ops Spend Overview", ctx)

        for q in [
            "Explain all functionalities in the analytics workspace",
            "Show the cane conversion funnel and ops spend breakdown for season 2025",
            "Give a detailed breakdown for season 2025-26 covering target gap, yield drivers, and standing balance area.",
        ]:
            retrieved = knowledge_retriever.retrieve_for_question(q)
            self.assertTrue(retrieved.get("matched"), f"Expected match for: {q}")
            self.assertIn(
                "ANALYTICS KNOWLEDGE BASE ('analytics')",
                retrieved.get("prompt_context", ""),
            )
            self.assertIn("mis_cms_registration", retrieved.get("selected_table_ids", []))


if __name__ == "__main__":
    unittest.main()

