"""
Unit tests for the visualization selector and JSON serialization.
"""

from datetime import date, datetime
from decimal import Decimal
import sys
import unittest
from pathlib import Path

_BACKEND_DIR = str(Path(__file__).resolve().parent.parent)
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from visualization.chart_selector import ChartSelector, sanitize_data_for_json, select_visualization


class TestVisualizationSelector(unittest.TestCase):

    def setUp(self):
        self.selector = ChartSelector()

    def test_sanitize_data_for_json(self):
        raw_data = [
            {
                "unit": "SNR",
                "crushed": Decimal("125000.50"),
                "integer_val": Decimal("100.00"),
                "date": datetime(2025, 6, 1, 10, 30),
                "reg_date": date(2025, 6, 1),
                "is_null": None,
            }
        ]
        sanitized = sanitize_data_for_json(raw_data)
        self.assertEqual(sanitized[0]["unit"], "SNR")
        self.assertEqual(sanitized[0]["crushed"], 125000.50)
        self.assertEqual(sanitized[0]["integer_val"], 100)
        self.assertEqual(sanitized[0]["date"], "2025-06-01T10:30:00")
        self.assertEqual(sanitized[0]["reg_date"], "2025-06-01")
        self.assertIsNone(sanitized[0]["is_null"])

    def test_kpi_card_selection(self):
        # 1 row, 1 aggregate numeric metric
        rows = [{"TotalCrushedTonnes": Decimal("354000.00")}]
        cols = ["TotalCrushedTonnes"]
        viz = self.selector.select(
            question="What is the total cane crushed?",
            sql="SELECT SUM(NetWeight) AS TotalCrushedTonnes FROM dbo.mis_cms_weighment",
            rows=rows,
            columns=cols,
        )
        self.assertIsNotNone(viz)
        self.assertEqual(viz["type"], "kpi")
        self.assertEqual(len(viz["metrics"]), 1)
        self.assertEqual(viz["metrics"][0]["unit"], "Tonnes")

    def test_bar_chart_selection(self):
        # Division-wise crushing
        rows = [
            {"division": "Appakudal", "TotalCrushedTonnes": Decimal("120000")},
            {"division": "Bhavani", "TotalCrushedTonnes": Decimal("95000")},
            {"division": "Sathyamangalam", "TotalCrushedTonnes": Decimal("110000")},
        ]
        cols = ["division", "TotalCrushedTonnes"]
        viz = self.selector.select(
            question="Show division-wise cane crushing",
            sql="SELECT division, SUM(NetWeight) AS TotalCrushedTonnes FROM dbo.mis_cms_weighment GROUP BY division",
            rows=rows,
            columns=cols,
        )
        self.assertIsNotNone(viz)
        self.assertEqual(viz["type"], "bar")
        self.assertEqual(viz["xKey"], "division")
        self.assertEqual(viz["yKey"], "TotalCrushedTonnes")
        self.assertEqual(viz["unit"], "Tonnes")

    def test_grouped_bar_selection_season_unit(self):
        # Unit + Season crushing
        rows = [
            {"unit": "SNR", "season": "2024", "crushing_quantity": Decimal("120000")},
            {"unit": "SNR", "season": "2025", "crushing_quantity": Decimal("135000")},
            {"unit": "SGA", "season": "2024", "crushing_quantity": Decimal("80000")},
            {"unit": "SGA", "season": "2025", "crushing_quantity": Decimal("90000")},
            {"unit": "MOD", "season": "2024", "crushing_quantity": Decimal("75000")},
            {"unit": "MOD", "season": "2025", "crushing_quantity": Decimal("82000")},
        ]
        cols = ["unit", "season", "crushing_quantity"]
        viz = self.selector.select(
            question="Compare the crushing quantity of Unit 1, Unit 2 and Unit 4 for the current season and previous season",
            sql="SELECT Location_cd AS unit, season, SUM(NetWeight) AS crushing_quantity FROM dbo.mis_cms_weighment GROUP BY Location_cd, season",
            rows=rows,
            columns=cols,
        )
        self.assertIsNotNone(viz)
        self.assertEqual(viz["type"], "grouped_bar")
        self.assertEqual(viz["unit"], "Tonnes")

    def test_line_chart_monthly_trend(self):
        # Monthly crushing trend
        rows = [
            {"MonthName": "January", "TotalCrushedTonnes": Decimal("45000")},
            {"MonthName": "February", "TotalCrushedTonnes": Decimal("52000")},
            {"MonthName": "March", "TotalCrushedTonnes": Decimal("48000")},
        ]
        cols = ["MonthName", "TotalCrushedTonnes"]
        viz = self.selector.select(
            question="Monthly crushing trends in 2025",
            sql="SELECT DATENAME(month, WeighmentDate) AS MonthName, SUM(NetWeight) AS TotalCrushedTonnes FROM dbo.mis_cms_weighment GROUP BY MONTH(WeighmentDate), DATENAME(month, WeighmentDate)",
            rows=rows,
            columns=cols,
        )
        self.assertIsNotNone(viz)
        self.assertEqual(viz["type"], "line")
        self.assertEqual(viz["xKey"], "MonthName")
        self.assertEqual(viz["yKey"], "TotalCrushedTonnes")

    def test_doughnut_variety_distribution(self):
        # Variety-wise share
        rows = [
            {"variety": "Co 86032", "crushed_qty": Decimal("80000")},
            {"variety": "Co 0212", "crushed_qty": Decimal("30000")},
            {"variety": "Co 11015", "crushed_qty": Decimal("15000")},
        ]
        cols = ["variety", "crushed_qty"]
        viz = self.selector.select(
            question="Variety-wise supply share breakdown",
            sql="SELECT variety, SUM(NetWeight) AS crushed_qty FROM dbo.mis_cms_weighment GROUP BY variety",
            rows=rows,
            columns=cols,
        )
        self.assertIsNotNone(viz)
        self.assertEqual(viz["type"], "doughnut")
        self.assertEqual(viz["nameKey"], "variety")
        self.assertEqual(viz["valueKey"], "crushed_qty")

    def test_target_gauge(self):
        # Target vs Achievement single row
        rows = [{"ActualCrushed": Decimal("95000"), "TargetCrushed": Decimal("100000")}]
        cols = ["ActualCrushed", "TargetCrushed"]
        viz = self.selector.select(
            question="Target achievement for Unit 1",
            sql="SELECT 95000 AS ActualCrushed, 100000 AS TargetCrushed",
            rows=rows,
            columns=cols,
        )
        self.assertIsNotNone(viz)
        self.assertEqual(viz["type"], "gauge")
        self.assertEqual(viz["achievementPercent"], 95.0)

    def test_stacked_bar_plant_vs_ratoon(self):
        # Plant vs Ratoon breakdown
        rows = [
            {"division": "Appakudal", "Plant_extent": Decimal("1200"), "Ratoon_extent": Decimal("1800")},
            {"division": "Bhavani", "Plant_extent": Decimal("900"), "Ratoon_extent": Decimal("1400")},
            {"division": "Sathyamangalam", "Plant_extent": Decimal("1500"), "Ratoon_extent": Decimal("2200")},
        ]
        cols = ["division", "Plant_extent", "Ratoon_extent"]
        viz = self.selector.select(
            question="Plant vs ratoon extent breakdown by division",
            sql="SELECT division, SUM(Plant_extent) AS Plant_extent, SUM(Ratoon_extent) AS Ratoon_extent FROM dbo.MIS_CMS_Registration GROUP BY division",
            rows=rows,
            columns=cols,
        )
        self.assertIsNotNone(viz)
        self.assertEqual(viz["type"], "stacked_bar")
        self.assertEqual(viz["unit"], "Acres")

    def test_heatmap_monthly_rainfall(self):
        # Month x Year rainfall matrix
        rows = [
            {"RainfallYear": 2024, "Monname": "Jan", "TotalRainfallCms": Decimal("4.2")},
            {"RainfallYear": 2024, "Monname": "Feb", "TotalRainfallCms": Decimal("2.1")},
            {"RainfallYear": 2024, "Monname": "Mar", "TotalRainfallCms": Decimal("6.5")},
            {"RainfallYear": 2024, "Monname": "Apr", "TotalRainfallCms": Decimal("8.0")},
            {"RainfallYear": 2024, "Monname": "May", "TotalRainfallCms": Decimal("12.4")},
            {"RainfallYear": 2024, "Monname": "Jun", "TotalRainfallCms": Decimal("15.1")},
            {"RainfallYear": 2024, "Monname": "Jul", "TotalRainfallCms": Decimal("18.3")},
            {"RainfallYear": 2024, "Monname": "Aug", "TotalRainfallCms": Decimal("14.0")},
            {"RainfallYear": 2024, "Monname": "Sep", "TotalRainfallCms": Decimal("9.5")},
            {"RainfallYear": 2024, "Monname": "Oct", "TotalRainfallCms": Decimal("22.0")},
            {"RainfallYear": 2024, "Monname": "Nov", "TotalRainfallCms": Decimal("28.4")},
            {"RainfallYear": 2024, "Monname": "Dec", "TotalRainfallCms": Decimal("5.1")},
        ]
        cols = ["RainfallYear", "Monname", "TotalRainfallCms"]
        viz = self.selector.select(
            question="Show month-wise rainfall heatmap for 2024",
            sql="SELECT YEAR(DocumentDate) AS RainfallYear, DATENAME(month, DocumentDate) AS Monname, SUM(Rainfallcms) AS TotalRainfallCms FROM dbo.MIS_Rainfall_data GROUP BY YEAR(DocumentDate), MONTH(DocumentDate), DATENAME(month, DocumentDate)",
            rows=rows,
            columns=cols,
        )
        self.assertIsNotNone(viz)
        self.assertEqual(viz["type"], "heatmap")
        self.assertEqual(viz["unit"], "cms")

    def test_horizontal_bar_ranking(self):
        # Top 10 Varieties
        rows = [
            {"variety": f"Variety {i}", "crushed": Decimal(f"{100000 - i * 5000}")}
            for i in range(10)
        ]
        cols = ["variety", "crushed"]
        viz = self.selector.select(
            question="Top 10 cane varieties by crushing quantity",
            sql="SELECT TOP 10 variety, SUM(NetWeight) AS crushed FROM dbo.mis_cms_weighment GROUP BY variety ORDER BY crushed DESC",
            rows=rows,
            columns=cols,
        )
        self.assertIsNotNone(viz)
        self.assertEqual(viz["type"], "horizontal_bar")
        self.assertEqual(viz["unit"], "Tonnes")

    def test_empty_rows(self):
        viz = self.selector.select(
            question="What is total crushing?",
            sql="SELECT SUM(NetWeight) FROM dbo.mis_cms_weighment WHERE 1=0",
            rows=[],
            columns=[],
        )
        self.assertIsNone(viz)


