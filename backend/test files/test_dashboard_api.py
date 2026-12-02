"""
Tests for Dashboard filters and SQL Server report generation endpoints.
"""

import sys
import unittest
from pathlib import Path

_BACKEND_DIR = str(Path(__file__).resolve().parent.parent)
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from fastapi.testclient import TestClient

from main import app
from knowledge_base import DASHBOARD_KNOWLEDGE_BASE, knowledge_retriever


class TestDashboardAPI(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_get_dashboard_filters(self):
        res = self.client.get("/api/dashboard/filters")
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertTrue(body["success"])
        self.assertGreaterEqual(len(body["units"]), 2)
        self.assertGreaterEqual(len(body["divisions"]), 2)
        self.assertGreaterEqual(len(body["years"]), 1)
        self.assertEqual(len(body["months"]), 12)

    def test_generate_all_three_reports(self):
        for rtype in ("overview", "cane_review", "cane_harvest"):
            res = self.client.post(
                "/api/dashboard/report",
                json={
                    "report_type": rtype,
                    "unit": "ALL",
                    "division": "ALL",
                    "start_year": 2025,
                    "start_month": 1,
                    "end_year": 2025,
                    "end_month": 12,
                },
            )
            self.assertEqual(res.status_code, 200, f"Failed for {rtype}: {res.text}")
            data = res.json()
            self.assertTrue(data["success"])
            self.assertEqual(data["report_type"], rtype)
            self.assertGreater(len(data["kpis"]), 0)
            self.assertEqual(len(data["executive_kpis"]), 4)
            self.assertEqual(
                [k["id"] for k in data["executive_kpis"]],
                ["cane_crushed_latest", "registered_area_latest", "peak_cane_crushing", "peak_registered_area"],
            )
            self.assertIn("crushing", data["executive_charts"])
            self.assertIn("closing_balance", data["executive_charts"])
            self.assertGreater(len(data["executive_charts"]["crushing"]["points"]), 0)
            self.assertGreater(len(data["executive_charts"]["closing_balance"]["points"]), 0)
            self.assertGreater(data["row_count"], 0)
            self.assertEqual(len(data["rows"]), data["row_count"])

    def test_single_unit_and_division_filter(self):
        res = self.client.post(
            "/api/dashboard/report",
            json={
                "report_type": "cane_review",
                "unit": "SNR",
                "division": "BHAVANI",
                "start_year": 2025,
                "start_month": 1,
                "end_year": 2025,
                "end_month": 6,
            },
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["row_count"], 1)
        self.assertEqual(data["rows"][0]["Division"], "BHAVANI")
        self.assertEqual(data["executive_charts"]["closing_balance"]["source_scope"], "area_abstract")
        self.assertGreater(len(data["executive_charts"]["closing_balance"]["points"]), 0)

    def test_empty_period_returns_zero_rows(self):
        res = self.client.post(
            "/api/dashboard/report",
            json={
                "report_type": "overview",
                "unit": "ALL",
                "division": "ALL",
                "start_year": 2026,
                "start_month": 11,
                "end_year": 2026,
                "end_month": 12,
            },
        )
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["row_count"], 0)
        self.assertEqual(len(body["executive_charts"]["crushing"]["points"]), 0)
        self.assertEqual(len(body["executive_charts"]["closing_balance"]["points"]), 0)

    def test_common_start_and_end_axis_across_units_and_reports(self):
        expected_periods = [
            "2025-11", "2025-12", "2026-01", "2026-02", "2026-03", "2026-04",
            "2026-05", "2026-06", "2026-07", "2026-08", "2026-09", "2026-10",
        ]
        for rtype in ("cane_review", "cane_harvest"):
            for unit in ("SGA", "MOD"):
                res = self.client.post(
                    "/api/dashboard/report",
                    json={
                        "report_type": rtype,
                        "unit": unit,
                        "division": "ALL",
                        "start_year": 2025,
                        "start_month": 11,
                        "end_year": 2026,
                        "end_month": 10,
                    },
                )
                self.assertEqual(res.status_code, 200)
                body = res.json()
                crush_pts = body["executive_charts"]["crushing"]["points"]
                bal_pts = body["executive_charts"]["closing_balance"]["points"]
                self.assertEqual([p["period"] for p in crush_pts], expected_periods)
                self.assertEqual([p["period"] for p in bal_pts], expected_periods)
                self.assertIsNone(crush_pts[-1]["value"])
                self.assertGreater(bal_pts[-1]["value"], 0)
                if rtype == "cane_review":
                    aa_closings = [m["closing"] for m in body["area_abstract"]["months"]]
                    self.assertEqual([p["value"] for p in bal_pts], aa_closings)
                for chart in body["charts"]:
                    self.assertEqual([r["PeriodMonth"] for r in chart["data"]], expected_periods)

        sga_res = self.client.post(
            "/api/dashboard/report",
            json={
                "report_type": "cane_review",
                "unit": "SGA",
                "division": "ALL",
                "start_year": 2025,
                "start_month": 11,
                "end_year": 2026,
                "end_month": 10,
            },
        ).json()
        sga_crush = sga_res["executive_charts"]["crushing"]
        self.assertIsNone(sga_crush["points"][0]["value"])
        self.assertEqual(sga_crush["latest"]["period"], "2026-06")
        self.assertEqual(sga_crush["lowest"]["period"], "2026-06")
        self.assertEqual(sga_crush["peak"]["period"], "2026-03")
        self.assertEqual(sga_res["executive_charts"]["closing_balance"]["latest"]["period"], "2026-10")
        self.assertEqual(
            [p["value"] for p in sga_res["executive_charts"]["closing_balance"]["points"]],
            [m["closing"] for m in sga_res["area_abstract"]["months"]],
        )

    def test_cane_review_area_abstract_and_registration_progress(self):
        self.assertEqual(DASHBOARD_KNOWLEDGE_BASE["name"], "dashboard_knowledge_base")
        retrieval = knowledge_retriever.retrieve_for_question(
            "Show area abstract and registration progress for Anthiyur"
        )
        self.assertTrue(retrieval["matched"])
        self.assertIn("DASHBOARD KNOWLEDGE BASE", retrieval["prompt_context"])

        # Verify unit + division (SNR / ANTHIYUR) exact official calculations & identities
        anthiyur = self.client.post(
            "/api/dashboard/report",
            json={
                "report_type": "cane_review",
                "unit": "SNR",
                "division": "ANTHIYUR",
                "start_year": 2025,
                "start_month": 11,
                "end_year": 2026,
                "end_month": 10,
            },
        )
        self.assertEqual(anthiyur.status_code, 200)
        body = anthiyur.json()

        abstract = body["area_abstract"]
        self.assertEqual(abstract["footnote"], "Note : * Left Over Cane Included")
        self.assertEqual(len(abstract["months"]), 12)
        self.assertEqual(abstract["months"][0]["label"], "Nov-2025")
        self.assertEqual(abstract["months"][-1]["label"], "Oct-2026")
        self.assertEqual([r["key"] for r in abstract["rows"]], [
            "opening",
            "registered_plant",
            "registered_ratoon",
            "plot_over_harvested",
            "closing",
            "calculated",
        ])

        for idx, m in enumerate(abstract["months"]):
            expected_calculated = round(
                m["opening"] + m["registered_plant"] + m["registered_ratoon"] - m["plot_over_harvested"],
                2,
            )
            self.assertAlmostEqual(m["calculated"], expected_calculated, places=2)
            self.assertIn("closing", m)
            self.assertGreater(m["closing"], 0)
            if idx > 0:
                self.assertAlmostEqual(m["opening"], abstract["months"][idx - 1]["closing"], places=2)

        # Verify Table 2: Calculated Table
        self.assertIn("calculated_table", body)
        calc_tbl = body["calculated_table"]
        self.assertIsNotNone(calc_tbl)
        self.assertEqual(len(calc_tbl["months"]), 12)
        self.assertEqual([r["key"] for r in calc_tbl["rows"]], [
            "opening",
            "registered_plant",
            "registered_ratoon",
            "plot_over_harvested",
            "closing",
        ])
        for idx, cm in enumerate(calc_tbl["months"]):
            expected_closing = round(
                cm["opening"] + cm["registered_plant"] + cm["registered_ratoon"] - cm["plot_over_harvested"],
                2,
            )
            self.assertAlmostEqual(cm["closing"], expected_closing, places=2)
            if idx > 0:
                self.assertAlmostEqual(cm["opening"], calc_tbl["months"][idx - 1]["closing"], places=2)

        progress = body["registration_progress"]
        self.assertEqual(progress["fy_label"], "FY 2026-27")
        self.assertEqual([t["key"] for t in progress["tables"]], ["plant", "ratoon", "total"])
        plant_tbl, ratoon_tbl, total_tbl = progress["tables"]
        self.assertEqual(len(plant_tbl["rows"]), 12)
        self.assertEqual(plant_tbl["rows"][0]["label"], "Apr - 2026")
        self.assertEqual(plant_tbl["rows"][-1]["label"], "Mar - 2027")
        self.assertEqual(plant_tbl["total"]["target"], 1205.0)
        self.assertEqual(ratoon_tbl["total"]["target"], 2200.0)
        self.assertEqual(total_tbl["total"]["target"], 3405.0)
        self.assertEqual(plant_tbl["rows"][0]["target"], 85.0)
        self.assertEqual(plant_tbl["rows"][0]["registration"], 95.41)
        self.assertEqual(plant_tbl["rows"][0]["achieved_pct"], 112.0)

        # Verify all units & individual units produce balanced Area Abstract & FY Progress
        for unit in ("ALL", "SNR", "SGA", "MOD"):
            res = self.client.post(
                "/api/dashboard/report",
                json={
                    "report_type": "cane_review",
                    "unit": unit,
                    "division": "ALL",
                    "start_year": 2025,
                    "start_month": 11,
                    "end_year": 2026,
                    "end_month": 10,
                },
            )
            self.assertEqual(res.status_code, 200)
            u_body = res.json()
            u_months = u_body["area_abstract"]["months"]
            self.assertEqual(len(u_months), 12)
            for idx, m in enumerate(u_months):
                self.assertGreater(m["closing"], 0)
                expected_u_calculated = round(
                    m["opening"] + m["registered_plant"] + m["registered_ratoon"] - m["plot_over_harvested"],
                    2,
                )
                self.assertAlmostEqual(m["calculated"], expected_u_calculated, places=2)
                if idx > 0:
                    self.assertAlmostEqual(m["opening"], u_months[idx - 1]["closing"], places=2)
                if m["registered_plant"] == 0 and m["registered_ratoon"] == 0 and m["plot_over_harvested"] == 0:
                    self.assertAlmostEqual(m["closing"], m["opening"], places=2)
            if unit == "SNR":
                sep_m = next(m for m in u_months if m["period"] == "2026-09")
                oct_m = next(m for m in u_months if m["period"] == "2026-10")
                self.assertAlmostEqual(sep_m["closing"], 19353.07, places=2)
                self.assertAlmostEqual(oct_m["opening"], 19353.07, places=2)
                self.assertAlmostEqual(oct_m["closing"], 19353.07, places=2)
            self.assertGreater(u_body["registration_progress"]["tables"][2]["total"]["target"], 0)

    def test_invalid_period_and_report_type_rejected(self):
        bad_period = self.client.post(
            "/api/dashboard/report",
            json={
                "report_type": "overview",
                "unit": "ALL",
                "division": "ALL",
                "start_year": 2025,
                "start_month": 8,
                "end_year": 2025,
                "end_month": 3,
            },
        )
        self.assertEqual(bad_period.status_code, 400)

        bad_type = self.client.post(
            "/api/dashboard/report",
            json={
                "report_type": "invalid_report",
                "unit": "ALL",
                "division": "ALL",
                "start_year": 2025,
                "start_month": 1,
                "end_year": 2025,
                "end_month": 12,
            },
        )
        self.assertEqual(bad_type.status_code, 422)

    def test_cane_harvest_overview_and_registration_tables_all_units(self):
        filters_res = self.client.get("/api/dashboard/filters")
        self.assertEqual(filters_res.status_code, 200)
        divs_by_unit = filters_res.json().get("divisions_by_unit", {})

        for unit_code in ("ALL", "SNR", "SGA", "MOD"):
            res = self.client.post(
                "/api/dashboard/report",
                json={
                    "report_type": "cane_harvest",
                    "unit": unit_code,
                    "division": "ALL",
                    "start_year": 2025,
                    "start_month": 11,
                    "end_year": 2026,
                    "end_month": 10,
                },
            )
            self.assertEqual(res.status_code, 200)
            body = res.json()
            self.assertIn("harvest_kpis", body)
            self.assertIn("harvest_overview", body)
            self.assertIn("registration_overview", body)
            self.assertEqual(
                [k["id"] for k in body["harvest_kpis"]],
                [
                    "harvest_cane_tonnage",
                    "harvest_average_yield",
                    "harvest_crop_life_cycle",
                    "harvest_registered_farmers",
                ],
            )
            for kpi_card in body["harvest_kpis"]:
                self.assertGreater(kpi_card["value"], 0)

            ho = body["harvest_overview"]
            ro = body["registration_overview"]
            self.assertEqual(ho["fy_label"], "2026 - 2027")
            self.assertEqual(ho["as_on_label"], "31-Oct-2026")
            self.assertEqual(len(ho["categorisation_rows"]), 8)
            self.assertEqual(len(ho["harvest_cycle_rows"]), 8)
            self.assertGreater(ho["categorisation_total"]["total"]["count"], 0)
            self.assertGreater(ho["harvest_cycle_total"]["total"]["count"], 0)
            self.assertEqual(
                ho["categorisation_total"]["total"]["extent"],
                ho["harvest_cycle_total"]["total"]["extent"],
            )
            self.assertGreater(ho["yield_by_farmer_type"]["average_yield"]["total"], 0)
            self.assertGreater(ho["crop_life_cycle"]["average_days"]["total"], 0)

            self.assertEqual(len(ro["crop_rows"]), 7)
            self.assertEqual(ro["crop_rows"][-1]["label"], "Total")
            self.assertEqual(ro["variety_rows"][-1]["label"], "Total")
            self.assertEqual(
                ro["crop_rows"][-1]["acre"],
                ro["variety_rows"][-1]["acre"],
            )
            self.assertEqual(len(ro["matrix_sections"]), 6)
            self.assertGreaterEqual(len(ro["notes"]), 3)

            # Check Small + Medium + Large farmer counts match Total
            first_row_vals = ro["matrix_sections"][0]["rows"][0]["values"]
            parse_int = lambda s: int(str(s).replace(",", "").strip())
            self.assertEqual(
                parse_int(first_row_vals["small"])
                + parse_int(first_row_vals["medium"])
                + parse_int(first_row_vals["large"]),
                parse_int(first_row_vals["total"]),
            )

            # Division slice check on first real division
            unit_divs = divs_by_unit.get(unit_code) or []
            if unit_code != "ALL" and unit_divs:
                div_res = self.client.post(
                    "/api/dashboard/report",
                    json={
                        "report_type": "cane_harvest",
                        "unit": unit_code,
                        "division": unit_divs[0],
                        "start_year": 2025,
                        "start_month": 11,
                        "end_year": 2026,
                        "end_month": 10,
                    },
                )
                self.assertEqual(div_res.status_code, 200)
                div_body = div_res.json()
                self.assertLessEqual(
                    div_body["registration_overview"]["crop_rows"][-1]["acre"],
                    ro["crop_rows"][-1]["acre"],
                )

            # Dynamic Start/End period responsiveness check on SNR
            if unit_code == "SNR":
                sub_res = self.client.post(
                    "/api/dashboard/report",
                    json={
                        "report_type": "cane_harvest",
                        "unit": "SNR",
                        "division": "ALL",
                        "start_year": 2026,
                        "start_month": 6,
                        "end_year": 2026,
                        "end_month": 10,
                    },
                )
                self.assertEqual(sub_res.status_code, 200)
                sub_body = sub_res.json()
                self.assertEqual(
                    sub_body["harvest_overview"]["period_label"],
                    "Jun 2026 – Oct 2026",
                )
                self.assertLess(
                    sub_body["harvest_overview"]["categorisation_total"]["total"]["quantity"],
                    ho["categorisation_total"]["total"]["quantity"],
                )
                self.assertLess(
                    sub_body["registration_overview"]["crop_rows"][-1]["acre"],
                    ro["crop_rows"][-1]["acre"],
                )

    def test_cane_harvest_report_knowledge_base(self):
        from knowledge_base import (
            CANE_HARVEST_REPORT_KNOWLEDGE_BASE,
            get_cane_harvest_report_knowledge_context,
            knowledge_retriever,
        )

        self.assertEqual(
            CANE_HARVEST_REPORT_KNOWLEDGE_BASE.get("knowledge_base_name"),
            "cane harvest report",
        )
        ctx = get_cane_harvest_report_knowledge_context()
        self.assertIn("Harvest OverView", ctx)
        self.assertIn("Registration OverView", ctx)

        retrieved = knowledge_retriever.retrieve_for_question(
            "Explain the Cane Harvest Report categorisation and farmer retention formulas"
        )
        self.assertIn(
            "CANE HARVEST REPORT KNOWLEDGE BASE",
            retrieved.get("prompt_context", ""),
        )


if __name__ == "__main__":
    unittest.main()

