"""
Dashboard Report Service for Sakthi Sugars AI Portal.
Provides dynamic database-driven filter metadata and parameterized SQL Server
report generation for Overview, Cane Review Report, and Cane Harvest Report.
"""

from datetime import date, timedelta
import logging
import math
import statistics
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from business.filter_service import FilterResolutionService
from knowledge_base.cane_harvest_report_kb import CANE_HARVEST_REPORT_KNOWLEDGE_BASE
from knowledge_base.dashboard_knowledge_base import DASHBOARD_KNOWLEDGE_BASE
from visualization.chart_selector import sanitize_data_for_json

logger = logging.getLogger(__name__)

UNIT_LABELS = {
    "SNR": "Unit 1 - Sakthinagar (SNR)",
    "SGA": "Unit 2 - Sivaganga (SGA)",
    "MOD": "Unit 4 - Modakurichi (MOD)",
}

UNIT_ORDER = {"SNR": 1, "SGA": 2, "MOD": 4}

MONTH_OPTIONS = [
    {"value": 1, "label": "January", "short": "Jan"},
    {"value": 2, "label": "February", "short": "Feb"},
    {"value": 3, "label": "March", "short": "Mar"},
    {"value": 4, "label": "April", "short": "Apr"},
    {"value": 5, "label": "May", "short": "May"},
    {"value": 6, "label": "June", "short": "Jun"},
    {"value": 7, "label": "July", "short": "Jul"},
    {"value": 8, "label": "August", "short": "Aug"},
    {"value": 9, "label": "September", "short": "Sep"},
    {"value": 10, "label": "October", "short": "Oct"},
    {"value": 11, "label": "November", "short": "Nov"},
    {"value": 12, "label": "December", "short": "Dec"},
]


def _unit_case_sql(col_expr: str) -> str:
    return (
        f"CASE LTRIM(RTRIM({col_expr})) "
        "WHEN 'SNR' THEN 'Unit 1 - Sakthinagar (SNR)' "
        "WHEN 'SGA' THEN 'Unit 2 - Sivaganga (SGA)' "
        "WHEN 'MOD' THEN 'Unit 4 - Modakurichi (MOD)' "
        f"ELSE LTRIM(RTRIM({col_expr})) END"
    )


def _shift_month(year: int, month: int, delta: int) -> tuple[int, int]:
    total = (year * 12 + (month - 1)) + delta
    return total // 12, (total % 12) + 1


def _iter_period_months(
    start_year: int, start_month: int, end_year: int, end_month: int
) -> list[str]:
    """Return every 'YYYY-MM' month string from start to end inclusive."""
    months: list[str] = []
    yr, mo = start_year, start_month
    while (yr, mo) <= (end_year, end_month):
        months.append(f"{yr:04d}-{mo:02d}")
        yr, mo = _shift_month(yr, mo, 1)
    return months


def _pad_monthly_rows(
    rows: list[dict[str, Any]],
    start_year: int,
    start_month: int,
    end_year: int,
    end_month: int,
    zero_fields: tuple[str, ...],
) -> list[dict[str, Any]]:
    """Fill missing calendar months in [start..end] so monthly report charts share the full range."""
    if not rows:
        return []
    by_month = {str(r.get("PeriodMonth") or ""): r for r in rows if r.get("PeriodMonth")}
    padded: list[dict[str, Any]] = []
    for ym in _iter_period_months(start_year, start_month, end_year, end_month):
        existing = by_month.get(ym)
        if existing is not None:
            padded.append(existing)
        else:
            blank: dict[str, Any] = {"PeriodMonth": ym}
            for field in zero_fields:
                blank[field] = 0
            padded.append(blank)
    return padded


def _month_short_name(month: int) -> str:
    if 1 <= month <= 12:
        return MONTH_OPTIONS[month - 1]["short"]
    return str(month)


def _format_ym(ym: str) -> tuple[str, str, str]:
    """Convert 'YYYY-MM' into ('Mon YYYY', 'Mon', 'YYYY')."""
    try:
        y_str, m_str = ym.split("-")
        m_idx = int(m_str)
        mon_short = MONTH_OPTIONS[m_idx - 1]["short"]
        return f"{mon_short} {y_str}", mon_short, y_str
    except Exception:
        return ym, ym, ""


def _shift_ym_year(ym: str, delta_years: int) -> str:
    try:
        y_str, m_str = ym.split("-")
        return f"{int(y_str) + delta_years:04d}-{int(m_str):02d}"
    except Exception:
        return ym


def _calc_mom_delta(curr_val: float, prev_val: float | None) -> float | None:
    if prev_val is None or prev_val == 0:
        return None
    return round(((curr_val - prev_val) / prev_val) * 100.0, 1)


def _format_unit_label(code: str) -> str:
    c = (code or "").strip().upper()
    return UNIT_LABELS.get(c, c or "Unknown")


