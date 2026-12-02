"""
Unit tests for AnswerGenerator Executive Summary relevance, conciseness,
multi-column labeling, weighted ratios, and deterministic behavior.
"""

import sys
import unittest
from pathlib import Path

_BACKEND_DIR = str(Path(__file__).resolve().parent.parent)
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from sql.answer_generator import AnswerGenerator


class UnexpectedQwen:
    def chat(self, **kwargs):
        raise AssertionError("Answer synthesis must remain strictly deterministic (no LLM call).")


class TestAnswerGeneratorExecutiveSummary(unittest.TestCase):
    def setUp(self):
        self.gen = AnswerGenerator(UnexpectedQwen())

    @staticmethod
    def _exec_section(answer: str) -> str:
        assert "**Executive Summary**" in answer
        assert "**Data Summary**" in answer
        return answer.split("**Executive Summary**", 1)[1].split("**Data Summary**", 1)[0].strip()

    def test_supply_channel_concise_and_no_redundant_dump(self):
        res = self.gen.generate_answer(
            question="Give the CANE Supplied for crushing - Registered and Un-registered for the Year ending 2026",
            contextualized_question="Give the cane supplied for crushing by supply channel for season 2026",
            sql="SELECT ...",
            execution_result={
                "success": True,
                "columns": ["SupplyChannel", "TotalCaneSupplied_Tonnes"],
                "rows": [
                    {"SupplyChannel": "REGISTERED", "TotalCaneSupplied_Tonnes": 1497566.21},
                    {"SupplyChannel": "Broker", "TotalCaneSupplied_Tonnes": 320000.00},
                    {"SupplyChannel": "Oth.Mill", "TotalCaneSupplied_Tonnes": 80115.23},
                    {"SupplyChannel": "UNREGISTERED", "TotalCaneSupplied_Tonnes": 626.53},
                ],
                "row_count": 4,
            },
        )
        summary = self._exec_section(res)
        self.assertNotIn("Key Metrics & Totals", res)
        self.assertNotIn("Total Total", summary)
        self.assertNotIn("Record Count", summary)
        self.assertNotIn("Average per", summary)
        self.assertIn("1,898,307.97 Tonnes", summary)
        self.assertIn("REGISTERED", summary)
        self.assertIn("78.89%", summary)

    def test_small_ryot_category_split_compact_and_weighted_yield(self):
        res = self.gen.generate_answer(
            question="Give the split up of in Nos.Small- Medium-Large Ryots - Cane extent and Cane Supplied - with the average Yield.-",
            contextualized_question="Split up of Small, Medium, Large Ryots - NoOfRyots, Cane extent, Cane Supplied and average Yield",
            sql="SELECT ...",
            execution_result={
                "success": True,
                "columns": ["RyotCategory", "NoOfRyots", "CaneExtent_Acres", "CaneSupplied_Tonnes", "AvgYield_TonnesPerAcre"],
                "rows": [
                    {"RyotCategory": "Small (< 2.5 Acres)", "NoOfRyots": 9134, "CaneExtent_Acres": 12488.98, "CaneSupplied_Tonnes": 468315.58, "AvgYield_TonnesPerAcre": 37.50},
                    {"RyotCategory": "Medium (2.5 - 5.0 Acres)", "NoOfRyots": 4307, "CaneExtent_Acres": 14885.68, "CaneSupplied_Tonnes": 531215.55, "AvgYield_TonnesPerAcre": 35.69},
                    {"RyotCategory": "Large (> 5.0 Acres)", "NoOfRyots": 1668, "CaneExtent_Acres": 12560.80, "CaneSupplied_Tonnes": 446179.15, "AvgYield_TonnesPerAcre": 35.52},
                ],
                "row_count": 3,
            },
        )
        summary = self._exec_section(res)
        lines = [l for l in summary.splitlines() if l.strip()]
        self.assertLessEqual(len(lines), 3)
        self.assertIn("15,109 Ryots", summary)
        self.assertIn("39,935.46 Acres", summary)
        self.assertIn("1,445,710.28 Tonnes", summary)
        # Weighted overall yield: 1445710.28 / 39935.46 = 36.20 (not unweighted 36.24)
        self.assertIn("36.20 Tonnes/Acre", summary)
        self.assertNotIn("36.24", summary)

    def test_sort_helper_columns_excluded_from_summary_and_totals(self):
        res = self.gen.generate_answer(
            question="Get me the age of CANE - slabs in the Balance area of cane ,for the day.",
            contextualized_question="Age slabs in standing balance area for the day",
            sql="SELECT ...",
            execution_result={
                "success": True,
                "columns": ["AgeSlab", "SlabOrder", "BalanceArea_Acres"],
                "rows": [
                    {"AgeSlab": "< 300 Days (<10 Mo)", "SlabOrder": 1, "BalanceArea_Acres": 30032.30},
                    {"AgeSlab": "300 - 360 Days (10-12 Mo)", "SlabOrder": 2, "BalanceArea_Acres": 5551.41},
                    {"AgeSlab": "> 360 Days (>12 Mo)", "SlabOrder": 3, "BalanceArea_Acres": 1495.37},
                ],
                "row_count": 3,
            },
        )
        summary = self._exec_section(res)
        self.assertNotIn("Slab Order", res)
        self.assertNotIn("6.00", res)
        self.assertIn("37,079.08 Acres", summary)
        self.assertIn("< 300 Days (<10 Mo)", summary)
        self.assertIn("81.00%", summary)

    def test_single_row_multi_column_filters_to_asked_metric(self):
        res = self.gen.generate_answer(
            question="Get me a figure of the current season , in numbers fields facilitating / prefered -Mechanised harvesting",
            contextualized_question="Number of fields facilitating mechanized harvesting in current season 2026",
            sql="SELECT ...",
            execution_result={
                "success": True,
                "columns": ["Season", "MechanizedEligibleFields", "TotalExtent_Acres", "TotalCaneSupplied_Tonnes", "AvgYield_TonnesPerAcre"],
                "rows": [
                    {
                        "Season": 2026,
                        "MechanizedEligibleFields": 5542,
                        "TotalExtent_Acres": 9190.99,
                        "TotalCaneSupplied_Tonnes": 247562.33,
                        "AvgYield_TonnesPerAcre": 26.94,
                    }
                ],
                "row_count": 1,
            },
        )
        summary = self._exec_section(res)
        self.assertNotIn("1 records", summary)
        self.assertNotIn("Record Count", summary)
        self.assertIn("2026", summary)
        self.assertIn("5,542 Fields", summary)
        # Unasked metrics should NOT clutter the Executive Summary
        self.assertNotIn("9,190.99", summary)
        self.assertNotIn("247,562.33", summary)
        # Full table still preserves every SQL column
        table_section = res.split("**Data Summary**", 1)[1]
        self.assertIn("9,190.99", table_section)
        self.assertIn("247,562.33", table_section)

    def test_single_row_text_only_company_overview(self):
        res = self.gen.generate_answer(
            question="tell me about sakthi sugars",
            contextualized_question="tell me about sakthi sugars",
            sql="SELECT ...",
            execution_result={
                "success": True,
                "columns": ["CompanyName", "BusinessDomain", "OperationalUnits", "Location", "CoreFocus"],
                "rows": [
                    {
                        "CompanyName": "Sakthi Sugars",
                        "BusinessDomain": "Sugarcane Processing",
                        "OperationalUnits": "SNR, SGA, MOD",
                        "Location": "Tamil Nadu, India",
                        "CoreFocus": "Cane Crushing & Sugar Production",
                    }
                ],
                "row_count": 1,
            },
        )
        summary = self._exec_section(res)
        self.assertNotIn("1 records", summary)
        self.assertNotIn("0.00", summary)
        self.assertIn("Sakthi Sugars", summary)
        self.assertIn("SNR, SGA, MOD", summary)
        self.assertIn("Tamil Nadu, India", summary)
        self.assertIn("Cane Crushing & Sugar Production", summary)

    def test_two_season_comparison_does_not_sum_years(self):
        res = self.gen.generate_answer(
            question="Compare cane crushing with previous season",
            contextualized_question="Compare cane crushing between 2024 and 2025 seasons",
            sql="SELECT ...",
            execution_result={
                "success": True,
                "columns": ["Season", "TotalCaneCrushed_Tonnes"],
                "rows": [
                    {"Season": 2025, "TotalCaneCrushed_Tonnes": 1898307.97},
                    {"Season": 2024, "TotalCaneCrushed_Tonnes": 1563733.06},
                ],
                "row_count": 2,
            },
        )
        summary = self._exec_section(res)
        self.assertNotIn("3,462,041.03", summary)
        self.assertNotIn("Average per Season", summary)
        self.assertIn("1,898,307.97 Tonnes", summary)
        self.assertIn("1,563,733.06 Tonnes", summary)
        self.assertIn("+334,574.91 Tonnes", summary)
        self.assertIn("+21.40%", summary)

    def test_divisionwise_crushing_ignores_unasked_columns_and_notes_ur_division(self):
        rows = [
            {"Division": "UR - DIVISION", "NoOfFarmers": 0, "NoOfPlots": 900, "TotalExtent_Acres": 1200.0, "TotalCaneCrushed_Tonnes": 132944.24},
            {"Division": "ANTHIYUR", "NoOfFarmers": 1107, "NoOfPlots": 1950, "TotalExtent_Acres": 2435.44, "TotalCaneCrushed_Tonnes": 120500.00},
            {"Division": "SAKTHINAGAR", "NoOfFarmers": 980, "NoOfPlots": 2109, "TotalExtent_Acres": 2200.10, "TotalCaneCrushed_Tonnes": 115000.00},
            {"Division": "BHAVANI", "NoOfFarmers": 850, "NoOfPlots": 1600, "TotalExtent_Acres": 1900.00, "TotalCaneCrushed_Tonnes": 95000.00},
            {"Division": "AMMAPET", "NoOfFarmers": 780, "NoOfPlots": 1500, "TotalExtent_Acres": 1800.00, "TotalCaneCrushed_Tonnes": 88000.00},
            {"Division": "MILL SITE", "NoOfFarmers": 700, "NoOfPlots": 1400, "TotalExtent_Acres": 1700.00, "TotalCaneCrushed_Tonnes": 82000.00},
            {"Division": "CHITTAR", "NoOfFarmers": 620, "NoOfPlots": 1200, "TotalExtent_Acres": 1500.00, "TotalCaneCrushed_Tonnes": 71000.00},
            {"Division": "ATHANI", "NoOfFarmers": 510, "NoOfPlots": 1100, "TotalExtent_Acres": 1300.00, "TotalCaneCrushed_Tonnes": 64000.00},
            {"Division": "KAVINDAPADI", "NoOfFarmers": 430, "NoOfPlots": 950, "TotalExtent_Acres": 1100.00, "TotalCaneCrushed_Tonnes": 54000.00},
            {"Division": "PUDUVAYAL", "NoOfFarmers": 105, "NoOfPlots": 216, "TotalExtent_Acres": 263.65, "TotalCaneCrushed_Tonnes": 12000.00},
        ]
        res = self.gen.generate_answer(
            question="divisionwise cane crushed",
            contextualized_question="Show divisionwise cane crushed",
            sql="SELECT ...",
            execution_result={
                "success": True,
                "columns": ["Division", "NoOfFarmers", "NoOfPlots", "TotalExtent_Acres", "TotalCaneCrushed_Tonnes"],
                "rows": rows,
                "row_count": len(rows),
            },
        )
        summary = self._exec_section(res)
        self.assertIn("UR - DIVISION", summary)
        self.assertIn("unregistered / broker supply", summary)
        self.assertIn("ANTHIYUR", summary)
        self.assertNotIn("No. of Farmers", summary)
        self.assertNotIn("No. of Plots", summary)
        self.assertNotIn("Total Extent", summary)

    def test_monthly_crushing_combines_month_and_season_labels(self):
        rows = [
            {"Season": 2023, "MonthNo": 1, "MonthName": "January", "TotalCaneCrushed_Tonnes": 180000.0},
            {"Season": 2023, "MonthNo": 2, "MonthName": "February", "TotalCaneCrushed_Tonnes": 210000.0},
            {"Season": 2023, "MonthNo": 3, "MonthName": "March", "TotalCaneCrushed_Tonnes": 299179.92},
            {"Season": 2024, "MonthNo": 1, "MonthName": "January", "TotalCaneCrushed_Tonnes": 170000.0},
            {"Season": 2024, "MonthNo": 2, "MonthName": "February", "TotalCaneCrushed_Tonnes": 190000.0},
            {"Season": 2024, "MonthNo": 3, "MonthName": "March", "TotalCaneCrushed_Tonnes": 220000.0},
            {"Season": 2025, "MonthNo": 4, "MonthName": "April", "TotalCaneCrushed_Tonnes": 51702.86},
        ]
        res = self.gen.generate_answer(
            question="monthwise cane crushed",
            contextualized_question="Show monthwise cane crushed across seasons",
            sql="SELECT ...",
            execution_result={
                "success": True,
                "columns": ["Season", "MonthNo", "MonthName", "TotalCaneCrushed_Tonnes"],
                "rows": rows,
                "row_count": len(rows),
            },
        )
        summary = self._exec_section(res)
        self.assertNotIn("Month No", res)
        self.assertIn("March 2023", summary)
        self.assertNotIn("[2023, 2023", summary)

    def test_factorywise_average_yield_concise_weighted(self):
        res = self.gen.generate_answer(
            question="factorywise average yield",
            contextualized_question="Show factorywise average yield across all 3 units",
            sql="SELECT ...",
            execution_result={
                "success": True,
                "columns": ["UnitCode", "CaneSupplied_Tonnes", "Extent_Acres", "AvgYield_TonnesPerAcre"],
                "rows": [
                    {"UnitCode": "SNR", "CaneSupplied_Tonnes": 2483144.06, "Extent_Acres": 63241.99, "AvgYield_TonnesPerAcre": 39.26},
                    {"UnitCode": "MOD", "CaneSupplied_Tonnes": 810589.88, "Extent_Acres": 23258.87, "AvgYield_TonnesPerAcre": 34.85},
                    {"UnitCode": "SGA", "CaneSupplied_Tonnes": 774797.76, "Extent_Acres": 30561.76, "AvgYield_TonnesPerAcre": 25.35},
                ],
                "row_count": 3,
            },
        )
        summary = self._exec_section(res)
        lines = [l for l in summary.splitlines() if l.strip()]
        self.assertEqual(len(lines), 1)
        self.assertIn("34.76 Tonnes/Acre", summary)
        self.assertIn("SNR", summary)
        self.assertIn("SGA", summary)

    def test_correlation_without_yield_excludes_yield_and_uses_weighted_pct(self):
        rows = [
            {"PlantSpacing": "4.5 FEET", "MechanizedPlots": 5339, "ManualPlots": 5000, "TotalPlots": 10339, "MechanizedPercentage": 51.64, "AvgYield_Mechanized": 30.1, "AvgYield_Manual": 35.0},
            {"PlantSpacing": "4 FEET", "MechanizedPlots": 404, "ManualPlots": 12481, "TotalPlots": 12885, "MechanizedPercentage": 3.14, "AvgYield_Mechanized": 28.0, "AvgYield_Manual": 36.0},
            {"PlantSpacing": "3 FEET", "MechanizedPlots": 50, "ManualPlots": 4800, "TotalPlots": 4850, "MechanizedPercentage": 1.03, "AvgYield_Mechanized": 38.56, "AvgYield_Manual": 34.2},
            {"PlantSpacing": "5 FEET", "MechanizedPlots": 378, "ManualPlots": 29, "TotalPlots": 407, "MechanizedPercentage": 92.87, "AvgYield_Mechanized": 27.5, "AvgYield_Manual": 31.0},
            {"PlantSpacing": "PIT", "MechanizedPlots": 6, "ManualPlots": 2, "TotalPlots": 8, "MechanizedPercentage": 75.00, "AvgYield_Mechanized": 19.92, "AvgYield_Manual": 19.62},
        ]
        res_no_yield = self.gen.generate_answer(
            question="corelational between mechanical harvesting and space of planting",
            contextualized_question="Correlation between mechanical harvesting and plant spacing",
            sql="SELECT ...",
            execution_result={
                "success": True,
                "columns": ["PlantSpacing", "MechanizedPlots", "ManualPlots", "TotalPlots", "MechanizedPercentage", "AvgYield_Mechanized", "AvgYield_Manual"],
                "rows": rows,
                "row_count": len(rows),
            },
        )
        summary_no_yield = self._exec_section(res_no_yield)
        self.assertIn("6,177 Plots", summary_no_yield)
        self.assertIn("21.68%", summary_no_yield)
        self.assertNotIn("45.58", summary_no_yield)
        self.assertNotIn("Yield", summary_no_yield)

        # When yield IS explicitly asked, yield should be included
        res_with_yield = self.gen.generate_answer(
            question="mechanical harvesting , space of planting and yield corelation",
            contextualized_question="Correlation between mechanical harvesting, plant spacing, and yield",
            sql="SELECT ...",
            execution_result={
                "success": True,
                "columns": ["PlantSpacing", "MechanizedPlots", "ManualPlots", "TotalPlots", "MechanizedPercentage", "AvgYield_Mechanized", "AvgYield_Manual"],
                "rows": rows,
                "row_count": len(rows),
            },
        )
        summary_with_yield = self._exec_section(res_with_yield)
        self.assertIn("Yield", summary_with_yield)

    def test_compound_detailed_breakdown_concise_and_no_repeated_parent_labels(self):
        rows = [
            {"Unit": "SNR", "Division": "AMMAPET", "TotalTargetExtent_Acres": 2000.0, "RegisteredExtent_Acres": 2150.0, "TargetGap_Acres": 150.0, "TargetAchievement_Pct": 107.50, "SurveyedExtent_Acres": 2000.0, "TotalCrushed_Qty_Tonnes": 90000.0, "AvgYield_TonnesPerAcre": 45.00, "StandingBalanceArea_Acres": 40.0, "MechanizedHarvestExtent_Acres": 300.0},
            {"Unit": "SNR", "Division": "BHAVANI", "TotalTargetExtent_Acres": 3000.0, "RegisteredExtent_Acres": 2700.0, "TargetGap_Acres": -300.0, "TargetAchievement_Pct": 90.00, "SurveyedExtent_Acres": 2500.0, "TotalCrushed_Qty_Tonnes": 115800.0, "AvgYield_TonnesPerAcre": 46.32, "StandingBalanceArea_Acres": 119.07, "MechanizedHarvestExtent_Acres": 400.0},
            {"Unit": "SGA", "Division": "MANAMADURAI", "TotalTargetExtent_Acres": 3100.0, "RegisteredExtent_Acres": 2440.73, "TargetGap_Acres": -659.27, "TargetAchievement_Pct": 78.73, "SurveyedExtent_Acres": 2200.0, "TotalCrushed_Qty_Tonnes": 40194.0, "AvgYield_TonnesPerAcre": 18.27, "StandingBalanceArea_Acres": 15.0, "MechanizedHarvestExtent_Acres": 50.0},
            {"Unit": "MOD", "Division": "MODAKURICHI", "TotalTargetExtent_Acres": 1800.0, "RegisteredExtent_Acres": 1750.0, "TargetGap_Acres": -50.0, "TargetAchievement_Pct": 97.22, "SurveyedExtent_Acres": 1600.0, "TotalCrushed_Qty_Tonnes": 56000.0, "AvgYield_TonnesPerAcre": 35.00, "StandingBalanceArea_Acres": 25.0, "MechanizedHarvestExtent_Acres": 100.0},
        ]
        res = self.gen.generate_answer(
            question="Give a detailed breakdown for season 2025–26 covering target gap, yield drivers, and standing balance area.",
            contextualized_question="Give a detailed breakdown for season 2025–26 covering target gap, yield drivers, and standing balance area.",
            sql="SELECT ...",
            execution_result={
                "success": True,
                "columns": list(rows[0].keys()),
                "rows": rows,
                "row_count": len(rows),
            },
        )
        summary = self._exec_section(res)
        lines = [l for l in summary.splitlines() if l.strip()]
        # 3 focused theme bullets instead of 40-line dump
        self.assertEqual(len(lines), 3)
        self.assertIn("Target & Gap", summary)
        self.assertIn("Crushing & Yield", summary)
        self.assertIn("Standing Balance Area", summary)
        # Multi-dim labels identify the division, never just [SNR, SNR, SNR]
        self.assertIn("SGA — MANAMADURAI", summary)
        self.assertIn("SNR — BHAVANI", summary)
        # Unasked metric excluded from Executive Summary
        self.assertNotIn("Mechanized Harvest", summary)
        self.assertNotIn("0.00% of total", summary)

    def test_entity_listing_query_concise(self):
        rows = [
            {"RyotM_UID": f"20810004789{i}", "RyotName": f"Farmer {i}", "TotalFarmSize_Acres": round(1.55 + i * 0.1, 2)}
            for i in range(10)
        ]
        res = self.gen.generate_answer(
            question="list the small farmers registered in unit 2 along with their farm size",
            contextualized_question="List small farmers registered in Unit 2 (SGA) with farm size",
            sql="SELECT ...",
            execution_result={
                "success": True,
                "columns": ["RyotM_UID", "RyotName", "TotalFarmSize_Acres"],
                "rows": rows,
                "row_count": 10,
                "truncated": True,
            },
        )
        summary = self._exec_section(res)
        self.assertIn("at least 10", summary)
        self.assertIn("1.55", summary)
        self.assertIn("2.45 Acres", summary)
        self.assertNotIn("Top 5 Combined", summary)
        self.assertNotIn("Highest Ryot", summary)

    def test_distance_metric_preserves_decimals_and_deduplicates_components(self):
        rows = [
            {"Division": f"DIV-{i}", "AvgPlotDistance_Km": 30.0 + i, "AvgAdditionalDistance_Km": 0.5, "AvgTotalDistance_Km": 30.5 + i, "TotalCaneCrushed_Tonnes": 10000.0 * (i + 1)}
            for i in range(8)
        ]
        res = self.gen.generate_answer(
            question="distance wise cane crushed",
            contextualized_question="Distance wise cane crushed by division",
            sql="SELECT ...",
            execution_result={
                "success": True,
                "columns": ["Division", "AvgPlotDistance_Km", "AvgAdditionalDistance_Km", "AvgTotalDistance_Km", "TotalCaneCrushed_Tonnes"],
                "rows": rows,
                "row_count": len(rows),
            },
        )
        summary = self._exec_section(res)
        self.assertIn("Avg Total Distance", summary)
        self.assertIn("km", summary)
        self.assertNotIn("Avg Plot Distance", summary)
        self.assertNotIn("Avg Additional Distance", summary)
        # Ensure AvgPlotDistance_Km in table also has 2 decimals (30.00, not integer 30)
        self.assertIn("30.00", res)


if __name__ == "__main__":
    unittest.main()