class TestQuestionChartMatching(unittest.TestCase):

    def setUp(self):
        self.selector = ChartSelector()

    def test_line_chart_when_user_asks_for_trend(self):
        rows = [
            {"season": 2022, "crushed": Decimal("1400000")},
            {"season": 2023, "crushed": Decimal("1650000")},
            {"season": 2024, "crushed": Decimal("1580000")},
            {"season": 2025, "crushed": Decimal("1890000")},
        ]
        viz = self.selector.select(
            question="Show cane crushing trend over the past seasons",
            sql="SELECT season, SUM(NetWeight) FROM weighment GROUP BY season",
            rows=rows,
            columns=["season", "crushed"],
        )
        self.assertIsNotNone(viz)
        self.assertEqual(viz["type"], "line")
        self.assertEqual(viz["unit"], "Tonnes")

    def test_multi_line_when_user_asks_for_trend_across_units(self):
        rows = [
            {"season": 2023, "unit": "SNR", "crushed": Decimal("800000")},
            {"season": 2024, "unit": "SNR", "crushed": Decimal("850000")},
            {"season": 2025, "unit": "SNR", "crushed": Decimal("900000")},
            {"season": 2023, "unit": "SGA", "crushed": Decimal("400000")},
            {"season": 2024, "unit": "SGA", "crushed": Decimal("420000")},
            {"season": 2025, "unit": "SGA", "crushed": Decimal("450000")},
        ]
        viz = self.selector.select(
            question="Show crushing trend of units over the years",
            sql="SELECT season, unit, SUM(NetWeight) FROM weighment GROUP BY season, unit",
            rows=rows,
            columns=["season", "unit", "crushed"],
        )
        self.assertIsNotNone(viz)
        self.assertEqual(viz["type"], "multi_line")

    def test_doughnut_when_user_asks_for_distribution(self):
        rows = [
            {"variety": "Co 86032", "crushed": Decimal("120000")},
            {"variety": "Co 0212", "crushed": Decimal("85000")},
            {"variety": "Co 11015", "crushed": Decimal("45000")},
            {"variety": "Co 06030", "crushed": Decimal("30000")},
            {"variety": "Co 92005", "crushed": Decimal("20000")},
        ]
        viz = self.selector.select(
            question="What is the variety-wise cane distribution?",
            sql="SELECT variety, SUM(NetWeight) FROM weighment GROUP BY variety",
            rows=rows,
            columns=["variety", "crushed"],
        )
        self.assertIsNotNone(viz)
        self.assertEqual(viz["type"], "doughnut")
        self.assertEqual(viz["nameKey"], "variety")

    def test_pie_when_user_explicitly_requests_pie_chart(self):
        rows = [
            {"unit": "Sakthinagar", "crushed": Decimal("950000")},
            {"unit": "Sivaganga", "crushed": Decimal("520000")},
            {"unit": "Modakurichi", "crushed": Decimal("410000")},
        ]
        viz = self.selector.select(
            question="Can you give me a pie chart of cane crushing across factory units?",
            sql="SELECT unit, SUM(NetWeight) FROM weighment GROUP BY unit",
            rows=rows,
            columns=["unit", "crushed"],
        )
        self.assertIsNotNone(viz)
        self.assertEqual(viz["type"], "doughnut")

    def test_ranking_when_user_asks_for_top_divisions(self):
        rows = [
            {"division": f"Division {i}", "crushed": Decimal(f"{200000 - i * 15000}")}
            for i in range(5)
        ]
        viz = self.selector.select(
            question="Rank the top 5 divisions by cane crushing",
            sql="SELECT TOP 5 division, SUM(NetWeight) FROM weighment GROUP BY division ORDER BY crushed DESC",
            rows=rows,
            columns=["division", "crushed"],
        )
        self.assertIsNotNone(viz)
        self.assertEqual(viz["type"], "horizontal_bar")
        self.assertEqual(viz["xKey"], "division")
        self.assertEqual(viz["yKey"], "crushed")

    def test_kpi_for_single_entity_crushing(self):
        rows = [{"division": "AMMAPET", "TotalCrushed_Tonnes": Decimal("45280.50")}]
        viz = self.selector.select(
            question="What is the total cane crushing for division AMMAPET?",
            sql="SELECT division, SUM(NetWeight) AS TotalCrushed_Tonnes FROM weighment WHERE division = 'AMMAPET' GROUP BY division",
            rows=rows,
            columns=["division", "TotalCrushed_Tonnes"],
        )
        self.assertIsNotNone(viz)
        self.assertEqual(viz["type"], "kpi")
        self.assertEqual(viz["entity"], "AMMAPET")
        self.assertEqual(len(viz["metrics"]), 1)
        self.assertEqual(viz["metrics"][0]["value"], 45280.50)
        self.assertEqual(viz["metrics"][0]["unit"], "Tonnes")

    def test_stacked_bar_for_plant_vs_ratoon_composition(self):
        rows = [
            {"division": "Bhavani", "Plant_Extent": Decimal("1400"), "Ratoon_Extent": Decimal("2100")},
            {"division": "Anthiyur", "Plant_Extent": Decimal("1100"), "Ratoon_Extent": Decimal("1800")},
        ]
        viz = self.selector.select(
            question="Compare plant vs ratoon extent breakdown across divisions",
            sql="SELECT division, SUM(Plant_Extent), SUM(Ratoon_Extent) FROM reg GROUP BY division",
            rows=rows,
            columns=["division", "Plant_Extent", "Ratoon_Extent"],
        )
        self.assertIsNotNone(viz)
        self.assertEqual(viz["type"], "stacked_bar")
        self.assertEqual(viz["unit"], "Acres")

    def test_bar_chart_when_user_explicitly_asks_for_bar_chart(self):
        rows = [
            {"unit": "Sakthinagar", "crushed": Decimal("950000")},
            {"unit": "Sivaganga", "crushed": Decimal("520000")},
            {"unit": "Modakurichi", "crushed": Decimal("410000")},
        ]
        viz = self.selector.select(
            question="Show a bar chart of cane crushing across factory units",
            sql="SELECT unit, SUM(NetWeight) FROM weighment GROUP BY unit",
            rows=rows,
            columns=["unit", "crushed"],
        )
        self.assertIsNotNone(viz)
        self.assertEqual(viz["type"], "bar")


if __name__ == "__main__":
    unittest.main()