class DashboardReportService:
    """Executes verified, read-only parameterized SQL Server queries for Dashboard reports."""

    def __init__(
        self,
        engine: Engine | None = None,
        filter_service: FilterResolutionService | None = None,
    ):
        self.engine = engine
        self.filter_service = filter_service

    def get_dashboard_filters(self) -> dict[str, Any]:
        """
        Load available factory units, divisions, and calendar years dynamically
        from SQL Server MIS_AI.
        """
        if self.engine is None:
            raise RuntimeError("SQL Server database engine is not configured.")

        # Reuse existing FilterResolutionService for units & divisions
        units_raw = self.filter_service.get_units() if self.filter_service else []
        divisions_raw = self.filter_service.get_divisions() if self.filter_service else []

        units = [
            {
                "label": u.get("label", u.get("value")),
                "value": u.get("value"),
                "code": u.get("code", u.get("value")),
                "is_all": bool(u.get("is_all", False)),
            }
            for u in units_raw
        ]
        if not units:
            units = [{"label": "All Units", "value": "ALL", "code": "ALL", "is_all": True}]

        divisions = [
            {
                "label": "All Divisions",
                "value": "ALL",
                "code": "ALL",
                "unit_code": "ALL",
                "is_all": True,
            }
        ]
        seen_divs: set[tuple[str, str]] = set()
        for d in divisions_raw:
            if d.get("is_all") or d.get("is_all_units") or d.get("is_unit"):
                continue
            val = str(d.get("value", "")).strip()
            u_code = str(d.get("unit_code", "")).strip().upper()
            if val and (u_code, val) not in seen_divs:
                seen_divs.add((u_code, val))
                divisions.append(
                    {
                        "label": d.get("label", val),
                        "value": val,
                        "code": str(d.get("code", "")),
                        "unit_code": u_code,
                        "unit_name": d.get("unit_name", _format_unit_label(u_code)),
                        "is_all": False,
                    }
                )

        # Dynamically query operational calendar years across registration, weighment, and plotwise tables
        years: list[int] = []
        with self.engine.connect() as conn:
            year_sql = text("""
                SELECT DISTINCT yr
                FROM (
                    SELECT YEAR(RegisteredDate) AS yr
                    FROM dbo.MIS_CMS_Registration
                    WHERE RegisteredDate IS NOT NULL
                    UNION
                    SELECT YEAR(WeighmentDate) AS yr
                    FROM dbo.mis_cms_weighment
                    WHERE WeighmentDate IS NOT NULL
                    UNION
                    SELECT YEAR(PlotOverDate) AS yr
                    FROM dbo.MIS_CMS_Plotwise_Supply
                    WHERE PlotOverDate IS NOT NULL
                ) AS y
                WHERE yr IS NOT NULL
                ORDER BY yr ASC
            """)
            years = [int(r[0]) for r in conn.execute(year_sql).fetchall() if r[0]]

        return {
            "success": True,
            "units": units,
            "divisions": divisions,
            "years": years,
            "months": MONTH_OPTIONS,
        }

    def generate_report(
        self,
        report_type: str,
        unit: str,
        division: str,
        start_year: int,
        start_month: int,
        end_year: int,
        end_month: int,
    ) -> dict[str, Any]:
        """Generate a validated, parameterized SQL Server report."""
        if self.engine is None:
            raise RuntimeError("SQL Server database engine is not configured.")

        if (end_year, end_month) < (start_year, start_month):
            raise ValueError("End period cannot be earlier than start period.")

        start_date = date(start_year, start_month, 1)
        end_exclusive_year = end_year + 1 if end_month == 12 else end_year
        end_exclusive_month = 1 if end_month == 12 else end_month + 1
        end_date = date(end_exclusive_year, end_exclusive_month, 1)

        unit_clean = (unit or "ALL").strip()
        division_clean = (division or "ALL").strip()
        unit_upper = unit_clean.upper()

        params: dict[str, Any] = {
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
        }
        if unit_upper != "ALL":
            params["unit_code"] = unit_upper
        if division_clean.upper() != "ALL":
            params["division_name"] = division_clean

        if report_type == "overview":
            return self._run_overview_report(params, unit_upper, division_clean, start_year, start_month, end_year, end_month)
        if report_type == "cane_review":
            return self._run_cane_review_report(params, unit_upper, division_clean, start_year, start_month, end_year, end_month)
        if report_type == "cane_harvest":
            return self._run_cane_harvest_report(params, unit_upper, division_clean, start_year, start_month, end_year, end_month)

        raise ValueError(f"Unsupported report_type: {report_type}")

    @staticmethod
    def _where_filters(
        unit_upper: str,
        division_clean: str,
        unit_col: str,
        div_col: str,
    ) -> str:
        clauses = []
        if unit_upper != "ALL":
            clauses.append(f"LTRIM(RTRIM({unit_col})) = :unit_code")
        if division_clean.upper() != "ALL":
            clauses.append(f"LTRIM(RTRIM({div_col})) = :division_name")
        return (" AND " + " AND ".join(clauses)) if clauses else ""

    def _build_area_abstract(
        self,
        conn,
        unit_upper: str,
        division_clean: str,
        start_year: int,
        start_month: int,
        end_year: int,
        end_month: int,
    ) -> dict[str, Any] | None:
        """
        Compute Area Abstract in Acres (Opening, Registered Plant/Ratoon *,
        Plot Over / Harvested, Closing) for the given unit, division, and monthly span.
        Closing is calculated dynamically using the formula:
        Closing = Opening + Registered Plant Crop + Registered Ratoon Crop - Plot Over / Harvested.
        """
        reg_extra = self._where_filters(unit_upper, division_clean, "R.location_cd", "R.division")
        start_date = date(start_year, start_month, 1).isoformat()
        end_ex_yr, end_ex_mo = _shift_month(end_year, end_month, 1)
        end_date = date(end_ex_yr, end_ex_mo, 1).isoformat()
        local_params: dict[str, Any] = {"start_date": start_date, "end_date": end_date}
        if unit_upper != "ALL":
            local_params["unit_code"] = unit_upper
        if division_clean.upper() != "ALL":
            local_params["division_name"] = division_clean

        prior_year, prior_month = _shift_month(start_year, start_month, -1)
        prior_ym = f"{prior_year:04d}-{prior_month:02d}"

        initial_opening: float | None = None
        if division_clean.upper() == "ALL":
            md_unit_clause = "AND LTRIM(RTRIM(Location_cd)) = :unit_code" if unit_upper != "ALL" else ""
            md_sql = text(f"""
                SELECT ROUND(SUM(ISNULL(Bal_extent, 0)), 2)
                FROM dbo.MIS_CMS_MD_Registration_Review
                WHERE CONVERT(CHAR(7), Reg_Month, 120) = :prior_ym
                  AND Rep_date = (SELECT MAX(Rep_date) FROM dbo.MIS_CMS_MD_Registration_Review)
                  {md_unit_clause}
            """)
            md_params: dict[str, Any] = {"prior_ym": prior_ym}
            if unit_upper != "ALL":
                md_params["unit_code"] = unit_upper
            try:
                res = conn.execute(md_sql, md_params).scalar()
                if res is not None and float(res) > 0:
                    initial_opening = float(res)
            except Exception as exc:
                logger.warning("Failed to fetch initial opening from MIS_CMS_MD_Registration_Review: %s", exc)

        init_opening_sql = text(f"""
            SELECT ROUND(ISNULL(SUM(R.Extent), 0), 2) AS InitialOpening
            FROM dbo.MIS_CMS_Registration AS R
            WHERE R.RegisteredDate < :start_date
              AND (
                    R.PlotOverDate IS NULL
                    OR R.PlotOverDate = '1900-01-01'
                    OR R.PlotOverDate >= :start_date
              )
              {reg_extra}
        """)
        reg_monthly_sql = text(f"""
            SELECT
                CONVERT(CHAR(7), R.RegisteredDate, 120) AS PeriodMonth,
                ROUND(ISNULL(SUM(CASE WHEN R.PlantRatoon = 'P' THEN R.Extent ELSE 0 END), 0), 2) AS RegisteredPlant,
                ROUND(ISNULL(SUM(CASE WHEN R.PlantRatoon LIKE 'R%' THEN R.Extent ELSE 0 END), 0), 2) AS RegisteredRatoon
            FROM dbo.MIS_CMS_Registration AS R
            WHERE R.RegisteredDate >= :start_date
              AND R.RegisteredDate < :end_date
              {reg_extra}
            GROUP BY CONVERT(CHAR(7), R.RegisteredDate, 120)
        """)
        plotover_monthly_sql = text(f"""
            SELECT
                CONVERT(CHAR(7), R.PlotOverDate, 120) AS PeriodMonth,
                ROUND(ISNULL(SUM(R.Extent), 0), 2) AS PlotOverHarvested
            FROM dbo.MIS_CMS_Registration AS R
            WHERE R.PlotOverDate >= :start_date
              AND R.PlotOverDate < :end_date
              AND R.RegisteredDate < :end_date
              {reg_extra}
            GROUP BY CONVERT(CHAR(7), R.PlotOverDate, 120)
        """)

        if initial_opening is None:
            initial_opening = float(conn.execute(init_opening_sql, local_params).scalar() or 0)
        reg_rows = sanitize_data_for_json([dict(r._mapping) for r in conn.execute(reg_monthly_sql, local_params).fetchall()])
        po_rows = sanitize_data_for_json([dict(r._mapping) for r in conn.execute(plotover_monthly_sql, local_params).fetchall()])

        reg_map = {
            str(r["PeriodMonth"]): (
                float(r.get("RegisteredPlant") or 0),
                float(r.get("RegisteredRatoon") or 0),
            )
            for r in reg_rows
            if r.get("PeriodMonth")
        }
        po_map = {
            str(r["PeriodMonth"]): float(r.get("PlotOverHarvested") or 0)
            for r in po_rows
            if r.get("PeriodMonth")
        }

        period_months = _iter_period_months(start_year, start_month, end_year, end_month)
        if not reg_map and not po_map:
            return None

        # Closing balance extent fetched from registration review table (MIS_CMS_MD_Registration_Review),
        # falling back to MIS_CMS_Registration standing extent when review table data is unavailable or division is filtered
        md_closing_map: dict[str, float] = {}
        if division_clean.upper() == "ALL":
            md_unit_clause = "AND LTRIM(RTRIM(Location_cd)) = :unit_code" if unit_upper != "ALL" else ""
            md_review_sql = text(f"""
                SELECT CONVERT(CHAR(7), Reg_Month, 120) AS PeriodMonth,
                       ROUND(SUM(ISNULL(Bal_extent, 0)), 2) AS BalExtent
                FROM dbo.MIS_CMS_MD_Registration_Review
                WHERE Rep_date = (SELECT MAX(Rep_date) FROM dbo.MIS_CMS_MD_Registration_Review)
                  {md_unit_clause}
                GROUP BY CONVERT(CHAR(7), Reg_Month, 120)
            """)
            try:
                md_params = {"unit_code": unit_upper} if unit_upper != "ALL" else {}
                for r in conn.execute(md_review_sql, md_params).fetchall():
                    if r[0] and r[1] is not None:
                        md_closing_map[str(r[0])] = float(r[1])
            except Exception as exc:
                logger.warning("Failed to fetch closing from MIS_CMS_MD_Registration_Review: %s", exc)

        # Standing registration extent fallback query
        calc_case_clauses = []
        calc_params: dict[str, Any] = dict(local_params)
        for idx, ym in enumerate(period_months):
            y, m = map(int, ym.split("-"))
            ny, nm = _shift_month(y, m, 1)
            next_d = date(ny, nm, 1).isoformat()
            p_name = f"calc_end_{idx}"
            calc_params[p_name] = next_d
            calc_case_clauses.append(
                f"ROUND(ISNULL(SUM(CASE WHEN R.RegisteredDate < :{p_name} AND (R.PlotOverDate IS NULL OR R.PlotOverDate = '1900-01-01' OR R.PlotOverDate >= :{p_name}) THEN R.Extent ELSE 0 END), 0), 2) AS [c_{idx}]"
            )

        reg_standing_vals: list[float] = [0.0] * len(period_months)
        if calc_case_clauses:
            calc_sql = text(f"""
                SELECT {", ".join(calc_case_clauses)}
                FROM dbo.MIS_CMS_Registration AS R
                WHERE 1=1 {reg_extra}
            """)
            try:
                calc_row = conn.execute(calc_sql, calc_params).fetchone()
                if calc_row:
                    reg_standing_vals = [round(float(v or 0), 2) for v in calc_row]
            except Exception as exc:
                logger.warning("Failed to fetch direct calculated closing extent: %s", exc)

        review_closing_vals: list[float | None] = []
        for idx, ym in enumerate(period_months):
            md_val = md_closing_map.get(ym)
            if md_val is not None and md_val > 0:
                review_closing_vals.append(round(md_val, 2))
            elif division_clean.upper() != "ALL":
                review_closing_vals.append(reg_standing_vals[idx] if idx < len(reg_standing_vals) else None)
            else:
                review_closing_vals.append(None)

        abstract_months: list[dict[str, Any]] = []
        opening_vals: list[float] = []
        plant_vals: list[float] = []
        ratoon_vals: list[float] = []
        plotover_vals: list[float] = []
        closing_vals: list[float] = []
        calculated_vals: list[float] = []

        running_opening = round(initial_opening, 2)
        for idx, ym in enumerate(period_months):
            _, short_m, yr_s = _format_ym(ym)
            col_lbl = f"{short_m}-{yr_s}"
            plant_v, ratoon_v = reg_map.get(ym, (0.0, 0.0))
            plant_v = round(plant_v, 2)
            ratoon_v = round(ratoon_v, 2)
            po_v = round(po_map.get(ym, 0.0), 2)
            # Dynamic arithmetic calculation: Opening + Registered Plant + Registered Ratoon - Plot Over
            calc_v = round(running_opening + plant_v + ratoon_v - po_v, 2)

            # When a month has only an opening value (no additions and no deductions),
            # closing balance must remain identical to opening balance.
            review_val = review_closing_vals[idx] if idx < len(review_closing_vals) else None
            if plant_v == 0.0 and ratoon_v == 0.0 and po_v == 0.0:
                closing_v = running_opening
            elif review_val is not None and review_val > 0:
                closing_v = review_val
            else:
                closing_v = calc_v

            abstract_months.append(
                {
                    "period": ym,
                    "label": col_lbl,
                    "opening": running_opening,
                    "registered_plant": plant_v,
                    "registered_ratoon": ratoon_v,
                    "plot_over_harvested": po_v,
                    "closing": closing_v,
                    "calculated": calc_v,
                }
            )
            opening_vals.append(running_opening)
            plant_vals.append(plant_v)
            ratoon_vals.append(ratoon_v)
            plotover_vals.append(po_v)
            closing_vals.append(closing_v)
            calculated_vals.append(calc_v)
            running_opening = closing_v

        # Table 2: Calculated Table where the entire table is computed using the formula:
        # Closing = Opening + Registered Plant Crop * + Registered Ratoon Crop * - Plot Over / Harvested
        # and Opening for subsequent months is the previous month's calculated Closing.
        calc_months: list[dict[str, Any]] = []
        calc_opening_vals: list[float] = []
        calc_plant_vals: list[float] = []
        calc_ratoon_vals: list[float] = []
        calc_plotover_vals: list[float] = []
        calc_closing_vals: list[float] = []

        calc_running_opening = round(initial_opening, 2)
        for idx, ym in enumerate(period_months):
            _, short_m, yr_s = _format_ym(ym)
            col_lbl = f"{short_m}-{yr_s}"
            plant_v, ratoon_v = reg_map.get(ym, (0.0, 0.0))
            plant_v = round(plant_v, 2)
            ratoon_v = round(ratoon_v, 2)
            po_v = round(po_map.get(ym, 0.0), 2)
            calc_closing_v = round(calc_running_opening + plant_v + ratoon_v - po_v, 2)

            calc_months.append(
                {
                    "period": ym,
                    "label": col_lbl,
                    "opening": calc_running_opening,
                    "registered_plant": plant_v,
                    "registered_ratoon": ratoon_v,
                    "plot_over_harvested": po_v,
                    "closing": calc_closing_v,
                }
            )
            calc_opening_vals.append(calc_running_opening)
            calc_plant_vals.append(plant_v)
            calc_ratoon_vals.append(ratoon_v)
            calc_plotover_vals.append(po_v)
            calc_closing_vals.append(calc_closing_v)
            calc_running_opening = calc_closing_v

        aa_kb = DASHBOARD_KNOWLEDGE_BASE["area_abstract"]
        row_defs = [
            ("opening", aa_kb["rows"][0]["label"], opening_vals),
            ("registered_plant", aa_kb["rows"][1]["label"], plant_vals),
            ("registered_ratoon", aa_kb["rows"][2]["label"], ratoon_vals),
            ("plot_over_harvested", aa_kb["rows"][3]["label"], plotover_vals),
            ("closing", aa_kb["rows"][4]["label"], closing_vals),
            ("calculated", aa_kb["rows"][5]["label"], calculated_vals),
        ]

        calculated_table = {
            "title": "Calculated Table",
            "subtitle": "Closing = Opening + Registered Plant Crop * + Registered Ratoon Crop * - Plot Over / Harvested",
            "formula": "Closing = Opening + Registered Plant Crop * + Registered Ratoon Crop * - Plot Over / Harvested",
            "footnote": aa_kb["footnote"],
            "months": calc_months,
            "rows": [
                {"key": "opening", "label": aa_kb["rows"][0]["label"], "values": calc_opening_vals},
                {"key": "registered_plant", "label": aa_kb["rows"][1]["label"], "values": calc_plant_vals},
                {"key": "registered_ratoon", "label": aa_kb["rows"][2]["label"], "values": calc_ratoon_vals},
                {"key": "plot_over_harvested", "label": aa_kb["rows"][3]["label"], "values": calc_plotover_vals},
                {"key": "closing", "label": aa_kb["rows"][4]["label"], "values": calc_closing_vals},
            ],
        }

        return {
            "title": aa_kb["title"],
            "footnote": aa_kb["footnote"],
            "months": abstract_months,
            "rows": [
                {"key": k, "label": lbl, "values": vals}
                for k, lbl, vals in row_defs
            ],
            "calculated_table": calculated_table,
        }

    def _build_executive_summary_and_trends(
        self,
        conn,
        params: dict[str, Any],
        unit_upper: str,
        division_clean: str,
        start_year: int,
        start_month: int,
        end_year: int,
        end_month: int,
        area_abstract: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Compute the dynamic 4-card executive KPIs and dual monthly trend series
        (Cane Crushed MT and Registered Area Closing Balance Acres, each with YoY).
        Registered Area Closing Balance graph values are taken directly from the Area Abstract in Acres table closing values.
        """
        start_ym = f"{start_year:04d}-{start_month:02d}"
        end_ym = f"{end_year:04d}-{end_month:02d}"
        period_months = _iter_period_months(start_year, start_month, end_year, end_month)

        prev_yr, prev_mo = _shift_month(start_year, start_month, -1)
        query_start = date(prev_yr, prev_mo, 1).isoformat()

        end_ex_yr, end_ex_mo = _shift_month(end_year, end_month, 1)
        yoy_start = date(start_year - 1, start_month, 1).isoformat()
        yoy_end = date(end_ex_yr - 1, end_ex_mo, 1).isoformat()

        wgt_extra = self._where_filters(unit_upper, division_clean, "W.Location_cd", "W.division")
        wgt_sql = text(f"""
            SELECT
                CONVERT(CHAR(7), W.WeighmentDate, 120) AS PeriodMonth,
                ROUND(ISNULL(SUM(W.NetWeight), 0), 2) AS Value
            FROM dbo.mis_cms_weighment AS W
            WHERE W.WeighmentDate >= :r_start
              AND W.WeighmentDate < :r_end
              {wgt_extra}
            GROUP BY CONVERT(CHAR(7), W.WeighmentDate, 120)
            HAVING SUM(ISNULL(W.NetWeight, 0)) > 0
            ORDER BY PeriodMonth ASC
        """)

        curr_wgt_params = dict(params, r_start=query_start, r_end=params["end_date"])
        yoy_wgt_params = dict(params, r_start=yoy_start, r_end=yoy_end)

        crush_all_raw = sanitize_data_for_json([dict(r._mapping) for r in conn.execute(wgt_sql, curr_wgt_params).fetchall()])
        yoy_crush_raw = sanitize_data_for_json([dict(r._mapping) for r in conn.execute(wgt_sql, yoy_wgt_params).fetchall()])

        # Build YoY crushing lookup keyed by current period YM ('YYYY-MM')
        yoy_crush_map = {
            _shift_ym_year(str(r["PeriodMonth"]), 1): float(r.get("Value") or 0)
            for r in yoy_crush_raw
            if r.get("PeriodMonth")
        }

        # Registered Area Closing Balance graph values taken from Area Abstract in Acres table closing values
        if area_abstract is None:
            area_abstract = self._build_area_abstract(
                conn, unit_upper, division_clean, start_year, start_month, end_year, end_month
            )

        curr_bal_map: dict[str, float] = {}
        bal_prev_before: dict[str, Any] | None = None
        if area_abstract and area_abstract.get("months"):
            for m in area_abstract["months"]:
                if m.get("period") and m.get("closing") is not None:
                    curr_bal_map[str(m["period"])] = float(m["closing"])
            prior_year, prior_month = _shift_month(start_year, start_month, -1)
            prior_ym = f"{prior_year:04d}-{prior_month:02d}"
            bal_prev_before = {
                "period": prior_ym,
                "label": _format_ym(prior_ym)[0],
                "value": float(area_abstract["months"][0]["opening"]),
            }

        # Build YoY closing balance lookup from prior year Area Abstract
        yoy_area_abstract = self._build_area_abstract(
            conn, unit_upper, division_clean, start_year - 1, start_month, end_year - 1, end_month
        )
        yoy_bal_map: dict[str, float] = {}
        if yoy_area_abstract and yoy_area_abstract.get("months"):
            for m in yoy_area_abstract["months"]:
                if m.get("period") and m.get("closing") is not None:
                    shifted_ym = _shift_ym_year(str(m["period"]), 1)
                    yoy_bal_map[shifted_ym] = float(m["closing"])

        def _split_and_format(raw_rows: list[dict[str, Any]], yoy_map: dict[str, float]):
            curr_map: dict[str, float] = {}
            prev_before: dict[str, Any] | None = None
            for row in raw_rows:
                ym = str(row.get("PeriodMonth") or "")
                if not ym:
                    continue
                val = float(row.get("Value") or 0)
                if ym < start_ym:
                    prev_before = {"period": ym, "label": _format_ym(ym)[0], "value": val}
                    continue
                if ym > end_ym:
                    continue
                curr_map[ym] = val

            if not curr_map:
                return [], prev_before

            curr_pts: list[dict[str, Any]] = []
            for ym in period_months:
                lbl, short_m, yr_s = _format_ym(ym)
                yoy_ym = _shift_ym_year(ym, -1)
                curr_val = curr_map.get(ym)
                yoy_val = yoy_map.get(ym)
                curr_pts.append(
                    {
                        "period": ym,
                        "label": lbl,
                        "short_month": short_m,
                        "year": yr_s,
                        "value": round(curr_val, 2) if curr_val is not None else None,
                        "yoy_value": round(yoy_val, 2) if yoy_val is not None else None,
                        "yoy_period": yoy_ym,
                        "yoy_label": _format_ym(yoy_ym)[0],
                    }
                )
            return curr_pts, prev_before

        crush_pts, crush_prev_before = _split_and_format(crush_all_raw, yoy_crush_map)

        bal_pts: list[dict[str, Any]] = []
        if curr_bal_map:
            for ym in period_months:
                lbl, short_m, yr_s = _format_ym(ym)
                yoy_ym = _shift_ym_year(ym, -1)
                curr_val = curr_bal_map.get(ym)
                yoy_val = yoy_bal_map.get(ym)
                bal_pts.append(
                    {
                        "period": ym,
                        "label": lbl,
                        "short_month": short_m,
                        "year": yr_s,
                        "value": round(curr_val, 2) if curr_val is not None else None,
                        "yoy_value": round(yoy_val, 2) if yoy_val is not None else None,
                        "yoy_period": yoy_ym,
                        "yoy_label": _format_ym(yoy_ym)[0],
                    }
                )

        active_crush = [p for p in crush_pts if p["value"] is not None]
        active_bal = [p for p in bal_pts if p["value"] is not None]

        # Latest & MoM delta calculations over reported months
        latest_crush = active_crush[-1] if active_crush else None
        prev_crush = active_crush[-2] if len(active_crush) >= 2 else crush_prev_before
        crush_delta = _calc_mom_delta(latest_crush["value"], prev_crush["value"]) if (latest_crush and prev_crush) else None

        latest_bal = active_bal[-1] if active_bal else None
        prev_bal = active_bal[-2] if len(active_bal) >= 2 else bal_prev_before
        bal_delta = _calc_mom_delta(latest_bal["value"], prev_bal["value"]) if (latest_bal and prev_bal) else None

        peak_crush = max(active_crush, key=lambda x: x["value"]) if active_crush else None
        lowest_crush = min(active_crush, key=lambda x: x["value"]) if active_crush else None
        peak_bal = max(active_bal, key=lambda x: x["value"]) if active_bal else None

        start_lbl = f"{_month_short_name(start_month)} {start_year}"
        end_lbl = f"{_month_short_name(end_month)} {end_year}"
        period_span = f"{start_lbl} to {end_lbl}"
        yoy_span = f"{_month_short_name(start_month)} {start_year - 1} to {_month_short_name(end_month)} {end_year - 1}"

        executive_kpis = [
            {
                "id": "cane_crushed_latest",
                "accent": "pink",
                "title": f"Cane Crushed ({latest_crush['label']})" if latest_crush else f"Cane Crushed ({end_lbl})",
                "value": latest_crush["value"] if latest_crush else 0,
                "unit": "MT",
                "delta_pct": crush_delta,
                "delta_label": f"vs {prev_crush['label']}" if (prev_crush and crush_delta is not None) else None,
                "subtitle": "No crushing records in period" if not latest_crush else None,
            },
            {
                "id": "registered_area_latest",
                "accent": "green",
                "title": f"Registered Area ({latest_bal['label']})" if latest_bal else f"Registered Area ({end_lbl})",
                "value": latest_bal["value"] if latest_bal else 0,
                "unit": "Acres",
                "delta_pct": bal_delta,
                "delta_label": f"vs {prev_bal['label']}" if (prev_bal and bal_delta is not None) else None,
                "subtitle": "No balance records in period" if not latest_bal else None,
            },
            {
                "id": "peak_cane_crushing",
                "accent": "blue",
                "title": "Peak Cane Crushing",
                "value": peak_crush["value"] if peak_crush else 0,
                "unit": "MT",
                "delta_pct": None,
                "delta_label": None,
                "subtitle": peak_crush["label"] if peak_crush else "No crushing records",
            },
            {
                "id": "peak_registered_area",
                "accent": "purple",
                "title": "Peak Registered Area",
                "value": peak_bal["value"] if peak_bal else 0,
                "unit": "Acres",
                "delta_pct": None,
                "delta_label": None,
                "subtitle": peak_bal["label"] if peak_bal else "No balance records",
            },
        ]

        executive_charts = {
            "period_span": period_span,
            "yoy_span": yoy_span,
            "crushing": {
                "title": "Cane Crushed (MT)",
                "subtitle": f"Monthly Cane Crushing – {period_span}",
                "yoy_subtitle": f"Monthly Cane Crushing YoY – {period_span} vs Prior Year",
                "unit": "MT",
                "toggle_primary": "MoM",
                "y_axis_label": "Cane Crushed (MT)",
                "points": crush_pts,
                "peak": {"period": peak_crush["period"], "label": peak_crush["label"], "value": peak_crush["value"]} if peak_crush else None,
                "lowest": {"period": lowest_crush["period"], "label": lowest_crush["label"], "value": lowest_crush["value"]} if lowest_crush else None,
                "latest": {"period": latest_crush["period"], "label": latest_crush["label"], "value": latest_crush["value"]} if latest_crush else None,
            },
            "closing_balance": {
                "title": "Registered Area Closing Balance (Acres)",
                "subtitle": f"Monthly Closing Balance – {period_span}",
                "yoy_subtitle": f"Monthly Closing Balance YoY – {period_span} vs Prior Year",
                "unit": "Acres",
                "toggle_primary": "MoM",
                "y_axis_label": "Closing Balance (Acres)",
                "source_scope": "area_abstract",
                "points": bal_pts,
                "peak": {"period": peak_bal["period"], "label": peak_bal["label"], "value": peak_bal["value"]} if peak_bal else None,
                "latest": {"period": latest_bal["period"], "label": latest_bal["label"], "value": latest_bal["value"]} if latest_bal else None,
            },
        }

        return {
            "executive_kpis": executive_kpis,
            "executive_charts": executive_charts,
        }

    def _build_area_abstract_and_progress(
        self,
        conn,
        params: dict[str, Any],
        unit_upper: str,
        division_clean: str,
        start_year: int,
        start_month: int,
        end_year: int,
        end_month: int,
    ) -> dict[str, Any]:
        """
        Compute Area Abstract in Acres (Opening, Registered Plant/Ratoon *,
        Plot Over / Harvested, Closing) and FY Plant/Ratoon/Total Registration
        Progress tables according to DASHBOARD_KNOWLEDGE_BASE.
        """
        reg_extra = self._where_filters(unit_upper, division_clean, "R.location_cd", "R.division")
        tgt_extra = self._where_filters(unit_upper, division_clean, "T.Location_CD", "T.division_name")

        # 1. Area Abstract in Acres (for selected period months)
        area_abstract = self._build_area_abstract(
            conn, unit_upper, division_clean, start_year, start_month, end_year, end_month
        )

        # 2. Financial Year Registration Progress in Acres (Apr-YYYY to Mar-(YYYY+1))
        fy_start_year = end_year if end_month >= 4 else end_year - 1
        fy_start_date = date(fy_start_year, 4, 1).isoformat()
        fy_end_date = date(fy_start_year + 1, 4, 1).isoformat()
        fy_params: dict[str, Any] = {
            "fy_start_date": fy_start_date,
            "fy_end_date": fy_end_date,
            "fy_start_year": fy_start_year,
        }
        if unit_upper != "ALL":
            fy_params["unit_code"] = unit_upper
        if division_clean.upper() != "ALL":
            fy_params["division_name"] = division_clean

        fy_target_sql = text(f"""
            SELECT
                CONVERT(CHAR(7), T.Target_Date, 120) AS PeriodMonth,
                ROUND(ISNULL(SUM(T.Plant_extent), 0), 2) AS PlantTarget,
                ROUND(ISNULL(SUM(T.Ratoon_extent), 0), 2) AS RatoonTarget
            FROM dbo.MIS_CMS_Target_data AS T
            WHERE T.Target_Date >= :fy_start_date
              AND T.Target_Date < :fy_end_date
              {tgt_extra}
            GROUP BY CONVERT(CHAR(7), T.Target_Date, 120)
        """)
        fy_reg_sql = text(f"""
            SELECT
                CONVERT(CHAR(7), R.RegisteredDate, 120) AS PeriodMonth,
                ROUND(ISNULL(SUM(CASE WHEN R.PlantRatoon = 'P' THEN R.Extent ELSE 0 END), 0), 2) AS PlantReg,
                ROUND(ISNULL(SUM(CASE WHEN R.PlantRatoon LIKE 'R%' THEN R.Extent ELSE 0 END), 0), 2) AS RatoonReg
            FROM dbo.MIS_CMS_Registration AS R
            WHERE R.RegisteredDate >= :fy_start_date
              AND R.RegisteredDate < :fy_end_date
              AND R.season >= :fy_start_year
              {reg_extra}
            GROUP BY CONVERT(CHAR(7), R.RegisteredDate, 120)
        """)

        fy_tgt_rows = sanitize_data_for_json([dict(r._mapping) for r in conn.execute(fy_target_sql, fy_params).fetchall()])
        fy_reg_rows = sanitize_data_for_json([dict(r._mapping) for r in conn.execute(fy_reg_sql, fy_params).fetchall()])

        tgt_map = {
            str(r["PeriodMonth"]): (
                float(r.get("PlantTarget") or 0),
                float(r.get("RatoonTarget") or 0),
            )
            for r in fy_tgt_rows
            if r.get("PeriodMonth")
        }
        fy_reg_map = {
            str(r["PeriodMonth"]): (
                float(r.get("PlantReg") or 0),
                float(r.get("RatoonReg") or 0),
            )
            for r in fy_reg_rows
            if r.get("PeriodMonth")
        }

        registration_progress: dict[str, Any] | None = None
        if tgt_map or fy_reg_map:
            fy_months = _iter_period_months(fy_start_year, 4, fy_start_year + 1, 3)

            def _achieved(reg_v: float, tgt_v: float) -> float:
                if tgt_v <= 0:
                    return 0.0
                return float(round((reg_v / tgt_v) * 100.0, 0))

            plant_rows: list[dict[str, Any]] = []
            ratoon_rows: list[dict[str, Any]] = []
            total_rows: list[dict[str, Any]] = []

            sum_p_tgt = sum_p_reg = 0.0
            sum_r_tgt = sum_r_reg = 0.0

            for ym in fy_months:
                _, short_m, yr_s = _format_ym(ym)
                row_lbl = f"{short_m} - {yr_s}"
                p_tgt, r_tgt = tgt_map.get(ym, (0.0, 0.0))
                p_reg, r_reg = fy_reg_map.get(ym, (0.0, 0.0))

                p_tgt, r_tgt = round(p_tgt, 2), round(r_tgt, 2)
                p_reg, r_reg = round(p_reg, 2), round(r_reg, 2)
                t_tgt = round(p_tgt + r_tgt, 2)
                t_reg = round(p_reg + r_reg, 2)

                sum_p_tgt += p_tgt
                sum_p_reg += p_reg
                sum_r_tgt += r_tgt
                sum_r_reg += r_reg

                plant_rows.append(
                    {
                        "period": ym,
                        "label": row_lbl,
                        "target": p_tgt,
                        "registration": p_reg,
                        "achieved_pct": _achieved(p_reg, p_tgt),
                    }
                )
                ratoon_rows.append(
                    {
                        "period": ym,
                        "label": row_lbl,
                        "target": r_tgt,
                        "registration": r_reg,
                        "achieved_pct": _achieved(r_reg, r_tgt),
                    }
                )
                total_rows.append(
                    {
                        "period": ym,
                        "label": row_lbl,
                        "target": t_tgt,
                        "registration": t_reg,
                        "achieved_pct": _achieved(t_reg, t_tgt),
                    }
                )

            sum_p_tgt, sum_p_reg = round(sum_p_tgt, 2), round(sum_p_reg, 2)
            sum_r_tgt, sum_r_reg = round(sum_r_tgt, 2), round(sum_r_reg, 2)
            sum_t_tgt = round(sum_p_tgt + sum_r_tgt, 2)
            sum_t_reg = round(sum_p_reg + sum_r_reg, 2)

            rp_kb = DASHBOARD_KNOWLEDGE_BASE["registration_progress"]
            registration_progress = {
                "fy_label": f"FY {fy_start_year}-{str(fy_start_year + 1)[-2:]}",
                "fy_start_year": fy_start_year,
                "fy_span": f"Apr {fy_start_year} – Mar {fy_start_year + 1}",
                "tables": [
                    {
                        "key": "plant",
                        "title": rp_kb["sections"][0]["title"],
                        "rows": plant_rows,
                        "total": {
                            "label": "Total",
                            "target": sum_p_tgt,
                            "registration": sum_p_reg,
                            "achieved_pct": _achieved(sum_p_reg, sum_p_tgt),
                        },
                    },
                    {
                        "key": "ratoon",
                        "title": rp_kb["sections"][1]["title"],
                        "rows": ratoon_rows,
                        "total": {
                            "label": "Total",
                            "target": sum_r_tgt,
                            "registration": sum_r_reg,
                            "achieved_pct": _achieved(sum_r_reg, sum_r_tgt),
                        },
                    },
                    {
                        "key": "total",
                        "title": rp_kb["sections"][2]["title"],
                        "rows": total_rows,
                        "total": {
                            "label": "Total",
                            "target": sum_t_tgt,
                            "registration": sum_t_reg,
                            "achieved_pct": _achieved(sum_t_reg, sum_t_tgt),
                        },
                    },
                ],
            }

        return {
            "area_abstract": area_abstract,
            "calculated_table": area_abstract.get("calculated_table") if area_abstract else None,
            "registration_progress": registration_progress,
        }

    def _build_cane_harvest_overview_and_registration(
        self,
        conn,
        params: dict[str, Any],
        unit_upper: str,
        division_clean: str,
        start_year: int,
        start_month: int,
        end_year: int,
        end_month: int,
    ) -> dict[str, Any]:
        """
        Compute Cane Harvest Report (Harvest OverView + Registration OverView + KPIs)
        dynamically across the selected [start_date, end_date), unit, and division filters.
        """
        fy_start_year = end_year if end_month >= 4 else end_year - 1
        fy_label = f"{fy_start_year} - {fy_start_year + 1}"
        period_start_dt = date(start_year, start_month, 1)
        period_end_dt = date(
            end_year + 1 if end_month == 12 else end_year,
            1 if end_month == 12 else end_month + 1,
            1,
        )
        prev_start_dt = date(start_year - 1, start_month, 1)
        period_label = (
            f"{_month_short_name(start_month)} {start_year} – "
            f"{_month_short_name(end_month)} {end_year}"
        )
        as_on_label = (period_end_dt - timedelta(days=1)).strftime("%d-%b-%Y")

        h_params = {
            **params,
            "prev_start": prev_start_dt.isoformat(),
            "period_start": period_start_dt.isoformat(),
            "period_end": period_end_dt.isoformat(),
        }

        unit_only_reg = self._where_filters(unit_upper, "ALL", "RC.location_cd", "RC.division")
        reg_extra = self._where_filters(unit_upper, division_clean, "R.location_cd", "R.division")
        plt_extra = self._where_filters(unit_upper, division_clean, "S.Location_cd", "S.Division_Name")
        disp_extra = self._where_filters(unit_upper, division_clean, "D.Location_cd", "D.division")

        cls_sql = text(f"""
            WITH HistSyCTE AS (
                SELECT
                    RC.RyotM_UID,
                    CASE
                        WHEN MONTH(RC.RegisteredDate) >= 10 THEN YEAR(RC.RegisteredDate) + 1
                        ELSE YEAR(RC.RegisteredDate)
                    END AS sy,
                    SUM(ISNULL(RC.Extent, 0)) AS sy_ext
                FROM dbo.MIS_CMS_Registration AS RC
                WHERE RC.RegisteredDate >= '2019-01-01'
                  AND RC.RegisteredDate < :period_end
                  {unit_only_reg}
                GROUP BY
                    RC.RyotM_UID,
                    CASE
                        WHEN MONTH(RC.RegisteredDate) >= 10 THEN YEAR(RC.RegisteredDate) + 1
                        ELSE YEAR(RC.RegisteredDate)
                    END
            )
            SELECT
                RyotM_UID,
                CASE
                    WHEN MAX(sy_ext) < 2.5 THEN 'small'
                    WHEN MAX(sy_ext) <= 5.0 THEN 'medium'
                    ELSE 'large'
                END AS farmer_cat
            FROM HistSyCTE
            GROUP BY RyotM_UID
        """)

        plotwise_sql = text(f"""
            SELECT
                R.RyotM_UID,
                S.NoDays AS nodays,
                ISNULL(S.Extent, 0) AS ext,
                ISNULL(S.Crushed_Qty, 0) AS qty
            FROM dbo.MIS_CMS_Plotwise_Supply AS S
            INNER JOIN dbo.MIS_CMS_Registration AS R
                ON S.PlotM_uid = R.PlotM_UID
               AND S.Location_cd = R.location_cd
            WHERE S.PlotOverDate >= :period_start
              AND S.PlotOverDate < :period_end
              {plt_extra}
        """)

        crop_sql = text(f"""
            SELECT
                CASE
                    WHEN UPPER(LTRIM(RTRIM(ISNULL(R.PlantRatoon, '')))) IN ('P', 'PLANT') THEN 'Plant'
                    WHEN UPPER(REPLACE(LTRIM(RTRIM(ISNULL(R.PlantRatoon, ''))), '-', '')) IN ('R1', 'RATOON1') THEN 'RATOON-1'
                    WHEN UPPER(REPLACE(LTRIM(RTRIM(ISNULL(R.PlantRatoon, ''))), '-', '')) IN ('R2', 'RATOON2') THEN 'RATOON-2'
                    WHEN UPPER(REPLACE(LTRIM(RTRIM(ISNULL(R.PlantRatoon, ''))), '-', '')) IN ('R3', 'RATOON3') THEN 'RATOON-3'
                    WHEN UPPER(REPLACE(LTRIM(RTRIM(ISNULL(R.PlantRatoon, ''))), '-', '')) IN ('R4', 'RATOON4') THEN 'RATOON-4'
                    ELSE '>= RATOON-5'
                END AS crop_label,
                SUM(ISNULL(R.Extent, 0)) AS acre
            FROM dbo.MIS_CMS_Registration AS R
            WHERE R.RegisteredDate >= :period_start
              AND R.RegisteredDate < :period_end
              {reg_extra}
            GROUP BY
                CASE
                    WHEN UPPER(LTRIM(RTRIM(ISNULL(R.PlantRatoon, '')))) IN ('P', 'PLANT') THEN 'Plant'
                    WHEN UPPER(REPLACE(LTRIM(RTRIM(ISNULL(R.PlantRatoon, ''))), '-', '')) IN ('R1', 'RATOON1') THEN 'RATOON-1'
                    WHEN UPPER(REPLACE(LTRIM(RTRIM(ISNULL(R.PlantRatoon, ''))), '-', '')) IN ('R2', 'RATOON2') THEN 'RATOON-2'
                    WHEN UPPER(REPLACE(LTRIM(RTRIM(ISNULL(R.PlantRatoon, ''))), '-', '')) IN ('R3', 'RATOON3') THEN 'RATOON-3'
                    WHEN UPPER(REPLACE(LTRIM(RTRIM(ISNULL(R.PlantRatoon, ''))), '-', '')) IN ('R4', 'RATOON4') THEN 'RATOON-4'
                    ELSE '>= RATOON-5'
                END
        """)

        variety_sql = text(f"""
            SELECT
                COALESCE(NULLIF(LTRIM(RTRIM(R.varietyname)), ''), 'UNKNOWN') AS variety_label,
                SUM(ISNULL(R.Extent, 0)) AS acre
            FROM dbo.MIS_CMS_Registration AS R
            WHERE R.RegisteredDate >= :period_start
              AND R.RegisteredDate < :period_end
              {reg_extra}
            GROUP BY COALESCE(NULLIF(LTRIM(RTRIM(R.varietyname)), ''), 'UNKNOWN')
            ORDER BY acre DESC
        """)

        reg_farmers_sql = text(f"""
            SELECT
                R.RyotM_UID,
                SUM(CASE WHEN R.RegisteredDate >= :period_start THEN 1 ELSE 0 END) AS cur_plots,
                SUM(CASE WHEN R.RegisteredDate >= :period_start THEN ISNULL(R.Extent, 0) ELSE 0.0 END) AS cur_ext,
                SUM(CASE WHEN R.RegisteredDate >= :period_start AND ISNULL(R.Dripflag, 0) = 1 THEN ISNULL(R.Extent, 0) ELSE 0.0 END) AS drip_ext,
                MAX(CASE WHEN R.RegisteredDate >= :period_start AND (ISNULL(R.CropLoanFeasibility_UID, 0) > 0 OR ISNULL(R.CroploanGenerated, 0) = 1) THEN 1 ELSE 0 END) AS has_loan,
                MAX(CASE WHEN R.RegisteredDate < :period_start THEN 1 ELSE 0 END) AS in_prev
            FROM dbo.MIS_CMS_Registration AS R
            WHERE R.RegisteredDate >= :prev_start
              AND R.RegisteredDate < :period_end
              {reg_extra}
            GROUP BY R.RyotM_UID
        """)

        exited_sql = text(f"""
            SELECT DISTINCT D.RyotM_UID
            FROM dbo.MIS_CMS_Plot_DisposalExtent AS D
            WHERE D.DocumentDate >= :period_start
              AND D.DocumentDate < :period_end
              AND ISNULL(D.DisposalType, '') IN (
                  'PERISHED',
                  'O.D',
                  'LOCAL CRUSHING',
                  'DIVERT TO OTHER FACTORY'
              )
              {disp_extra}
        """)

        db_snap_sql = text("""
            SELECT
                (SELECT MAX(PlotOverDate) FROM dbo.MIS_CMS_Plotwise_Supply) AS max_plt_dt,
                (SELECT MAX(RegisteredDate) FROM dbo.MIS_CMS_Registration) AS max_reg_dt
        """)

        # Execute each table scan once
        farmer_cat_map: dict[Any, str] = {
            r[0]: r[1] for r in conn.execute(cls_sql, h_params).fetchall()
        }
        plotwise_raw = conn.execute(plotwise_sql, h_params).fetchall()
        crop_raw = [dict(r._mapping) for r in conn.execute(crop_sql, h_params).fetchall()]
        variety_raw = [dict(r._mapping) for r in conn.execute(variety_sql, h_params).fetchall()]
        reg_farmer_raw = conn.execute(reg_farmers_sql, h_params).fetchall()
        exited_uids = [r[0] for r in conn.execute(exited_sql, h_params).fetchall()]
        snap_row = conn.execute(db_snap_sql).fetchone()
        max_dt_candidates = [d for d in (snap_row[0], snap_row[1]) if d is not None] if snap_row else []
        db_max_dt = max(max_dt_candidates).date() if max_dt_candidates else None
        db_max_label = db_max_dt.strftime("%d-%b-%Y") if db_max_dt else None

        def _rint(v: Any) -> int:
            x = float(v or 0)
            return int(math.floor(x + 0.5)) if x >= 0 else -int(math.floor(-x + 0.5))

        def _r2(v: Any) -> float:
            return round(float(v or 0), 2)

        def _pct(num: Any, den: Any) -> int:
            n, d = float(num or 0), float(den or 0)
            return _rint((n / d) * 100.0) if d > 0 else 0

        cat_keys = ["small", "medium", "large"]

        def _cat_of(ryot_uid: Any) -> str:
            return farmer_cat_map.get(ryot_uid, "small")

        # Aggregate Plotwise data once -> Yield Summary, Categorisation, Crop Life Cycle, Harvest Cycle, Nil Supplied
        farmer_totals: dict[tuple[str, Any], list[float]] = {}
        yield_lists: dict[str, list[float]] = {k: [] for k in [*cat_keys, "total"]}
        days_lists: dict[str, list[int]] = {k: [] for k in [*cat_keys, "total"]}
        cat_slab_acc: dict[tuple[str, str], list[float]] = {}
        cycle_bucket_acc: dict[tuple[str, str], list[float]] = {}
        nil_acc: dict[str, dict[str, float]] = {k: {"sup_ext": 0.0, "nil_ext": 0.0} for k in [*cat_keys, "total"]}

        for uid, nodays, ext_val, qty_val in plotwise_raw:
            ckey = _cat_of(uid)
            ext = float(ext_val or 0)
            qty = float(qty_val or 0)

            ft = farmer_totals.get((ckey, uid))
            if ft is None:
                farmer_totals[(ckey, uid)] = [ext, qty]
            else:
                ft[0] += ext
                ft[1] += qty

            nil_acc[ckey]["sup_ext"] += ext
            nil_acc["total"]["sup_ext"] += ext
            if qty == 0.0:
                nil_acc[ckey]["nil_ext"] += ext
                nil_acc["total"]["nil_ext"] += ext

            if nodays is not None:
                d_int = int(nodays)
                days_lists[ckey].append(d_int)
                days_lists["total"].append(d_int)
            else:
                d_int = 0

            if d_int > 360:
                age_key = "delayed_gt_360"
            elif d_int > 330:
                age_key = "ontime_le_360"
            elif d_int > 300:
                age_key = "ontime_le_330"
            elif d_int > 270:
                age_key = "low_le_300"
            elif d_int > 240:
                age_key = "low_le_270"
            elif d_int > 210:
                age_key = "low_le_240"
            elif d_int > 180:
                age_key = "low_le_210"
            else:
                age_key = "low_le_180"

            ca = cycle_bucket_acc.get((age_key, ckey))
            if ca is None:
                cycle_bucket_acc[(age_key, ckey)] = [1.0, ext, qty]
            else:
                ca[0] += 1.0
                ca[1] += ext
                ca[2] += qty

        cat_ext_tot = {k: 0.0 for k in [*cat_keys, "total"]}
        cat_qty_tot = {k: 0.0 for k in [*cat_keys, "total"]}
        for (ckey, _uid), (f_ext, f_qty) in farmer_totals.items():
            f_yld = (f_qty / f_ext) if f_ext > 0 else 0.0
            yield_lists[ckey].append(f_yld)
            yield_lists["total"].append(f_yld)
            cat_ext_tot[ckey] += f_ext
            cat_ext_tot["total"] += f_ext
            cat_qty_tot[ckey] += f_qty
            cat_qty_tot["total"] += f_qty

            if f_yld > 75:
                skey = "A+"
            elif f_yld > 65:
                skey = "A"
            elif f_yld > 55:
                skey = "B"
            elif f_yld > 45:
                skey = "C"
            elif f_yld > 35:
                skey = "D"
            elif f_yld > 25:
                skey = "E"
            elif f_yld > 0:
                skey = "F"
            else:
                skey = "G"

            sa = cat_slab_acc.get((skey, ckey))
            if sa is None:
                cat_slab_acc[(skey, ckey)] = [1.0, f_ext, f_qty]
            else:
                sa[0] += 1.0
                sa[1] += f_ext
                sa[2] += f_qty

        # 1. Yield By Farmer Type
        yield_by_farmer_type = {
            "median_yield": {
                k: _r2(statistics.median(yield_lists[k])) if yield_lists[k] else 0.0
                for k in [*cat_keys, "total"]
            },
            "average_yield": {
                k: _r2(cat_qty_tot[k] / cat_ext_tot[k]) if cat_ext_tot[k] > 0 else 0.0
                for k in [*cat_keys, "total"]
            },
        }

        # 2. Shared matrix formatter for Categorisation & Harvesting Cycle In Days
        def _build_grouped_matrix(
            acc: dict[tuple[str, str], list[float]],
            row_defs: list[tuple[str, str]],
            include_yield: bool,
        ) -> tuple[list[dict[str, Any]], dict[str, Any]]:
            cat_totals: dict[str, dict[str, float]] = {k: {"cnt": 0.0, "ext": 0.0, "qty": 0.0} for k in [*cat_keys, "total"]}
            for (_rkey, ckey), (cnt, ext, qty) in acc.items():
                cat_totals[ckey]["cnt"] += cnt
                cat_totals[ckey]["ext"] += ext
                cat_totals[ckey]["qty"] += qty
                cat_totals["total"]["cnt"] += cnt
                cat_totals["total"]["ext"] += ext
                cat_totals["total"]["qty"] += qty

            def _cell_group(ckey: str, cnt: float, ext: float, qty: float) -> dict[str, Any]:
                tot = cat_totals[ckey]
                cell: dict[str, Any] = {
                    "count": _rint(cnt),
                    "count_pct": _pct(cnt, tot["cnt"]),
                    "extent": _rint(ext),
                    "extent_pct": _pct(ext, tot["ext"]),
                    "quantity": _rint(qty),
                    "quantity_pct": _pct(qty, tot["qty"]),
                }
                if include_yield:
                    cell["yield"] = round(qty / ext, 2) if ext > 0 else 0.0
                return cell

            formatted_rows: list[dict[str, Any]] = []
            for rkey, rlabel in row_defs:
                row_obj: dict[str, Any] = {"key": rkey, "label": rlabel}
                tot_cnt = sum((acc.get((rkey, c)) or [0.0, 0.0, 0.0])[0] for c in cat_keys)
                tot_ext = sum((acc.get((rkey, c)) or [0.0, 0.0, 0.0])[1] for c in cat_keys)
                tot_qty = sum((acc.get((rkey, c)) or [0.0, 0.0, 0.0])[2] for c in cat_keys)
                for c in cat_keys:
                    vals = acc.get((rkey, c)) or [0.0, 0.0, 0.0]
                    row_obj[c] = _cell_group(c, vals[0], vals[1], vals[2])
                row_obj["total"] = _cell_group("total", tot_cnt, tot_ext, tot_qty)
                formatted_rows.append(row_obj)

            total_row: dict[str, Any] = {"key": "total", "label": "Total"}
            for c in [*cat_keys, "total"]:
                tot = cat_totals[c]
                total_row[c] = _cell_group(c, tot["cnt"], tot["ext"], tot["qty"])
            return formatted_rows, total_row

        slab_defs = [
            (s["key"], s["label"])
            for s in CANE_HARVEST_REPORT_KNOWLEDGE_BASE["harvest_overview"]["categorisation_avg_yield"]["slabs"]
        ]
        cat_slab_rows, cat_total_row = _build_grouped_matrix(cat_slab_acc, slab_defs, include_yield=False)
        contrib_row: dict[str, Any] = {"key": "pct_contribution", "label": "% Contribution"}
        grand_tot = cat_total_row["total"]
        for c in [*cat_keys, "total"]:
            grp = cat_total_row[c]
            contrib_row[c] = {
                "count": 0,
                "count_pct": _pct(grp["count"], grand_tot["count"]),
                "extent": 0,
                "extent_pct": _pct(grp["extent"], grand_tot["extent"]),
                "quantity": 0,
                "quantity_pct": _pct(grp["quantity"], grand_tot["quantity"]),
            }

        # 3. Crop Life Cycle by Farmer Type
        crop_life_cycle = {
            "median_days": {
                k: _rint(statistics.median(days_lists[k])) if days_lists[k] else 0
                for k in [*cat_keys, "total"]
            },
            "average_days": {
                k: _rint(sum(days_lists[k]) / len(days_lists[k])) if days_lists[k] else 0
                for k in [*cat_keys, "total"]
            },
        }

        # 4. Harvesting Cycle In Days
        cycle_defs = [
            (b["key"], b["label"])
            for b in CANE_HARVEST_REPORT_KNOWLEDGE_BASE["harvest_overview"]["harvesting_cycle_in_days"]["buckets"]
        ]
        cycle_bucket_rows, cycle_total_row = _build_grouped_matrix(cycle_bucket_acc, cycle_defs, include_yield=True)

        # 5. Page 2: Crop & Variety tables
        crop_map = {str(r.get("crop_label") or ""): float(r.get("acre") or 0) for r in crop_raw}
        crop_order = ["Plant", "RATOON-1", "RATOON-2", "RATOON-3", "RATOON-4", ">= RATOON-5"]
        crop_total_acre = sum(crop_map.values())
        crop_table = [
            {"label": lbl, "acre": _rint(crop_map.get(lbl, 0)), "percentage": _pct(crop_map.get(lbl, 0), crop_total_acre)}
            for lbl in crop_order
        ]
        crop_table.append({"label": "Total", "acre": _rint(crop_total_acre), "percentage": 100 if crop_total_acre > 0 else 0, "is_total": True})

        var_total_acre = sum(float(r.get("acre") or 0) for r in variety_raw)
        top_vars = variety_raw[:5]
        others_acre = sum(float(r.get("acre") or 0) for r in variety_raw[5:])
        variety_table = [
            {"label": str(r.get("variety_label") or ""), "acre": _rint(r.get("acre")), "percentage": _pct(r.get("acre"), var_total_acre)}
            for r in top_vars
        ]
        if len(variety_raw) > 5 or not top_vars:
            variety_table.append({"label": "Others", "acre": _rint(others_acre), "percentage": _pct(others_acre, var_total_acre)})
        variety_table.append({"label": "Total", "acre": _rint(var_total_acre), "percentage": 100 if var_total_acre > 0 else 0, "is_total": True})

        # 6. Page 2: Category of Farmers Matrix
        m_map: dict[str, dict[str, float]] = {
            c: {
                "cur_farmers": 0.0,
                "cur_ext": 0.0,
                "cur_plots": 0.0,
                "drip_ext": 0.0,
                "loan_farmers": 0.0,
                "prev_farmers": 0.0,
                "retained_farmers": 0.0,
                "new_farmers": 0.0,
                "exited_farmers": 0.0,
                "sup_ext": nil_acc[c]["sup_ext"],
                "nil_ext": nil_acc[c]["nil_ext"],
            }
            for c in [*cat_keys, "total"]
        }
        cur_farmer_uids: set[Any] = set()
        for uid, cur_plots, cur_ext, drip_ext, has_loan, in_prev in reg_farmer_raw:
            ckey = _cat_of(uid)
            cp = int(cur_plots or 0)
            ce = float(cur_ext or 0)
            de = float(drip_ext or 0)
            prev_flag = int(in_prev or 0) == 1
            if cp > 0:
                cur_farmer_uids.add(uid)
                for target_k in (ckey, "total"):
                    m_map[target_k]["cur_farmers"] += 1.0
                    m_map[target_k]["cur_ext"] += ce
                    m_map[target_k]["cur_plots"] += float(cp)
                    m_map[target_k]["drip_ext"] += de
                    if int(has_loan or 0) == 1:
                        m_map[target_k]["loan_farmers"] += 1.0
                    if prev_flag:
                        m_map[target_k]["retained_farmers"] += 1.0
                    else:
                        m_map[target_k]["new_farmers"] += 1.0
            if prev_flag:
                m_map[ckey]["prev_farmers"] += 1.0
                m_map["total"]["prev_farmers"] += 1.0

        for uid in exited_uids:
            if uid not in cur_farmer_uids:
                ckey = _cat_of(uid)
                m_map[ckey]["exited_farmers"] += 1.0
                m_map["total"]["exited_farmers"] += 1.0

        tot_m = m_map["total"]

        def _m_row(label: str, builder, suffix: str = "") -> dict[str, Any]:
            values = {}
            for c in [*cat_keys, "total"]:
                val = builder(m_map[c])
                values[c] = "N/A" if val is None else f"{val:,}{suffix}" if isinstance(val, int) else f"{val}{suffix}"
            return {"label": label, "values": values}

        category_matrix_sections = [
            {
                "section_title": "Current Period Farmers Details",
                "rows": [
                    _m_row(f"{period_label} No., of Farmers", lambda m: _rint(m.get("cur_farmers"))),
                    _m_row("% of Farmers", lambda m: _pct(m.get("cur_farmers"), tot_m.get("cur_farmers")), " %"),
                    _m_row("Extent of Land Contribution in Acres", lambda m: _rint(m.get("cur_ext"))),
                    _m_row("Average Land Holding Acres", lambda m: _rint(float(m.get("cur_ext") or 0) / float(m.get("cur_farmers") or 0)) if float(m.get("cur_farmers") or 0) > 0 else 0),
                    _m_row("Average No., of Plots Registered", lambda m: _rint(float(m.get("cur_plots") or 0) / float(m.get("cur_farmers") or 0)) if float(m.get("cur_farmers") or 0) > 0 else 0),
                    _m_row("% of Land Contribution", lambda m: _pct(m.get("cur_ext"), tot_m.get("cur_ext")), " %"),
                ],
            },
            {
                "section_title": "Farmers run Rate Details",
                "rows": [
                    _m_row(f"{period_label} Farmers Retention %", lambda m: _pct(m.get("retained_farmers"), m.get("prev_farmers")), " %"),
                    _m_row("No., of New Farmers Added", lambda m: _rint(m.get("new_farmers"))),
                    _m_row("% of new Farmers Added", lambda m: _pct(m.get("new_farmers"), m.get("cur_farmers")), " %"),
                    _m_row("No., Farmers Exited", lambda m: _rint(m.get("exited_farmers"))),
                    _m_row("% of Farmers Exited", lambda m: _pct(m.get("exited_farmers"), m.get("cur_farmers")), " %"),
                    _m_row("Net Addition of Farmers", lambda m: _rint(m.get("new_farmers")) - _rint(m.get("exited_farmers"))),
                ],
            },
            {
                "section_title": "Marketing Schemes - Subsidies",
                "rows": [
                    _m_row(f"{period_label} % of Farmers Availed SSL Schemes", lambda _m: None),
                ],
            },
            {
                "section_title": "Drip Irrigation Details",
                "rows": [
                    _m_row(f"{period_label} % of Drip Registration", lambda m: _pct(m.get("drip_ext"), m.get("cur_ext")), " %"),
                ],
            },
            {
                "section_title": "SSL Other Service Details ( CropLoan, Seed, Chemicals Etc )",
                "rows": [
                    _m_row(f"{period_label} % of Crop Loan Availed Farmers", lambda m: _pct(m.get("loan_farmers"), m.get("cur_farmers")), " %"),
                    _m_row(f"{period_label} % of SSL Inputs Availed Farmers", lambda _m: None),
                ],
            },
            {
                "section_title": "NIL Supplied Details",
                "rows": [
                    _m_row(f"{period_label} % Of Nil Supplied Extent", lambda m: _pct(m.get("nil_ext"), m.get("sup_ext")), " %"),
                ],
            },
        ]

        unit_heading = (
            "SAKTHI SUGARS LTD - ALL UNITS"
            if unit_upper == "ALL"
            else f"SAKTHI SUGARS LTD - {_format_unit_label(unit_upper).upper()}"
        )

        print_date_label = date.today().strftime("%d/%m/%Y")

        ontime_plots = sum(
            (cycle_bucket_acc.get((age_k, c)) or [0.0])[0]
            for age_k in ("ontime_le_360", "ontime_le_330")
            for c in cat_keys
        )
        ontime_pct = _pct(ontime_plots, cycle_total_row["total"]["count"])
        retention_pct = _pct(tot_m.get("retained_farmers"), tot_m.get("prev_farmers"))
        drip_pct = _pct(tot_m.get("drip_ext"), tot_m.get("cur_ext"))
        cur_farmers_tot = _rint(tot_m.get("cur_farmers"))
        reg_ext_tot = _rint(tot_m.get("cur_ext"))

        harvest_kpis = [
            {
                "id": "harvest_cane_tonnage",
                "title": f"Harvested Cane Tonnage ({period_label})",
                "value": cycle_total_row["total"]["quantity"],
                "unit": "MT",
                "accent": "pink",
                "subtitle": f"{cycle_total_row['total']['extent']:,} Acres • {cycle_total_row['total']['count']:,} Plots",
            },
            {
                "id": "harvest_average_yield",
                "title": "Average Cane Yield",
                "value": yield_by_farmer_type["average_yield"]["total"],
                "unit": "T/Acre",
                "decimals": 2,
                "accent": "blue",
                "subtitle": f"Median: {yield_by_farmer_type['median_yield']['total']:.2f} • {cat_total_row['total']['count']:,} Farmers",
            },
            {
                "id": "harvest_crop_life_cycle",
                "title": "Avg. Crop Life Cycle",
                "value": crop_life_cycle["average_days"]["total"],
                "unit": "Days",
                "accent": "purple",
                "icon": "clock",
                "subtitle": f"Median: {crop_life_cycle['median_days']['total']}d • On-Time (<=360d): {ontime_pct}%",
            },
            {
                "id": "harvest_registered_farmers",
                "title": f"Registered Farmers ({period_label})",
                "value": cur_farmers_tot,
                "unit": "Farmers",
                "accent": "green",
                "subtitle": f"{reg_ext_tot:,} Ac • Drip: {drip_pct}% • Retention: {retention_pct}%",
            },
        ]

        notes_list = [
            *CANE_HARVEST_REPORT_KNOWLEDGE_BASE["farmer_classification"]["rule_notes"],
            f"3. {CANE_HARVEST_REPORT_KNOWLEDGE_BASE['harvest_overview']['harvesting_cycle_in_days']['note']}",
            "4. Note: SSL Schemes & Full SSL Inputs issue tables are not replicated in MIS_AI (shown as N/A).",
        ]
        if db_max_dt and period_end_dt > (db_max_dt + timedelta(days=1)):
            notes_list.append(
                f"5. MIS_AI database snapshot contains data up to {db_max_label}; transactions after {db_max_label} will appear once synced."
            )

        return {
            "harvest_kpis": harvest_kpis,
            "harvest_overview": {
                "unit_heading": unit_heading,
                "division_label": division_clean,
                "period_label": period_label,
                "as_on_label": as_on_label,
                "db_max_date_label": db_max_label,
                "print_date_label": print_date_label,
                "fy_label": fy_label,
                "yield_by_farmer_type": yield_by_farmer_type,
                "categorisation_rows": cat_slab_rows,
                "categorisation_total": cat_total_row,
                "categorisation_contribution": contrib_row,
                "crop_life_cycle": crop_life_cycle,
                "harvest_cycle_rows": cycle_bucket_rows,
                "harvest_cycle_total": cycle_total_row,
            },
            "registration_overview": {
                "unit_heading": unit_heading,
                "division_label": division_clean,
                "period_label": period_label,
                "as_on_label": as_on_label,
                "db_max_date_label": db_max_label,
                "print_date_label": print_date_label,
                "fy_label": fy_label,
                "crop_rows": crop_table,
                "variety_rows": variety_table,
                "farmer_categories": [
                    {"key": "small", "label": "Small", "sublabel": "( < 2.5 acres )"},
                    {"key": "medium", "label": "Medium", "sublabel": "( 2.5 - 5.0 acres )"},
                    {"key": "large", "label": "Large", "sublabel": "( > 5.0 acres )"},
                    {"key": "total", "label": "Total", "sublabel": ""},
                ],
                "matrix_sections": category_matrix_sections,
                "notes": notes_list,
            },
        }

    def _run_overview_report(
        self,
        params: dict[str, Any],
        unit_upper: str,
        division_clean: str,
        start_year: int,
        start_month: int,
        end_year: int,
        end_month: int,
    ) -> dict[str, Any]:
        reg_extra = self._where_filters(unit_upper, division_clean, "R.location_cd", "R.division")
        wgt_extra = self._where_filters(unit_upper, division_clean, "W.Location_cd", "W.division")
        plt_extra = self._where_filters(unit_upper, division_clean, "P.Location_cd", "P.Division_Name")

        kpi_sql = text(f"""
            SELECT
                (SELECT COUNT(DISTINCT R.RyotM_UID)
                 FROM dbo.MIS_CMS_Registration AS R
                 WHERE R.RegisteredDate >= :start_date AND R.RegisteredDate < :end_date {reg_extra}) AS RegisteredFarmers,
                (SELECT ROUND(ISNULL(SUM(R.Extent), 0), 2)
                 FROM dbo.MIS_CMS_Registration AS R
                 WHERE R.RegisteredDate >= :start_date AND R.RegisteredDate < :end_date {reg_extra}) AS RegisteredExtent_Acres,
                (SELECT ROUND(ISNULL(SUM(CASE
                    WHEN R.PlotOverDate = '1900-01-01' OR R.PlotOverDate IS NULL OR R.PlotOverDate > CAST(GETDATE() AS DATE)
                    THEN R.Extent ELSE 0 END), 0), 2)
                 FROM dbo.MIS_CMS_Registration AS R
                 WHERE R.RegisteredDate >= :start_date AND R.RegisteredDate < :end_date {reg_extra}) AS StandingBalanceArea_Acres,
                (SELECT ROUND(ISNULL(SUM(W.NetWeight), 0), 2)
                 FROM dbo.mis_cms_weighment AS W
                 WHERE W.WeighmentDate >= :start_date AND W.WeighmentDate < :end_date {wgt_extra}) AS CaneCrushed_Tonnes,
                (SELECT COUNT(DISTINCT W.wgt_uid)
                 FROM dbo.mis_cms_weighment AS W
                 WHERE W.WeighmentDate >= :start_date AND W.WeighmentDate < :end_date {wgt_extra}) AS WeighmentTrips,
                (SELECT ROUND(SUM(ISNULL(P.Crushed_Qty, 0)) / NULLIF(SUM(ISNULL(P.Extent, 0)), 0), 2)
                 FROM dbo.MIS_CMS_Plotwise_Supply AS P
                 WHERE P.PlotOverDate >= :start_date AND P.PlotOverDate < :end_date {plt_extra}) AS AverageYield_TonnesPerAcre
        """)

        breakdown_sql = text(f"""
            WITH RegCTE AS (
                SELECT
                    LTRIM(RTRIM(R.location_cd)) AS UnitCode,
                    ISNULL(NULLIF(LTRIM(RTRIM(R.division)), ''), 'UNASSIGNED') AS Division,
                    COUNT(DISTINCT R.RyotM_UID) AS RegisteredFarmers,
                    ROUND(ISNULL(SUM(R.Extent), 0), 2) AS RegisteredExtent_Acres,
                    ROUND(ISNULL(SUM(CASE
                        WHEN R.PlotOverDate = '1900-01-01' OR R.PlotOverDate IS NULL OR R.PlotOverDate > CAST(GETDATE() AS DATE)
                        THEN R.Extent ELSE 0 END), 0), 2) AS StandingBalanceArea_Acres
                FROM dbo.MIS_CMS_Registration AS R
                WHERE R.RegisteredDate >= :start_date AND R.RegisteredDate < :end_date {reg_extra}
                GROUP BY LTRIM(RTRIM(R.location_cd)), ISNULL(NULLIF(LTRIM(RTRIM(R.division)), ''), 'UNASSIGNED')
            ),
            WgtCTE AS (
                SELECT
                    LTRIM(RTRIM(W.Location_cd)) AS UnitCode,
                    ISNULL(NULLIF(LTRIM(RTRIM(W.division)), ''), 'UNASSIGNED') AS Division,
                    ROUND(ISNULL(SUM(W.NetWeight), 0), 2) AS CaneCrushed_Tonnes,
                    COUNT(DISTINCT W.wgt_uid) AS WeighmentTrips
                FROM dbo.mis_cms_weighment AS W
                WHERE W.WeighmentDate >= :start_date AND W.WeighmentDate < :end_date {wgt_extra}
                GROUP BY LTRIM(RTRIM(W.Location_cd)), ISNULL(NULLIF(LTRIM(RTRIM(W.division)), ''), 'UNASSIGNED')
            ),
            PltCTE AS (
                SELECT
                    LTRIM(RTRIM(P.Location_cd)) AS UnitCode,
                    ISNULL(NULLIF(LTRIM(RTRIM(P.Division_Name)), ''), 'UNASSIGNED') AS Division,
                    ROUND(ISNULL(SUM(P.Crushed_Qty), 0), 2) AS PlotwiseCrushed_Tonnes,
                    ROUND(ISNULL(SUM(P.Extent), 0), 2) AS PlotwiseExtent_Acres
                FROM dbo.MIS_CMS_Plotwise_Supply AS P
                WHERE P.PlotOverDate >= :start_date AND P.PlotOverDate < :end_date {plt_extra}
                GROUP BY LTRIM(RTRIM(P.Location_cd)), ISNULL(NULLIF(LTRIM(RTRIM(P.Division_Name)), ''), 'UNASSIGNED')
            ),
            KeysCTE AS (
                SELECT UnitCode, Division FROM RegCTE
                UNION
                SELECT UnitCode, Division FROM WgtCTE
                UNION
                SELECT UnitCode, Division FROM PltCTE
            )
            SELECT
                {_unit_case_sql('K.UnitCode')} AS Unit,
                K.Division,
                ISNULL(RG.RegisteredFarmers, 0) AS RegisteredFarmers,
                ISNULL(RG.RegisteredExtent_Acres, 0) AS RegisteredExtent_Acres,
                ISNULL(RG.StandingBalanceArea_Acres, 0) AS StandingBalanceArea_Acres,
                ISNULL(WG.CaneCrushed_Tonnes, 0) AS CaneCrushed_Tonnes,
                ROUND(ISNULL(PL.PlotwiseCrushed_Tonnes, 0) / NULLIF(ISNULL(PL.PlotwiseExtent_Acres, 0), 0), 2) AS AvgYield_TonnesPerAcre,
                ISNULL(WG.WeighmentTrips, 0) AS WeighmentTrips
            FROM KeysCTE AS K
            LEFT JOIN RegCTE AS RG ON K.UnitCode = RG.UnitCode AND K.Division = RG.Division
            LEFT JOIN WgtCTE AS WG ON K.UnitCode = WG.UnitCode AND K.Division = WG.Division
            LEFT JOIN PltCTE AS PL ON K.UnitCode = PL.UnitCode AND K.Division = PL.Division
            ORDER BY Unit ASC, CaneCrushed_Tonnes DESC, RegisteredExtent_Acres DESC
        """)

        monthly_sql = text(f"""
            WITH RegMonth AS (
                SELECT
                    CONVERT(CHAR(7), R.RegisteredDate, 120) AS PeriodMonth,
                    ROUND(ISNULL(SUM(R.Extent), 0), 2) AS RegisteredExtent_Acres
                FROM dbo.MIS_CMS_Registration AS R
                WHERE R.RegisteredDate >= :start_date AND R.RegisteredDate < :end_date {reg_extra}
                GROUP BY CONVERT(CHAR(7), R.RegisteredDate, 120)
            ),
            WgtMonth AS (
                SELECT
                    CONVERT(CHAR(7), W.WeighmentDate, 120) AS PeriodMonth,
                    ROUND(ISNULL(SUM(W.NetWeight), 0), 2) AS CaneCrushed_Tonnes
                FROM dbo.mis_cms_weighment AS W
                WHERE W.WeighmentDate >= :start_date AND W.WeighmentDate < :end_date {wgt_extra}
                GROUP BY CONVERT(CHAR(7), W.WeighmentDate, 120)
            ),
            AllMonths AS (
                SELECT PeriodMonth FROM RegMonth
                UNION
                SELECT PeriodMonth FROM WgtMonth
            )
            SELECT
                M.PeriodMonth,
                ISNULL(R.RegisteredExtent_Acres, 0) AS RegisteredExtent_Acres,
                ISNULL(W.CaneCrushed_Tonnes, 0) AS CaneCrushed_Tonnes
            FROM AllMonths AS M
            LEFT JOIN RegMonth AS R ON M.PeriodMonth = R.PeriodMonth
            LEFT JOIN WgtMonth AS W ON M.PeriodMonth = W.PeriodMonth
            ORDER BY M.PeriodMonth ASC
        """)

        unit_chart_sql = text(f"""
            SELECT
                {_unit_case_sql('W.Location_cd')} AS Unit,
                ROUND(ISNULL(SUM(W.NetWeight), 0), 2) AS CaneCrushed_Tonnes
            FROM dbo.mis_cms_weighment AS W
            WHERE W.WeighmentDate >= :start_date AND W.WeighmentDate < :end_date {wgt_extra}
            GROUP BY LTRIM(RTRIM(W.Location_cd))
            ORDER BY CaneCrushed_Tonnes DESC
        """)

        with self.engine.connect() as conn:
            kpi_row = dict(conn.execute(kpi_sql, params).fetchone()._mapping)
            rows = [dict(r._mapping) for r in conn.execute(breakdown_sql, params).fetchall()]
            monthly_rows = [dict(r._mapping) for r in conn.execute(monthly_sql, params).fetchall()]
            unit_rows = [dict(r._mapping) for r in conn.execute(unit_chart_sql, params).fetchall()]
            exec_data = self._build_executive_summary_and_trends(
                conn, params, unit_upper, division_clean, start_year, start_month, end_year, end_month
            )

        kpi_clean = sanitize_data_for_json([kpi_row])[0]
        rows_clean = sanitize_data_for_json(rows)
        monthly_clean = _pad_monthly_rows(
            sanitize_data_for_json(monthly_rows),
            start_year,
            start_month,
            end_year,
            end_month,
            ("RegisteredExtent_Acres", "CaneCrushed_Tonnes"),
        )
        unit_clean = sanitize_data_for_json(unit_rows)

        charts = []
        if monthly_clean:
            charts.append(
                {
                    "title": "Monthly Cane Crushed Trend",
                    "visualization": {
                        "type": "line",
                        "title": "Monthly Cane Crushed (Tonnes)",
                        "xKey": "PeriodMonth",
                        "yKey": "CaneCrushed_Tonnes",
                        "yAxisLabel": "Cane Crushed",
                        "unit": "Tonnes",
                        "suggestedTypes": ["line", "bar", "table"],
                    },
                    "data": monthly_clean,
                    "columns": ["PeriodMonth", "CaneCrushed_Tonnes", "RegisteredExtent_Acres"],
                }
            )
        if unit_clean:
            charts.append(
                {
                    "title": "Unit-wise Cane Crushed",
                    "visualization": {
                        "type": "bar",
                        "title": "Cane Crushed by Factory Unit",
                        "xKey": "Unit",
                        "yKey": "CaneCrushed_Tonnes",
                        "yAxisLabel": "Cane Crushed",
                        "unit": "Tonnes",
                        "isComparison": True,
                        "suggestedTypes": ["bar", "doughnut", "table"],
                    },
                    "data": unit_clean,
                    "columns": ["Unit", "CaneCrushed_Tonnes"],
                }
            )

        kpis = [
            {"key": "RegisteredFarmers", "label": "Registered Farmers", "value": kpi_clean.get("RegisteredFarmers") or 0, "unit": "Farmers", "is_integer": True},
            {"key": "RegisteredExtent_Acres", "label": "Registered Extent", "value": kpi_clean.get("RegisteredExtent_Acres") or 0, "unit": "Acres"},
            {"key": "StandingBalanceArea_Acres", "label": "Standing Balance Area", "value": kpi_clean.get("StandingBalanceArea_Acres") or 0, "unit": "Acres"},
            {"key": "CaneCrushed_Tonnes", "label": "Cane Crushed", "value": kpi_clean.get("CaneCrushed_Tonnes") or 0, "unit": "Tonnes"},
            {"key": "AverageYield_TonnesPerAcre", "label": "Average Yield", "value": kpi_clean.get("AverageYield_TonnesPerAcre") or 0, "unit": "T/Acre"},
            {"key": "WeighmentTrips", "label": "Weighment Trips", "value": kpi_clean.get("WeighmentTrips") or 0, "unit": "Trips", "is_integer": True},
        ]

        return {
            "success": True,
            "report_type": "overview",
            "report_title": "Overview Report",
            "filters": {
                "unit": unit_upper,
                "division": division_clean,
                "start_year": start_year,
                "start_month": start_month,
                "end_year": end_year,
                "end_month": end_month,
            },
            "executive_kpis": exec_data["executive_kpis"],
            "executive_charts": exec_data["executive_charts"],
            "kpis": kpis,
            "charts": charts,
            "columns": [
                "Unit",
                "Division",
                "RegisteredFarmers",
                "RegisteredExtent_Acres",
                "StandingBalanceArea_Acres",
                "CaneCrushed_Tonnes",
                "AvgYield_TonnesPerAcre",
                "WeighmentTrips",
            ],
            "rows": rows_clean,
            "row_count": len(rows_clean),
        }

    def _run_cane_review_report(
        self,
        params: dict[str, Any],
        unit_upper: str,
        division_clean: str,
        start_year: int,
        start_month: int,
        end_year: int,
        end_month: int,
    ) -> dict[str, Any]:
        reg_extra = self._where_filters(unit_upper, division_clean, "R.location_cd", "R.division")
        tgt_extra = self._where_filters(unit_upper, division_clean, "T.Location_CD", "T.division_name")

        kpi_sql = text(f"""
            SELECT
                (SELECT COUNT(DISTINCT R.PlotM_UID)
                 FROM dbo.MIS_CMS_Registration AS R
                 WHERE R.RegisteredDate >= :start_date AND R.RegisteredDate < :end_date {reg_extra}) AS RegisteredPlots,
                (SELECT COUNT(DISTINCT R.RyotM_UID)
                 FROM dbo.MIS_CMS_Registration AS R
                 WHERE R.RegisteredDate >= :start_date AND R.RegisteredDate < :end_date {reg_extra}) AS RegisteredFarmers,
                (SELECT ROUND(ISNULL(SUM(R.Extent), 0), 2)
                 FROM dbo.MIS_CMS_Registration AS R
                 WHERE R.RegisteredDate >= :start_date AND R.RegisteredDate < :end_date {reg_extra}) AS TotalRegisteredExtent_Acres,
                (SELECT ROUND(ISNULL(SUM(CASE WHEN R.PlantRatoon = 'P' THEN R.Extent ELSE 0 END), 0), 2)
                 FROM dbo.MIS_CMS_Registration AS R
                 WHERE R.RegisteredDate >= :start_date AND R.RegisteredDate < :end_date {reg_extra}) AS PlantExtent_Acres,
                (SELECT ROUND(ISNULL(SUM(CASE WHEN R.PlantRatoon LIKE 'R%' THEN R.Extent ELSE 0 END), 0), 2)
                 FROM dbo.MIS_CMS_Registration AS R
                 WHERE R.RegisteredDate >= :start_date AND R.RegisteredDate < :end_date {reg_extra}) AS RatoonExtent_Acres,
                (SELECT ROUND(ISNULL(SUM(CASE WHEN R.Dripflag = 1 THEN R.Extent ELSE 0 END), 0), 2)
                 FROM dbo.MIS_CMS_Registration AS R
                 WHERE R.RegisteredDate >= :start_date AND R.RegisteredDate < :end_date {reg_extra}) AS DripExtent_Acres,
                (SELECT ROUND(ISNULL(SUM(CASE
                    WHEN R.PlotOverDate = '1900-01-01' OR R.PlotOverDate IS NULL OR R.PlotOverDate > CAST(GETDATE() AS DATE)
                    THEN R.Extent ELSE 0 END), 0), 2)
                 FROM dbo.MIS_CMS_Registration AS R
                 WHERE R.RegisteredDate >= :start_date AND R.RegisteredDate < :end_date {reg_extra}) AS StandingBalanceArea_Acres,
                (SELECT ROUND(ISNULL(SUM(ISNULL(T.Plant_extent, 0) + ISNULL(T.Ratoon_extent, 0)), 0), 2)
                 FROM dbo.MIS_CMS_Target_data AS T
                 WHERE T.Target_Date >= :start_date AND T.Target_Date < :end_date {tgt_extra}) AS TargetExtent_Acres
        """)

        breakdown_sql = text(f"""
            WITH RegCTE AS (
                SELECT
                    LTRIM(RTRIM(R.location_cd)) AS UnitCode,
                    ISNULL(NULLIF(LTRIM(RTRIM(R.division)), ''), 'UNASSIGNED') AS Division,
                    COUNT(DISTINCT R.PlotM_UID) AS RegisteredPlots,
                    COUNT(DISTINCT R.RyotM_UID) AS RegisteredFarmers,
                    ROUND(ISNULL(SUM(CASE WHEN R.PlantRatoon = 'P' THEN R.Extent ELSE 0 END), 0), 2) AS PlantExtent_Acres,
                    ROUND(ISNULL(SUM(CASE WHEN R.PlantRatoon LIKE 'R%' THEN R.Extent ELSE 0 END), 0), 2) AS RatoonExtent_Acres,
                    ROUND(ISNULL(SUM(R.Extent), 0), 2) AS TotalRegisteredExtent_Acres,
                    ROUND(ISNULL(SUM(CASE WHEN R.Dripflag = 1 THEN R.Extent ELSE 0 END), 0), 2) AS DripExtent_Acres,
                    ROUND(ISNULL(SUM(CASE
                        WHEN R.PlotOverDate > '1900-01-01' AND R.PlotOverDate <= CAST(GETDATE() AS DATE)
                        THEN R.Extent ELSE 0 END), 0), 2) AS HarvestedExtent_Acres,
                    ROUND(ISNULL(SUM(CASE
                        WHEN R.PlotOverDate = '1900-01-01' OR R.PlotOverDate IS NULL OR R.PlotOverDate > CAST(GETDATE() AS DATE)
                        THEN R.Extent ELSE 0 END), 0), 2) AS StandingBalanceArea_Acres
                FROM dbo.MIS_CMS_Registration AS R
                WHERE R.RegisteredDate >= :start_date AND R.RegisteredDate < :end_date {reg_extra}
                GROUP BY LTRIM(RTRIM(R.location_cd)), ISNULL(NULLIF(LTRIM(RTRIM(R.division)), ''), 'UNASSIGNED')
            ),
            TgtCTE AS (
                SELECT
                    LTRIM(RTRIM(T.Location_CD)) AS UnitCode,
                    ISNULL(NULLIF(LTRIM(RTRIM(T.division_name)), ''), 'UNASSIGNED') AS Division,
                    ROUND(ISNULL(SUM(ISNULL(T.Plant_extent, 0) + ISNULL(T.Ratoon_extent, 0)), 0), 2) AS TargetExtent_Acres
                FROM dbo.MIS_CMS_Target_data AS T
                WHERE T.Target_Date >= :start_date AND T.Target_Date < :end_date {tgt_extra}
                GROUP BY LTRIM(RTRIM(T.Location_CD)), ISNULL(NULLIF(LTRIM(RTRIM(T.division_name)), ''), 'UNASSIGNED')
            )
            SELECT
                {_unit_case_sql('COALESCE(RG.UnitCode, TG.UnitCode)')} AS Unit,
                COALESCE(RG.Division, TG.Division) AS Division,
                ISNULL(TG.TargetExtent_Acres, 0) AS TargetExtent_Acres,
                ISNULL(RG.RegisteredPlots, 0) AS RegisteredPlots,
                ISNULL(RG.RegisteredFarmers, 0) AS RegisteredFarmers,
                ISNULL(RG.PlantExtent_Acres, 0) AS PlantExtent_Acres,
                ISNULL(RG.RatoonExtent_Acres, 0) AS RatoonExtent_Acres,
                ISNULL(RG.TotalRegisteredExtent_Acres, 0) AS TotalRegisteredExtent_Acres,
                ISNULL(RG.DripExtent_Acres, 0) AS DripExtent_Acres,
                ISNULL(RG.HarvestedExtent_Acres, 0) AS HarvestedExtent_Acres,
                ISNULL(RG.StandingBalanceArea_Acres, 0) AS StandingBalanceArea_Acres
            FROM RegCTE AS RG
            FULL OUTER JOIN TgtCTE AS TG ON RG.UnitCode = TG.UnitCode AND RG.Division = TG.Division
            ORDER BY Unit ASC, TotalRegisteredExtent_Acres DESC
        """)

        monthly_sql = text(f"""
            SELECT
                CONVERT(CHAR(7), R.RegisteredDate, 120) AS PeriodMonth,
                ROUND(ISNULL(SUM(CASE WHEN R.PlantRatoon = 'P' THEN R.Extent ELSE 0 END), 0), 2) AS PlantExtent_Acres,
                ROUND(ISNULL(SUM(CASE WHEN R.PlantRatoon LIKE 'R%' THEN R.Extent ELSE 0 END), 0), 2) AS RatoonExtent_Acres,
                ROUND(ISNULL(SUM(R.Extent), 0), 2) AS TotalRegisteredExtent_Acres
            FROM dbo.MIS_CMS_Registration AS R
            WHERE R.RegisteredDate >= :start_date AND R.RegisteredDate < :end_date {reg_extra}
            GROUP BY CONVERT(CHAR(7), R.RegisteredDate, 120)
            ORDER BY PeriodMonth ASC
        """)

        with self.engine.connect() as conn:
            kpi_row = dict(conn.execute(kpi_sql, params).fetchone()._mapping)
            rows = [dict(r._mapping) for r in conn.execute(breakdown_sql, params).fetchall()]
            monthly_rows = [dict(r._mapping) for r in conn.execute(monthly_sql, params).fetchall()]
            review_abstract_data = self._build_area_abstract_and_progress(
                conn, params, unit_upper, division_clean, start_year, start_month, end_year, end_month
            )
            exec_data = self._build_executive_summary_and_trends(
                conn, params, unit_upper, division_clean, start_year, start_month, end_year, end_month,
                area_abstract=review_abstract_data["area_abstract"]
            )

        kpi_clean = sanitize_data_for_json([kpi_row])[0]
        rows_clean = sanitize_data_for_json(rows)
        monthly_clean = _pad_monthly_rows(
            sanitize_data_for_json(monthly_rows),
            start_year,
            start_month,
            end_year,
            end_month,
            ("PlantExtent_Acres", "RatoonExtent_Acres", "TotalRegisteredExtent_Acres"),
        )

        charts = []
        if monthly_clean:
            charts.append(
                {
                    "title": "Monthly Plant vs Ratoon Registration Extent",
                    "visualization": {
                        "type": "grouped_bar",
                        "title": "Monthly Plant vs Ratoon Extent (Acres)",
                        "xKey": "PeriodMonth",
                        "yKeys": ["PlantExtent_Acres", "RatoonExtent_Acres"],
                        "unit": "Acres",
                        "suggestedTypes": ["grouped_bar", "stacked_bar", "line", "table"],
                    },
                    "data": monthly_clean,
                    "columns": ["PeriodMonth", "PlantExtent_Acres", "RatoonExtent_Acres", "TotalRegisteredExtent_Acres"],
                }
            )
            charts.append(
                {
                    "title": "Monthly Total Registered Extent Trend",
                    "visualization": {
                        "type": "line",
                        "title": "Total Registered Cane Extent Over Period",
                        "xKey": "PeriodMonth",
                        "yKey": "TotalRegisteredExtent_Acres",
                        "yAxisLabel": "Registered Extent",
                        "unit": "Acres",
                        "suggestedTypes": ["line", "bar", "table"],
                    },
                    "data": monthly_clean,
                    "columns": ["PeriodMonth", "TotalRegisteredExtent_Acres"],
                }
            )

        kpis = [
            {"key": "TotalRegisteredExtent_Acres", "label": "Registered Extent", "value": kpi_clean.get("TotalRegisteredExtent_Acres") or 0, "unit": "Acres"},
            {"key": "TargetExtent_Acres", "label": "Target Extent", "value": kpi_clean.get("TargetExtent_Acres") or 0, "unit": "Acres"},
            {"key": "PlantExtent_Acres", "label": "Plant Cane Extent", "value": kpi_clean.get("PlantExtent_Acres") or 0, "unit": "Acres"},
            {"key": "RatoonExtent_Acres", "label": "Ratoon Cane Extent", "value": kpi_clean.get("RatoonExtent_Acres") or 0, "unit": "Acres"},
            {"key": "StandingBalanceArea_Acres", "label": "Standing Balance Area", "value": kpi_clean.get("StandingBalanceArea_Acres") or 0, "unit": "Acres"},
            {"key": "DripExtent_Acres", "label": "Drip Irrigated Extent", "value": kpi_clean.get("DripExtent_Acres") or 0, "unit": "Acres"},
        ]

        return {
            "success": True,
            "report_type": "cane_review",
            "report_title": "Cane Review Report",
            "filters": {
                "unit": unit_upper,
                "division": division_clean,
                "start_year": start_year,
                "start_month": start_month,
                "end_year": end_year,
                "end_month": end_month,
            },
            "executive_kpis": exec_data["executive_kpis"],
            "executive_charts": exec_data["executive_charts"],
            "area_abstract": review_abstract_data["area_abstract"],
            "calculated_table": review_abstract_data.get("calculated_table"),
            "registration_progress": review_abstract_data["registration_progress"],
            "kpis": kpis,
            "charts": charts,
            "columns": [
                "Unit",
                "Division",
                "TargetExtent_Acres",
                "RegisteredPlots",
                "RegisteredFarmers",
                "PlantExtent_Acres",
                "RatoonExtent_Acres",
                "TotalRegisteredExtent_Acres",
                "DripExtent_Acres",
                "HarvestedExtent_Acres",
                "StandingBalanceArea_Acres",
            ],
            "rows": rows_clean,
            "row_count": len(rows_clean),
        }

    def _run_cane_harvest_report(
        self,
        params: dict[str, Any],
        unit_upper: str,
        division_clean: str,
        start_year: int,
        start_month: int,
        end_year: int,
        end_month: int,
    ) -> dict[str, Any]:
        plt_extra = self._where_filters(unit_upper, division_clean, "P.Location_cd", "P.Division_Name")
        wgt_extra = self._where_filters(unit_upper, division_clean, "W.Location_cd", "W.division")

        kpi_sql = text(f"""
            SELECT
                (SELECT COUNT(DISTINCT P.PlotNo)
                 FROM dbo.MIS_CMS_Plotwise_Supply AS P
                 WHERE P.PlotOverDate >= :start_date AND P.PlotOverDate < :end_date {plt_extra}) AS HarvestedPlots,
                (SELECT ROUND(ISNULL(SUM(P.Extent), 0), 2)
                 FROM dbo.MIS_CMS_Plotwise_Supply AS P
                 WHERE P.PlotOverDate >= :start_date AND P.PlotOverDate < :end_date {plt_extra}) AS HarvestedExtent_Acres,
                (SELECT ROUND(ISNULL(SUM(P.Crushed_Qty), 0), 2)
                 FROM dbo.MIS_CMS_Plotwise_Supply AS P
                 WHERE P.PlotOverDate >= :start_date AND P.PlotOverDate < :end_date {plt_extra}) AS CrushedQty_Tonnes,
                (SELECT ROUND(ISNULL(SUM(P.Diverted_Qty), 0), 2)
                 FROM dbo.MIS_CMS_Plotwise_Supply AS P
                 WHERE P.PlotOverDate >= :start_date AND P.PlotOverDate < :end_date {plt_extra}) AS DivertedQty_Tonnes,
                (SELECT ROUND(ISNULL(SUM(P.Setts_Qty), 0), 2)
                 FROM dbo.MIS_CMS_Plotwise_Supply AS P
                 WHERE P.PlotOverDate >= :start_date AND P.PlotOverDate < :end_date {plt_extra}) AS SettsQty_Tonnes,
                (SELECT ROUND(SUM(ISNULL(P.Crushed_Qty, 0)) / NULLIF(SUM(ISNULL(P.Extent, 0)), 0), 2)
                 FROM dbo.MIS_CMS_Plotwise_Supply AS P
                 WHERE P.PlotOverDate >= :start_date AND P.PlotOverDate < :end_date {plt_extra}) AS AverageYield_TonnesPerAcre,
                (SELECT COUNT(DISTINCT CASE WHEN P.Harvester_flag = 'H' THEN P.PlotNo END)
                 FROM dbo.MIS_CMS_Plotwise_Supply AS P
                 WHERE P.PlotOverDate >= :start_date AND P.PlotOverDate < :end_date {plt_extra}) AS MechanizedPlots,
                (SELECT ROUND(ISNULL(SUM(W.NetWeight), 0), 2)
                 FROM dbo.mis_cms_weighment AS W
                 WHERE W.WeighmentDate >= :start_date AND W.WeighmentDate < :end_date {wgt_extra}) AS WeighmentNetWeight_Tonnes
        """)

        breakdown_sql = text(f"""
            WITH PltCTE AS (
                SELECT
                    LTRIM(RTRIM(P.Location_cd)) AS UnitCode,
                    ISNULL(NULLIF(LTRIM(RTRIM(P.Division_Name)), ''), 'UNASSIGNED') AS Division,
                    COUNT(DISTINCT P.PlotNo) AS HarvestedPlots,
                    ROUND(ISNULL(SUM(P.Extent), 0), 2) AS HarvestedExtent_Acres,
                    ROUND(ISNULL(SUM(P.Crushed_Qty), 0), 2) AS CrushedQty_Tonnes,
                    ROUND(ISNULL(SUM(P.Diverted_Qty), 0), 2) AS DivertedQty_Tonnes,
                    ROUND(ISNULL(SUM(P.Setts_Qty), 0), 2) AS SettsQty_Tonnes,
                    ROUND(ISNULL(SUM(P.Total_Qty), 0), 2) AS TotalDisposedQty_Tonnes,
                    ROUND(SUM(ISNULL(P.Crushed_Qty, 0)) / NULLIF(SUM(ISNULL(P.Extent, 0)), 0), 2) AS AvgYield_TonnesPerAcre,
                    COUNT(DISTINCT CASE WHEN P.Harvester_flag = 'H' THEN P.PlotNo END) AS MechanizedPlots,
                    COUNT(DISTINCT CASE WHEN P.Harvester_flag = 'M' THEN P.PlotNo END) AS ManualPlots
                FROM dbo.MIS_CMS_Plotwise_Supply AS P
                WHERE P.PlotOverDate >= :start_date AND P.PlotOverDate < :end_date {plt_extra}
                GROUP BY LTRIM(RTRIM(P.Location_cd)), ISNULL(NULLIF(LTRIM(RTRIM(P.Division_Name)), ''), 'UNASSIGNED')
            ),
            WgtCTE AS (
                SELECT
                    LTRIM(RTRIM(W.Location_cd)) AS UnitCode,
                    ISNULL(NULLIF(LTRIM(RTRIM(W.division)), ''), 'UNASSIGNED') AS Division,
                    ROUND(ISNULL(SUM(W.NetWeight), 0), 2) AS WeighmentNetWeight_Tonnes,
                    ROUND(ISNULL(SUM(CASE WHEN W.BurntCane = 1 THEN W.NetWeight ELSE 0 END), 0), 2) AS BurntCane_Tonnes
                FROM dbo.mis_cms_weighment AS W
                WHERE W.WeighmentDate >= :start_date AND W.WeighmentDate < :end_date {wgt_extra}
                GROUP BY LTRIM(RTRIM(W.Location_cd)), ISNULL(NULLIF(LTRIM(RTRIM(W.division)), ''), 'UNASSIGNED')
            ),
            KeysCTE AS (
                SELECT UnitCode, Division FROM PltCTE
                UNION
                SELECT UnitCode, Division FROM WgtCTE
            )
            SELECT
                {_unit_case_sql('K.UnitCode')} AS Unit,
                K.Division,
                ISNULL(PL.HarvestedPlots, 0) AS HarvestedPlots,
                ISNULL(PL.HarvestedExtent_Acres, 0) AS HarvestedExtent_Acres,
                ISNULL(PL.CrushedQty_Tonnes, 0) AS CrushedQty_Tonnes,
                ISNULL(PL.DivertedQty_Tonnes, 0) AS DivertedQty_Tonnes,
                ISNULL(PL.SettsQty_Tonnes, 0) AS SettsQty_Tonnes,
                ISNULL(PL.TotalDisposedQty_Tonnes, 0) AS TotalDisposedQty_Tonnes,
                ISNULL(PL.AvgYield_TonnesPerAcre, 0) AS AvgYield_TonnesPerAcre,
                ISNULL(PL.MechanizedPlots, 0) AS MechanizedPlots,
                ISNULL(PL.ManualPlots, 0) AS ManualPlots,
                ISNULL(WG.WeighmentNetWeight_Tonnes, 0) AS WeighmentNetWeight_Tonnes,
                ISNULL(WG.BurntCane_Tonnes, 0) AS BurntCane_Tonnes
            FROM KeysCTE AS K
            LEFT JOIN PltCTE AS PL ON K.UnitCode = PL.UnitCode AND K.Division = PL.Division
            LEFT JOIN WgtCTE AS WG ON K.UnitCode = WG.UnitCode AND K.Division = WG.Division
            ORDER BY Unit ASC, CrushedQty_Tonnes DESC, WeighmentNetWeight_Tonnes DESC
        """)

        monthly_sql = text(f"""
            SELECT
                CONVERT(CHAR(7), P.PlotOverDate, 120) AS PeriodMonth,
                ROUND(ISNULL(SUM(P.Crushed_Qty), 0), 2) AS CrushedQty_Tonnes,
                ROUND(ISNULL(SUM(P.Extent), 0), 2) AS HarvestedExtent_Acres,
                ROUND(SUM(ISNULL(P.Crushed_Qty, 0)) / NULLIF(SUM(ISNULL(P.Extent, 0)), 0), 2) AS AvgYield_TonnesPerAcre
            FROM dbo.MIS_CMS_Plotwise_Supply AS P
            WHERE P.PlotOverDate >= :start_date AND P.PlotOverDate < :end_date {plt_extra}
            GROUP BY CONVERT(CHAR(7), P.PlotOverDate, 120)
            ORDER BY PeriodMonth ASC
        """)

        with self.engine.connect() as conn:
            kpi_row = dict(conn.execute(kpi_sql, params).fetchone()._mapping)
            rows = [dict(r._mapping) for r in conn.execute(breakdown_sql, params).fetchall()]
            monthly_rows = [dict(r._mapping) for r in conn.execute(monthly_sql, params).fetchall()]
            exec_data = self._build_executive_summary_and_trends(
                conn, params, unit_upper, division_clean, start_year, start_month, end_year, end_month
            )
            harvest_sections = self._build_cane_harvest_overview_and_registration(
                conn,
                params,
                unit_upper,
                division_clean,
                start_year,
                start_month,
                end_year,
                end_month,
            )

        kpi_clean = sanitize_data_for_json([kpi_row])[0]
        rows_clean = sanitize_data_for_json(rows)
        monthly_clean = _pad_monthly_rows(
            sanitize_data_for_json(monthly_rows),
            start_year,
            start_month,
            end_year,
            end_month,
            ("CrushedQty_Tonnes", "HarvestedExtent_Acres", "AvgYield_TonnesPerAcre"),
        )

        charts = []
        if monthly_clean:
            charts.append(
                {
                    "title": "Monthly Harvested Cane Crushed",
                    "visualization": {
                        "type": "bar",
                        "title": "Monthly Plotwise Cane Crushed (Tonnes)",
                        "xKey": "PeriodMonth",
                        "yKey": "CrushedQty_Tonnes",
                        "yAxisLabel": "Crushed Qty",
                        "unit": "Tonnes",
                        "suggestedTypes": ["bar", "line", "table"],
                    },
                    "data": monthly_clean,
                    "columns": ["PeriodMonth", "CrushedQty_Tonnes", "HarvestedExtent_Acres"],
                }
            )
            charts.append(
                {
                    "title": "Monthly Average Cane Yield",
                    "visualization": {
                        "type": "line",
                        "title": "Monthly Average Yield (Tonnes/Acre)",
                        "xKey": "PeriodMonth",
                        "yKey": "AvgYield_TonnesPerAcre",
                        "yAxisLabel": "Avg Yield",
                        "unit": "Tonnes/Acre",
                        "suggestedTypes": ["line", "bar", "table"],
                    },
                    "data": monthly_clean,
                    "columns": ["PeriodMonth", "AvgYield_TonnesPerAcre"],
                }
            )

        kpis = [
            {"key": "HarvestedPlots", "label": "Harvested Plots", "value": kpi_clean.get("HarvestedPlots") or 0, "unit": "Plots", "is_integer": True},
            {"key": "HarvestedExtent_Acres", "label": "Harvested Extent", "value": kpi_clean.get("HarvestedExtent_Acres") or 0, "unit": "Acres"},
            {"key": "CrushedQty_Tonnes", "label": "Plotwise Crushed Qty", "value": kpi_clean.get("CrushedQty_Tonnes") or 0, "unit": "Tonnes"},
            {"key": "AverageYield_TonnesPerAcre", "label": "Average Yield", "value": kpi_clean.get("AverageYield_TonnesPerAcre") or 0, "unit": "T/Acre"},
            {"key": "MechanizedPlots", "label": "Mechanized Plots", "value": kpi_clean.get("MechanizedPlots") or 0, "unit": "Plots", "is_integer": True},
            {"key": "WeighmentNetWeight_Tonnes", "label": "Weighbridge Receipts", "value": kpi_clean.get("WeighmentNetWeight_Tonnes") or 0, "unit": "Tonnes"},
        ]

        return {
            "success": True,
            "report_type": "cane_harvest",
            "report_title": "Cane Harvest Report",
            "filters": {
                "unit": unit_upper,
                "division": division_clean,
                "start_year": start_year,
                "start_month": start_month,
                "end_year": end_year,
                "end_month": end_month,
            },
            "executive_kpis": exec_data["executive_kpis"],
            "executive_charts": exec_data["executive_charts"],
            "harvest_kpis": harvest_sections["harvest_kpis"],
            "harvest_overview": harvest_sections["harvest_overview"],
            "registration_overview": harvest_sections["registration_overview"],
            "kpis": kpis,
            "charts": charts,
            "columns": [
                "Unit",
                "Division",
                "HarvestedPlots",
                "HarvestedExtent_Acres",
                "CrushedQty_Tonnes",
                "DivertedQty_Tonnes",
                "SettsQty_Tonnes",
                "TotalDisposedQty_Tonnes",
                "AvgYield_TonnesPerAcre",
                "MechanizedPlots",
                "ManualPlots",
                "WeighmentNetWeight_Tonnes",
                "BurntCane_Tonnes",
            ],
            "rows": rows_clean,
            "row_count": len(rows_clean),
        }
