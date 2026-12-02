"""
Executive Business Analytics Service for Sakthi Sugars AI Portal.
Computes live, database-driven analytics from SQL Server (MIS_AI) and verified
Annual Report recovery benchmarks for the Analytics workspace.
"""

from datetime import date, datetime, timedelta
from decimal import Decimal
import logging
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Engine

from business.filter_service import FilterResolutionService
from knowledge_base.analytics_kb import (
    ANALYTICS_FINANCING_CASE_SQL,
    ANALYTICS_FINANCING_ORDER,
    ANALYTICS_KNOWLEDGE_BASE,
    ANALYTICS_MONTH_ABBR,
    ANALYTICS_PERIOD_PRESETS,
    ANALYTICS_SOURCE_NOTES,
    ANALYTICS_UNIT_LABELS,
    ANALYTICS_UNIT_SHORT_LABELS,
    get_analytics_annual_recovery_map,
    resolve_analytics_date_window,
)

logger = logging.getLogger(__name__)


def _sanitize_nested(value: Any) -> Any:
    """Recursively convert Decimals and date/datetime objects to JSON-safe Python primitives."""
    if isinstance(value, Decimal):
        return int(value) if value % 1 == 0 else float(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, dict):
        return {k: _sanitize_nested(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_sanitize_nested(v) for v in value]
    return value


def _f(val: Any, decimals: int = 2) -> float:
    if val is None:
        return 0.0
    try:
        return round(float(val), decimals)
    except (TypeError, ValueError):
        return 0.0


def _i(val: Any) -> int:
    if val is None:
        return 0
    try:
        return int(round(float(val)))
    except (TypeError, ValueError):
        return 0


def _pct(num: float, den: float, decimals: int = 1) -> float:
    if not den or den <= 0:
        return 0.0
    return round((num / den) * 100.0, decimals)


def _season_label(season: int) -> str:
    return f"{season}–{str(season + 1)[-2:]}"


def _format_cr(rupees: float) -> float:
    return round(rupees / 10_000_000.0, 2)


def _format_date_label(dt: date | datetime | None) -> str:
    if not dt:
        return ""
    return f"{ANALYTICS_MONTH_ABBR[dt.month]} {dt.year}"


class AnalyticsService:
    """
    Provides filter metadata and live SQL Server business performance analytics
    governed by ANALYTICS_KNOWLEDGE_BASE ('analytics'), covering Season Progress,
    Target Achievement, Crushing/Yield Trends, Conversion Funnel, Key Insights,
    Target vs Actual, Division Ranking, Balance Area & Disposal Type,
    Multi-Season Comparison, Variety Performance, and Crop Loan & Ops Spend Overview.
    """

    knowledge_base = ANALYTICS_KNOWLEDGE_BASE

    def __init__(
        self,
        engine: Engine | None = None,
        filter_service: FilterResolutionService | None = None,
    ):
        self.engine = engine
        self.filter_service = filter_service

    # ------------------------------------------------------------------
    # Filter Metadata
    # ------------------------------------------------------------------

    def get_analytics_filters(self) -> dict[str, Any]:
        """Load available seasons, financial years, units, divisions, and months from MIS_AI."""
        if self.engine is None:
            raise RuntimeError("SQL Server database engine is not configured.")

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
        ] or [{"label": "All Units", "value": "ALL", "code": "ALL", "is_all": True}]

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
                        "unit_name": d.get("unit_name", ANALYTICS_UNIT_LABELS.get(u_code, u_code)),
                        "is_all": False,
                    }
                )

        with self.engine.connect() as conn:
            wgt_seasons = {
                int(r[0])
                for r in conn.execute(
                    text("SELECT DISTINCT CAST(wgt_season AS INT) FROM dbo.mis_cms_weighment WHERE wgt_season IS NOT NULL")
                ).fetchall()
                if r[0]
            }
            reg_seasons = {
                int(r[0])
                for r in conn.execute(
                    text("SELECT DISTINCT CAST(season AS INT) FROM dbo.MIS_CMS_Registration WHERE season IS NOT NULL AND season >= 2022")
                ).fetchall()
                if r[0]
            }
            plot_seasons = {
                int(r[0])
                for r in conn.execute(
                    text("SELECT DISTINCT TRY_CAST(season AS INT) FROM dbo.MIS_CMS_Plotwise_Supply WHERE season IS NOT NULL")
                ).fetchall()
                if r[0]
            }
            fy_rows = conn.execute(
                text("""
                    SELECT DISTINCT CAST(FinancialYear AS INT) AS fy
                    FROM dbo.Trn_Date_Mst
                    WHERE FinancialYear IS NOT NULL
                      AND Trn_Date >= (SELECT MIN(RegisteredDate) FROM dbo.MIS_CMS_Registration WHERE season >= 2022)
                      AND Trn_Date <= DATEADD(month, 6, (SELECT MAX(RegisteredDate) FROM dbo.MIS_CMS_Registration))
                    ORDER BY fy DESC
                """)
            ).fetchall()
            year_rows = conn.execute(
                text("""
                    SELECT DISTINCT yr FROM (
                        SELECT YEAR(RegisteredDate) AS yr FROM dbo.MIS_CMS_Registration WHERE RegisteredDate IS NOT NULL AND season >= 2022
                        UNION
                        SELECT YEAR(WeighmentDate) AS yr FROM dbo.mis_cms_weighment WHERE WeighmentDate IS NOT NULL
                    ) AS y
                    WHERE yr IS NOT NULL
                    ORDER BY yr ASC
                """)
            ).fetchall()

        all_seasons = sorted(wgt_seasons | reg_seasons | plot_seasons, reverse=True)
        # Default to the latest season with active crushing/supply data (e.g. 2025)
        default_season = max(wgt_seasons) if wgt_seasons else (all_seasons[0] if all_seasons else 2025)

        seasons = []
        for s in all_seasons:
            has_crushing = s in wgt_seasons
            lbl = _season_label(s)
            if not has_crushing and s > default_season:
                lbl = f"{lbl} (Standing)"
            seasons.append(
                {
                    "value": s,
                    "label": lbl,
                    "has_crushing": has_crushing,
                    "is_default": s == default_season,
                }
            )

        financial_years = [{"value": "ALL", "label": "All (Match Season)"}]
        fy_seen: set[int] = set()
        for r in fy_rows:
            if r[0]:
                fy = int(r[0])
                fy_seen.add(fy)
                financial_years.append(
                    {
                        "value": str(fy),
                        "label": _season_label(fy),
                        "year": fy,
                        "is_default": fy == default_season,
                    }
                )

        years = [int(r[0]) for r in year_rows if r[0]]
        months = [{"value": m, "label": ANALYTICS_MONTH_ABBR[m]} for m in range(1, 13)]

        return _sanitize_nested(
            {
                "success": True,
                "default_season": default_season,
                "default_fy": default_season if default_season in fy_seen else (max(fy_seen) if fy_seen else default_season),
                "seasons": seasons,
                "financial_years": financial_years,
                "units": units,
                "divisions": divisions,
                "periods": ANALYTICS_PERIOD_PRESETS,
                "years": years,
                "months": months,
            }
        )

    # ------------------------------------------------------------------
    # Period & Filter Resolution Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _resolve_date_window(
        season: int,
        financial_year: str,
        period: str,
        start_year: int | None,
        start_month: int | None,
        end_year: int | None,
        end_month: int | None,
    ) -> tuple[date | None, date | None]:
        return resolve_analytics_date_window(
            season, financial_year, period, start_year, start_month, end_year, end_month
        )

    @staticmethod
    def _unit_div_clause(
        unit_upper: str,
        division_clean: str,
        unit_col: str,
        div_col: str | None,
    ) -> str:
        clauses = []
        if unit_upper != "ALL":
            clauses.append(f"LTRIM(RTRIM({unit_col})) = :unit_code")
        if division_clean.upper() != "ALL" and div_col:
            clauses.append(f"LTRIM(RTRIM({div_col})) = :division_name")
        return (" AND " + " AND ".join(clauses)) if clauses else ""

    @staticmethod
    def _date_clause(date_col: str, start_dt: date | None, end_dt: date | None) -> str:
        if start_dt and end_dt:
            return f" AND {date_col} >= :range_start AND {date_col} < :range_end"
        return ""

    @staticmethod
    def _season_clause(col: str, param_name: str, is_fy_mode: bool) -> str:
        return "1=1" if is_fy_mode else f"{col} = :{param_name}"

    @staticmethod
    def _quarter_defs(anchor_year: int, is_fy_mode: bool) -> list[dict[str, Any]]:
        if is_fy_mode:
            return [
                {"key": "Q1", "label": "Q1", "months": "Apr–Jun", "month_nums": {4, 5, 6}, "start": date(anchor_year, 4, 1), "end": date(anchor_year, 6, 30)},
                {"key": "Q2", "label": "Q2", "months": "Jul–Sep", "month_nums": {7, 8, 9}, "start": date(anchor_year, 7, 1), "end": date(anchor_year, 9, 30)},
                {"key": "Q3", "label": "Q3", "months": "Oct–Dec", "month_nums": {10, 11, 12}, "start": date(anchor_year, 10, 1), "end": date(anchor_year, 12, 31)},
                {"key": "Q4", "label": "Q4", "months": "Jan–Mar", "month_nums": {1, 2, 3}, "start": date(anchor_year + 1, 1, 1), "end": date(anchor_year + 1, 3, 31)},
            ]
        return [
            {"key": "Q1", "label": "Q1", "months": "Oct–Dec", "month_nums": {10, 11, 12}, "start": date(anchor_year, 10, 1), "end": date(anchor_year, 12, 31)},
            {"key": "Q2", "label": "Q2", "months": "Jan–Mar", "month_nums": {1, 2, 3}, "start": date(anchor_year + 1, 1, 1), "end": date(anchor_year + 1, 3, 31)},
            {"key": "Q3", "label": "Q3", "months": "Apr–Jun", "month_nums": {4, 5, 6}, "start": date(anchor_year + 1, 4, 1), "end": date(anchor_year + 1, 6, 30)},
            {"key": "Q4", "label": "Q4", "months": "Jul–Sep", "month_nums": {7, 8, 9}, "start": date(anchor_year + 1, 7, 1), "end": date(anchor_year + 1, 9, 30)},
        ]

    @staticmethod
    def _quarter_sql_expr(date_col: str, is_fy_mode: bool) -> str:
        if is_fy_mode:
            return (
                f"CASE "
                f"WHEN MONTH({date_col}) IN (4, 5, 6) THEN 1 "
                f"WHEN MONTH({date_col}) IN (7, 8, 9) THEN 2 "
                f"WHEN MONTH({date_col}) IN (10, 11, 12) THEN 3 "
                f"ELSE 4 END"
            )
        return (
            f"CASE "
            f"WHEN MONTH({date_col}) IN (10, 11, 12) THEN 1 "
            f"WHEN MONTH({date_col}) IN (1, 2, 3) THEN 2 "
            f"WHEN MONTH({date_col}) IN (4, 5, 6) THEN 3 "
            f"ELSE 4 END"
        )

    # ------------------------------------------------------------------
    # Main Analytics Overview Aggregator
    # ------------------------------------------------------------------

    def get_analytics_overview(
        self,
        season: int = 2025,
        financial_year: str = "ALL",
        unit: str = "ALL",
        division: str = "ALL",
        period: str = "FULL",
        start_year: int | None = None,
        start_month: int | None = None,
        end_year: int | None = None,
        end_month: int | None = None,
        calendar_mode: str | None = None,
    ) -> dict[str, Any]:
        """Compute all analytics sections for the requested filter scope."""
        if self.engine is None:
            raise RuntimeError("SQL Server database engine is not configured.")

        unit_upper = (unit or "ALL").strip().upper()
        division_clean = (division or "ALL").strip()
        fy_clean = (financial_year or "ALL").strip().upper()
        period_clean = (period or "FULL").strip().upper()
        mode_clean = (calendar_mode or "").strip().lower()

        if mode_clean in {"season", "fy"}:
            effective_mode = mode_clean
        elif fy_clean != "ALL" and period_clean == "FULL":
            effective_mode = "fy"
        else:
            effective_mode = "season"

        is_fy_mode = effective_mode == "fy"
        selected_year = int(fy_clean) if (is_fy_mode and fy_clean.isdigit()) else int(season)

        if is_fy_mode and period_clean == "FULL":
            range_start = date(selected_year, 4, 1)
            range_end = date(selected_year + 1, 4, 1)
        else:
            range_start, range_end = self._resolve_date_window(
                selected_year, financial_year, period, start_year, start_month, end_year, end_month
            )

        params: dict[str, Any] = {
            "season": int(selected_year),
            "season_str": str(int(selected_year)),
            "prev_season": int(selected_year) - 1,
            "prev_season_str": str(int(selected_year) - 1),
            "fy_start": date(selected_year, 4, 1).isoformat(),
            "fy_end": date(selected_year + 1, 4, 1).isoformat(),
            "prev_fy_start": date(selected_year - 1, 4, 1).isoformat(),
            "prev_fy_end": date(selected_year, 4, 1).isoformat(),
        }
        if unit_upper != "ALL":
            params["unit_code"] = unit_upper
        if division_clean.upper() != "ALL":
            params["division_name"] = division_clean
        if range_start and range_end:
            params["range_start"] = range_start.isoformat()
            params["range_end"] = range_end.isoformat()

        with self.engine.connect() as conn:
            season_progress = self._build_season_progress(
                conn, params, unit_upper, division_clean, range_start, range_end, is_fy_mode
            )
            target_vs_actual, target_achievement = self._build_targets_and_achievement(
                conn, params, unit_upper, division_clean, range_start, range_end, is_fy_mode
            )
            crushing_trend = self._build_crushing_trend(
                conn, params, unit_upper, division_clean, range_start, range_end, is_fy_mode
            )
            conversion_funnel = self._build_conversion_funnel(
                conn, params, unit_upper, division_clean, range_start, range_end, is_fy_mode
            )
            division_performance = self._build_division_performance(
                conn, params, unit_upper, division_clean, range_start, range_end, is_fy_mode
            )
            balance_disposal = self._build_balance_disposal(
                conn, params, unit_upper, division_clean, range_start, range_end, is_fy_mode
            )
            season_comparison = self._build_season_comparison(
                conn, int(selected_year), unit_upper, division_clean, is_fy_mode
            )
            variety_performance = self._build_variety_performance(
                conn, params, unit_upper, division_clean, range_start, range_end, is_fy_mode
            )
            support_overview = self._build_support_and_spend_overview(
                conn, params, unit_upper, division_clean, range_start, range_end, is_fy_mode
            )

        key_insights = self._build_key_insights(
            season=int(selected_year),
            unit_upper=unit_upper,
            division_clean=division_clean,
            target_achievement=target_achievement,
            conversion_funnel=conversion_funnel,
            division_performance=division_performance,
            balance_disposal=balance_disposal,
            season_comparison=season_comparison,
            is_fy_mode=is_fy_mode,
        )

        active_period_label = season_progress.get("period_label") or _season_label(int(selected_year))
        if range_start and range_end:
            end_inclusive = date(
                range_end.year - 1 if range_end.month == 1 else range_end.year,
                12 if range_end.month == 1 else range_end.month - 1,
                1,
            )
            active_period_label = f"{_format_date_label(range_start)} – {_format_date_label(end_inclusive)}"

        return _sanitize_nested(
            {
                "success": True,
                "filters": {
                    "calendar_mode": effective_mode,
                    "year": int(selected_year),
                    "season": int(selected_year),
                    "season_label": _season_label(int(selected_year)),
                    "financial_year": str(selected_year) if is_fy_mode else financial_year,
                    "month_span": "Apr – Mar" if is_fy_mode else "Oct – Sep",
                    "unit": unit_upper,
                    "unit_label": ANALYTICS_UNIT_LABELS.get(unit_upper, "All Units") if unit_upper != "ALL" else "All Units",
                    "division": division_clean,
                    "period": period,
                    "active_period_label": active_period_label,
                },
                "season_progress": season_progress,
                "target_achievement": target_achievement,
                "crushing_trend": crushing_trend,
                "conversion_funnel": conversion_funnel,
                "key_insights": key_insights,
                "target_vs_actual": target_vs_actual,
                "division_performance": division_performance,
                "balance_disposal": balance_disposal,
                "season_comparison": season_comparison,
                "variety_performance": variety_performance,
                "support_overview": support_overview,
            }
        )

    # ------------------------------------------------------------------
    # Section Builders
    # ------------------------------------------------------------------

    def _build_season_progress(
        self,
        conn,
        params: dict[str, Any],
        unit_upper: str,
        division_clean: str,
        range_start: date | None,
        range_end: date | None,
        is_fy_mode: bool = False,
    ) -> dict[str, Any]:
        season = params["season"]
        trn_col = "FinancialYear" if is_fy_mode else "CrushingSeason"
        trn_row = conn.execute(
            text(f"""
                SELECT
                    MIN(CAST(Trn_Date AS DATE)) AS season_start,
                    MAX(CAST(Trn_Date AS DATE)) AS season_end,
                    COUNT(*) AS total_days
                FROM dbo.Trn_Date_Mst
                WHERE {trn_col} = :season_str
            """),
            params,
        ).fetchone()
        default_start = date(season, 4, 1) if is_fy_mode else date(season, 10, 1)
        season_start = trn_row.season_start if trn_row and trn_row.season_start else default_start
        total_days = int(trn_row.total_days) if trn_row and trn_row.total_days else 365

        w_filter = self._unit_div_clause(unit_upper, division_clean, "W.Location_cd", "W.division")
        w_date = self._date_clause("W.WeighmentDate", range_start, range_end)
        w_season_cond = self._season_clause("W.wgt_season", "season", is_fy_mode)
        wgt_row = conn.execute(
            text(f"""
                SELECT
                    MIN(CAST(W.WeighmentDate AS DATE)) AS first_wgt,
                    MAX(CAST(W.WeighmentDate AS DATE)) AS last_wgt,
                    COUNT(DISTINCT CAST(W.WeighmentDate AS DATE)) AS active_days,
                    SUM(ISNULL(W.NetWeight, 0)) AS total_mt
                FROM dbo.mis_cms_weighment AS W
                WHERE {w_season_cond}
                  {w_filter}
                  {w_date}
            """),
            params,
        ).fetchone()

        w_mo_rows = conn.execute(
            text(f"""
                SELECT
                    MONTH(W.WeighmentDate) AS mo,
                    COUNT(DISTINCT CAST(W.WeighmentDate AS DATE)) AS active_days,
                    SUM(ISNULL(W.NetWeight, 0)) AS total_mt
                FROM dbo.mis_cms_weighment AS W
                WHERE {w_season_cond}
                  AND W.WeighmentDate IS NOT NULL
                  {w_filter}
                  {w_date}
                GROUP BY MONTH(W.WeighmentDate)
            """),
            params,
        ).fetchall()
        w_mo_map = {
            int(r.mo): (int(r.active_days or 0), _f(r.total_mt, 0))
            for r in w_mo_rows
            if r.mo is not None
        }

        first_wgt = wgt_row.first_wgt if wgt_row else None
        last_wgt = wgt_row.last_wgt if wgt_row else None
        active_days = int(wgt_row.active_days or 0) if wgt_row else 0
        total_mt = _f(wgt_row.total_mt if wgt_row else 0)

        s_start_d = season_start.date() if isinstance(season_start, datetime) else season_start
        q_anchor_year = s_start_d.year
        ref_end_d: date | None = None

        if last_wgt and s_start_d:
            first_d = first_wgt.date() if isinstance(first_wgt, datetime) else first_wgt
            last_d = last_wgt.date() if isinstance(last_wgt, datetime) else last_wgt
            ref_end_d = last_d
            elapsed_days = max(0, min(total_days, (last_d - s_start_d).days + 1))
            pct = round(min(100.0, (elapsed_days / max(1, total_days)) * 100.0), 1)
            period_label = f"{_format_date_label(first_d)} – {_format_date_label(last_d)}"
            subtitle = f"{active_days} active crushing days • {period_label}"
            source_note = ANALYTICS_SOURCE_NOTES["season_progress_crushing"]
        else:
            # Standing / planting-only season (e.g., 2026)
            r_filter = self._unit_div_clause(unit_upper, division_clean, "R.location_cd", "R.division")
            r_date = self._date_clause("R.RegisteredDate", range_start, range_end)
            r_season_cond = self._season_clause("R.season", "season", is_fy_mode)
            reg_row = conn.execute(
                text(f"""
                    SELECT
                        MIN(CAST(R.RegisteredDate AS DATE)) AS first_reg,
                        MAX(CAST(R.RegisteredDate AS DATE)) AS last_reg,
                        COUNT(DISTINCT CAST(R.RegisteredDate AS DATE)) AS active_days
                    FROM dbo.MIS_CMS_Registration AS R
                    WHERE {r_season_cond}
                      {r_filter}
                      {r_date}
                """),
                params,
            ).fetchone()
            first_r = reg_row.first_reg if reg_row else None
            last_r = reg_row.last_reg if reg_row else None
            active_days = int(reg_row.active_days or 0) if reg_row else 0
            if first_r and last_r:
                first_d = first_r.date() if isinstance(first_r, datetime) else first_r
                last_d = last_r.date() if isinstance(last_r, datetime) else last_r
                p_start = date(season, 4, 1) if is_fy_mode else date(season - 1, 10, 1)
                q_anchor_year = p_start.year
                ref_end_d = last_d
                elapsed_days = max(0, min(365, (last_d - p_start).days + 1))
                total_days = 365
                pct = round(min(100.0, (elapsed_days / total_days) * 100.0), 1)
                period_label = f"{_format_date_label(first_d)} – {_format_date_label(last_d)}"
                subtitle = f"Planting/Registration phase • {active_days} active days ({period_label})"
            else:
                elapsed_days = 0
                pct = 0.0
                period_label = _season_label(season)
                subtitle = "No operational weighment or registration dates recorded"
            source_note = ANALYTICS_SOURCE_NOTES["season_progress_standing"]

        quarters = []
        for qd in self._quarter_defs(q_anchor_year, is_fy_mode):
            q_total = (qd["end"] - qd["start"]).days + 1
            if ref_end_d is None or ref_end_d < qd["start"]:
                q_elapsed = 0
            elif ref_end_d >= qd["end"]:
                q_elapsed = q_total
            else:
                q_elapsed = (ref_end_d - qd["start"]).days + 1
            q_pct = round(min(100.0, (q_elapsed / max(1, q_total)) * 100.0), 1)
            q_active = sum(w_mo_map.get(m, (0, 0.0))[0] for m in qd["month_nums"])
            q_mt = round(sum(w_mo_map.get(m, (0, 0.0))[1] for m in qd["month_nums"]), 0)
            q_status = "completed" if q_elapsed >= q_total else ("active" if q_elapsed > 0 else "upcoming")
            quarters.append(
                {
                    "key": qd["key"],
                    "label": qd["label"],
                    "months": qd["months"],
                    "elapsed_days": q_elapsed,
                    "total_days": q_total,
                    "progress_pct": q_pct,
                    "active_days": q_active,
                    "crushed_mt": q_mt,
                    "status": q_status,
                }
            )

        return {
            "calendar_mode": "fy" if is_fy_mode else "season",
            "period_span_label": "Apr–Mar" if is_fy_mode else "Oct–Sep",
            "elapsed_days": elapsed_days,
            "total_days": total_days,
            "active_days": active_days,
            "progress_pct": pct,
            "total_crushed_mt": total_mt,
            "period_label": period_label,
            "subtitle": subtitle,
            "quarters": quarters,
            "source_note": source_note,
        }

    def _build_targets_and_achievement(
        self,
        conn,
        params: dict[str, Any],
        unit_upper: str,
        division_clean: str,
        range_start: date | None,
        range_end: date | None,
        is_fy_mode: bool = False,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        t_filter = self._unit_div_clause(unit_upper, division_clean, "T.Location_CD", "T.division_name")
        t_date = self._date_clause("T.Target_Date", range_start, range_end)
        r_filter = self._unit_div_clause(unit_upper, division_clean, "R.location_cd", "R.division")
        r_date = self._date_clause("R.RegisteredDate", range_start, range_end)
        t_season_cond = self._season_clause("T.season", "season", is_fy_mode)
        r_season_cond = self._season_clause("R.season", "season", is_fy_mode)
        prev_t_cond = (
            "T.Target_Date >= :prev_fy_start AND T.Target_Date < :prev_fy_end"
            if is_fy_mode
            else "T.season = :prev_season"
        )
        prev_r_cond = (
            "R.RegisteredDate >= :prev_fy_start AND R.RegisteredDate < :prev_fy_end"
            if is_fy_mode
            else "R.season = :prev_season"
        )

        cur_t = conn.execute(
            text(f"""
                SELECT
                    SUM(ISNULL(T.Plant_extent, 0)) AS plant_target,
                    SUM(ISNULL(T.Ratoon_extent, 0)) AS ratoon_target,
                    SUM(ISNULL(T.Plant_extent, 0) + ISNULL(T.Ratoon_extent, 0)) AS total_target
                FROM dbo.MIS_CMS_Target_data AS T
                WHERE {t_season_cond}
                  {t_filter}
                  {t_date}
            """),
            params,
        ).fetchone()

        cur_r = conn.execute(
            text(f"""
                SELECT
                    SUM(CASE WHEN R.PlantRatoon = 'P' THEN ISNULL(R.Extent, 0) ELSE 0 END) AS plant_actual,
                    SUM(CASE WHEN R.PlantRatoon LIKE 'R%' THEN ISNULL(R.Extent, 0) ELSE 0 END) AS ratoon_actual,
                    SUM(ISNULL(R.Extent, 0)) AS total_actual,
                    SUM(CASE WHEN R.PlotOverDate > '1900-01-01' AND R.PlotOverDate <= CAST(GETDATE() AS DATE) THEN ISNULL(R.Extent, 0) ELSE 0 END) AS harvested_actual
                FROM dbo.MIS_CMS_Registration AS R
                WHERE {r_season_cond}
                  {r_filter}
                  {r_date}
            """),
            params,
        ).fetchone()

        t_q_expr = self._quarter_sql_expr("T.Target_Date", is_fy_mode)
        t_q_rows = conn.execute(
            text(f"""
                SELECT
                    {t_q_expr} AS qtr,
                    SUM(ISNULL(T.Plant_extent, 0) + ISNULL(T.Ratoon_extent, 0)) AS tgt_acres
                FROM dbo.MIS_CMS_Target_data AS T
                WHERE {t_season_cond}
                  AND T.Target_Date IS NOT NULL
                  {t_filter}
                  {t_date}
                GROUP BY {t_q_expr}
            """),
            params,
        ).fetchall()
        t_q_map = {int(r.qtr): _f(r.tgt_acres, 0) for r in t_q_rows if r.qtr}

        r_q_expr = self._quarter_sql_expr("R.RegisteredDate", is_fy_mode)
        r_q_rows = conn.execute(
            text(f"""
                SELECT
                    {r_q_expr} AS qtr,
                    SUM(ISNULL(R.Extent, 0)) AS act_acres
                FROM dbo.MIS_CMS_Registration AS R
                WHERE {r_season_cond}
                  AND R.RegisteredDate IS NOT NULL
                  {r_filter}
                  {r_date}
                GROUP BY {r_q_expr}
            """),
            params,
        ).fetchall()
        r_q_map = {int(r.qtr): _f(r.act_acres, 0) for r in r_q_rows if r.qtr}

        prev_t = conn.execute(
            text(f"""
                SELECT SUM(ISNULL(T.Plant_extent, 0) + ISNULL(T.Ratoon_extent, 0)) AS total_target
                FROM dbo.MIS_CMS_Target_data AS T
                WHERE {prev_t_cond}
                  {t_filter}
            """),
            params,
        ).fetchone()

        prev_r = conn.execute(
            text(f"""
                SELECT SUM(ISNULL(R.Extent, 0)) AS total_actual
                FROM dbo.MIS_CMS_Registration AS R
                WHERE {prev_r_cond}
                  {r_filter}
            """),
            params,
        ).fetchone()

        p_tgt = _f(cur_t.plant_target if cur_t else 0)
        r_tgt = _f(cur_t.ratoon_target if cur_t else 0)
        tot_tgt = _f(cur_t.total_target if cur_t else 0)

        p_act = _f(cur_r.plant_actual if cur_r else 0)
        r_act = _f(cur_r.ratoon_actual if cur_r else 0)
        tot_act = _f(cur_r.total_actual if cur_r else 0)
        harv_act = _f(cur_r.harvested_actual if cur_r else 0)

        ach_pct = _pct(tot_act, tot_tgt, 1)
        prev_tgt = _f(prev_t.total_target if prev_t else 0)
        prev_act = _f(prev_r.total_actual if prev_r else 0)
        prev_ach_pct = _pct(prev_act, prev_tgt, 1) if prev_tgt > 0 else None
        delta_pct = round(ach_pct - prev_ach_pct, 1) if prev_ach_pct is not None else None

        target_quarters = []
        for idx, qd in enumerate(self._quarter_defs(params["season"], is_fy_mode), start=1):
            q_tgt = t_q_map.get(idx, 0.0)
            q_act = r_q_map.get(idx, 0.0)
            target_quarters.append(
                {
                    "key": qd["key"],
                    "label": qd["label"],
                    "months": qd["months"],
                    "actual_acres": q_act,
                    "target_acres": q_tgt,
                    "achievement_pct": _pct(q_act, q_tgt, 1),
                }
            )

        rows = [
            {
                "metric": "Plant Registration",
                "unit": "Acres",
                "actual": p_act,
                "target": p_tgt,
                "achievement_pct": _pct(p_act, p_tgt, 1),
            },
            {
                "metric": "Ratoon Registration",
                "unit": "Acres",
                "actual": r_act,
                "target": r_tgt,
                "achievement_pct": _pct(r_act, r_tgt, 1),
            },
            {
                "metric": "Total Cane Registration",
                "unit": "Acres",
                "actual": tot_act,
                "target": tot_tgt,
                "achievement_pct": ach_pct,
            },
            {
                "metric": "Harvested / Plot-Over",
                "unit": "Acres",
                "actual": harv_act,
                "target": tot_act,
                "achievement_pct": _pct(harv_act, tot_act, 1),
            },
        ]

        target_vs_actual = {
            "season_label": _season_label(params["season"]),
            "rows": rows,
            "source_note": ANALYTICS_SOURCE_NOTES["target_vs_actual"],
        }
        target_achievement = {
            "achievement_pct": ach_pct,
            "delta_pct": delta_pct,
            "prev_season_label": _season_label(params["prev_season"]),
            "actual_acres": tot_act,
            "target_acres": tot_tgt,
            "prev_achievement_pct": prev_ach_pct,
            "quarters": target_quarters,
        }
        return target_vs_actual, target_achievement

    def _build_crushing_trend(
        self,
        conn,
        params: dict[str, Any],
        unit_upper: str,
        division_clean: str,
        range_start: date | None,
        range_end: date | None,
        is_fy_mode: bool = False,
    ) -> dict[str, Any]:
        w_filter = self._unit_div_clause(unit_upper, division_clean, "W.Location_cd", "W.division")
        w_date = self._date_clause("W.WeighmentDate", range_start, range_end)
        p_filter = self._unit_div_clause(unit_upper, division_clean, "P.Location_cd", "P.Division_Name")
        p_date = self._date_clause("P.PlotOverDate", range_start, range_end)
        w_season_cond = self._season_clause("W.wgt_season", "season", is_fy_mode)
        p_season_cond = self._season_clause("P.season", "season_str", is_fy_mode)

        # 1. Monthly series
        w_monthly = conn.execute(
            text(f"""
                SELECT
                    YEAR(W.WeighmentDate) AS yr,
                    MONTH(W.WeighmentDate) AS mo,
                    SUM(ISNULL(W.NetWeight, 0)) AS crushed_mt,
                    COUNT(*) AS trips
                FROM dbo.mis_cms_weighment AS W
                WHERE {w_season_cond}
                  AND W.WeighmentDate IS NOT NULL
                  {w_filter}
                  {w_date}
                GROUP BY YEAR(W.WeighmentDate), MONTH(W.WeighmentDate)
                ORDER BY yr, mo
            """),
            params,
        ).fetchall()

        p_monthly = conn.execute(
            text(f"""
                SELECT
                    YEAR(P.PlotOverDate) AS yr,
                    MONTH(P.PlotOverDate) AS mo,
                    SUM(ISNULL(P.Extent, 0)) AS extent_acres,
                    SUM(ISNULL(P.Crushed_Qty, 0)) AS plot_crushed_mt,
                    SUM(ISNULL(P.Total_Qty, 0)) AS plot_total_mt
                FROM dbo.MIS_CMS_Plotwise_Supply AS P
                WHERE {p_season_cond}
                  AND P.PlotOverDate IS NOT NULL
                  AND P.PlotOverDate > '1900-01-01'
                  {p_filter}
                  {p_date}
                GROUP BY YEAR(P.PlotOverDate), MONTH(P.PlotOverDate)
                ORDER BY yr, mo
            """),
            params,
        ).fetchall()

        monthly_map: dict[tuple[int, int], dict[str, Any]] = {}
        for r in w_monthly:
            key = (int(r.yr), int(r.mo))
            monthly_map[key] = {
                "yr": key[0],
                "mo": key[1],
                "label": f"{ANALYTICS_MONTH_ABBR[key[1]]}\n{str(key[0])[2:]}",
                "full_label": f"{ANALYTICS_MONTH_ABBR[key[1]]} {key[0]}",
                "crushed_mt": _f(r.crushed_mt),
                "supply_mt": 0.0,
                "trips": int(r.trips or 0),
                "extent_acres": 0.0,
                "yield_ta": None,
            }
        for r in p_monthly:
            key = (int(r.yr), int(r.mo))
            ext = _f(r.extent_acres)
            cr = _f(r.plot_crushed_mt)
            yld = round(cr / ext, 2) if ext > 0 else None
            entry = monthly_map.setdefault(
                key,
                {
                    "yr": key[0],
                    "mo": key[1],
                    "label": f"{ANALYTICS_MONTH_ABBR[key[1]]}\n{str(key[0])[2:]}",
                    "full_label": f"{ANALYTICS_MONTH_ABBR[key[1]]} {key[0]}",
                    "crushed_mt": 0.0,
                    "supply_mt": 0.0,
                    "trips": 0,
                    "extent_acres": 0.0,
                    "yield_ta": None,
                },
            )
            entry["supply_mt"] = cr
            entry["extent_acres"] = ext
            entry["yield_ta"] = yld
            if entry["crushed_mt"] == 0.0 and cr > 0:
                entry["plot_crushed_mt"] = cr
        monthly_sorted = [monthly_map[k] for k in sorted(monthly_map.keys())]
        wgt_indices = [
            i for i, m in enumerate(monthly_sorted)
            if m.get("crushed_mt", 0) > 0
        ]
        if wgt_indices:
            monthly = monthly_sorted[wgt_indices[0] : wgt_indices[-1] + 1]
        else:
            monthly = monthly_sorted

        # 2. Weekly series (ISO weeks)
        w_weekly = conn.execute(
            text(f"""
                SELECT
                    DATEPART(YEAR, W.WeighmentDate) AS yr,
                    DATEPART(ISO_WEEK, W.WeighmentDate) AS wk,
                    MIN(CAST(W.WeighmentDate AS DATE)) AS wk_start,
                    SUM(ISNULL(W.NetWeight, 0)) AS crushed_mt
                FROM dbo.mis_cms_weighment AS W
                WHERE {w_season_cond}
                  AND W.WeighmentDate IS NOT NULL
                  {w_filter}
                  {w_date}
                GROUP BY DATEPART(YEAR, W.WeighmentDate), DATEPART(ISO_WEEK, W.WeighmentDate)
                ORDER BY wk_start
            """),
            params,
        ).fetchall()

        p_weekly = conn.execute(
            text(f"""
                SELECT
                    DATEPART(YEAR, P.PlotOverDate) AS yr,
                    DATEPART(ISO_WEEK, P.PlotOverDate) AS wk,
                    MIN(CAST(P.PlotOverDate AS DATE)) AS wk_start,
                    SUM(ISNULL(P.Extent, 0)) AS extent_acres,
                    SUM(ISNULL(P.Crushed_Qty, 0)) AS plot_crushed_mt
                FROM dbo.MIS_CMS_Plotwise_Supply AS P
                WHERE {p_season_cond}
                  AND P.PlotOverDate IS NOT NULL
                  AND P.PlotOverDate > '1900-01-01'
                  {p_filter}
                  {p_date}
                GROUP BY DATEPART(YEAR, P.PlotOverDate), DATEPART(ISO_WEEK, P.PlotOverDate)
                ORDER BY wk_start
            """),
            params,
        ).fetchall()

        weekly_map: dict[tuple[int, int], dict[str, Any]] = {}
        for r in w_weekly:
            key = (int(r.yr), int(r.wk))
            wk_dt = r.wk_start
            lbl = f"{wk_dt.day:02d} {ANALYTICS_MONTH_ABBR[wk_dt.month]}" if wk_dt else f"W{key[1]}"
            weekly_map[key] = {
                "_sort": wk_dt or date(key[0], 1, 1),
                "label": lbl,
                "full_label": f"Week {key[1]} ({lbl} {key[0]})",
                "crushed_mt": _f(r.crushed_mt),
                "supply_mt": 0.0,
                "extent_acres": 0.0,
                "yield_ta": None,
            }
        for r in p_weekly:
            key = (int(r.yr), int(r.wk))
            ext = _f(r.extent_acres)
            p_cr = _f(r.plot_crushed_mt)
            wk_dt = r.wk_start
            lbl = f"{wk_dt.day:02d} {ANALYTICS_MONTH_ABBR[wk_dt.month]}" if wk_dt else f"W{key[1]}"
            entry = weekly_map.setdefault(
                key,
                {
                    "_sort": wk_dt or date(key[0], 1, 1),
                    "label": lbl,
                    "full_label": f"Week {key[1]} ({lbl} {key[0]})",
                    "crushed_mt": 0.0,
                    "supply_mt": 0.0,
                    "extent_acres": 0.0,
                    "yield_ta": None,
                },
            )
            entry["supply_mt"] = p_cr
            entry["extent_acres"] = ext
            entry["yield_ta"] = round(p_cr / ext, 2) if ext > 0 else None
        weekly_sorted = [
            {k: v for k, v in item.items() if k != "_sort"}
            for item in sorted(weekly_map.values(), key=lambda x: x["_sort"])
        ]
        wk_wgt_indices = [i for i, w in enumerate(weekly_sorted) if w.get("crushed_mt", 0) > 0]
        if wk_wgt_indices:
            weekly = weekly_sorted[wk_wgt_indices[0] : wk_wgt_indices[-1] + 1]
        else:
            weekly = weekly_sorted

        # 3. Yearly / Multi-Season or Multi-FY series
        if is_fy_mode:
            w_yr_expr = "CASE WHEN MONTH(W.WeighmentDate) >= 4 THEN YEAR(W.WeighmentDate) ELSE YEAR(W.WeighmentDate) - 1 END"
            p_yr_expr = "CASE WHEN MONTH(P.PlotOverDate) >= 4 THEN YEAR(P.PlotOverDate) ELSE YEAR(P.PlotOverDate) - 1 END"
            w_yearly = conn.execute(
                text(f"""
                    SELECT
                        {w_yr_expr} AS season_yr,
                        SUM(ISNULL(W.NetWeight, 0)) AS crushed_mt
                    FROM dbo.mis_cms_weighment AS W
                    WHERE W.WeighmentDate IS NOT NULL
                      {w_filter}
                    GROUP BY {w_yr_expr}
                    ORDER BY season_yr ASC
                """),
                params,
            ).fetchall()

            p_yearly = conn.execute(
                text(f"""
                    SELECT
                        {p_yr_expr} AS season_yr,
                        SUM(ISNULL(P.Extent, 0)) AS extent_acres,
                        SUM(ISNULL(P.Crushed_Qty, 0)) AS plot_crushed_mt
                    FROM dbo.MIS_CMS_Plotwise_Supply AS P
                    WHERE P.PlotOverDate IS NOT NULL
                      AND P.PlotOverDate > '1900-01-01'
                      {p_filter}
                    GROUP BY {p_yr_expr}
                    ORDER BY season_yr ASC
                """),
                params,
            ).fetchall()
        else:
            w_yearly = conn.execute(
                text(f"""
                    SELECT
                        CAST(W.wgt_season AS INT) AS season_yr,
                        SUM(ISNULL(W.NetWeight, 0)) AS crushed_mt
                    FROM dbo.mis_cms_weighment AS W
                    WHERE W.wgt_season IS NOT NULL
                      {w_filter}
                    GROUP BY CAST(W.wgt_season AS INT)
                    ORDER BY season_yr ASC
                """),
                params,
            ).fetchall()

            p_yearly = conn.execute(
                text(f"""
                    SELECT
                        TRY_CAST(P.season AS INT) AS season_yr,
                        SUM(ISNULL(P.Extent, 0)) AS extent_acres,
                        SUM(ISNULL(P.Crushed_Qty, 0)) AS plot_crushed_mt
                    FROM dbo.MIS_CMS_Plotwise_Supply AS P
                    WHERE TRY_CAST(P.season AS INT) IS NOT NULL
                      {p_filter}
                    GROUP BY TRY_CAST(P.season AS INT)
                    ORDER BY season_yr ASC
                """),
                params,
            ).fetchall()

        recovery_map = get_analytics_annual_recovery_map()
        yr_prefix = "FY" if is_fy_mode else "Season"
        yearly_map: dict[int, dict[str, Any]] = {}
        for r in w_yearly:
            s_yr = int(r.season_yr)
            yearly_map[s_yr] = {
                "season": s_yr,
                "label": _season_label(s_yr),
                "full_label": f"{yr_prefix} {_season_label(s_yr)}",
                "crushed_mt": _f(r.crushed_mt),
                "supply_mt": 0.0,
                "extent_acres": 0.0,
                "yield_ta": None,
                "recovery_pct": recovery_map.get(s_yr) if (unit_upper == "ALL" and division_clean.upper() == "ALL") else None,
            }
        for r in p_yearly:
            s_yr = int(r.season_yr)
            ext = _f(r.extent_acres)
            p_cr = _f(r.plot_crushed_mt)
            entry = yearly_map.setdefault(
                s_yr,
                {
                    "season": s_yr,
                    "label": _season_label(s_yr),
                    "full_label": f"{yr_prefix} {_season_label(s_yr)}",
                    "crushed_mt": 0.0,
                    "supply_mt": 0.0,
                    "extent_acres": 0.0,
                    "yield_ta": None,
                    "recovery_pct": recovery_map.get(s_yr) if (unit_upper == "ALL" and division_clean.upper() == "ALL") else None,
                },
            )
            entry["supply_mt"] = p_cr
            entry["extent_acres"] = ext
            entry["yield_ta"] = round(p_cr / ext, 2) if ext > 0 else None
        yearly_sorted = [yearly_map[k] for k in sorted(yearly_map.keys())]
        yearly_with_wgt = [y for y in yearly_sorted if y.get("crushed_mt", 0) > 0]
        yearly = yearly_with_wgt if yearly_with_wgt else yearly_sorted

        # 4. Official Annual Recovery Rate series (from verified Annual Report KB)
        recovery_series = [
            {
                "year": yr,
                "label": str(yr),
                "full_label": f"Annual Report {yr}",
                "recovery_pct": val,
            }
            for yr, val in sorted(recovery_map.items())
        ]

        return {
            "monthly": monthly,
            "weekly": weekly,
            "yearly": yearly,
            "recovery_annual": recovery_series,
            "recovery_is_company_wide": True,
            "recovery_source_note": ANALYTICS_SOURCE_NOTES["recovery_trend"],
        }

    def _build_conversion_funnel(
        self,
        conn,
        params: dict[str, Any],
        unit_upper: str,
        division_clean: str,
        range_start: date | None,
        range_end: date | None,
        is_fy_mode: bool = False,
    ) -> dict[str, Any]:
        t_filter = self._unit_div_clause(unit_upper, division_clean, "T.Location_CD", "T.division_name")
        t_date = self._date_clause("T.Target_Date", range_start, range_end)
        r_filter = self._unit_div_clause(unit_upper, division_clean, "R.location_cd", "R.division")
        r_date = self._date_clause("R.RegisteredDate", range_start, range_end)
        p_filter = self._unit_div_clause(unit_upper, division_clean, "P.Location_cd", "P.Division_Name")
        p_date = self._date_clause("P.PlotOverDate", range_start, range_end)
        w_filter = self._unit_div_clause(unit_upper, division_clean, "W.Location_cd", "W.division")
        w_date = self._date_clause("W.WeighmentDate", range_start, range_end)

        t_cond = self._season_clause("T.season", "season", is_fy_mode)
        r_cond = self._season_clause("R.season", "season", is_fy_mode)
        p_cond = self._season_clause("P.season", "season_str", is_fy_mode)
        w_cond = self._season_clause("W.wgt_season", "season", is_fy_mode)

        tgt_row = conn.execute(
            text(f"""
                SELECT SUM(ISNULL(T.Plant_extent, 0) + ISNULL(T.Ratoon_extent, 0)) AS target_ext
                FROM dbo.MIS_CMS_Target_data AS T
                WHERE {t_cond} {t_filter} {t_date}
            """),
            params,
        ).fetchone()

        reg_row = conn.execute(
            text(f"""
                SELECT
                    SUM(ISNULL(R.Extent, 0)) AS reg_ext,
                    SUM(CASE WHEN R.PlotOverDate > '1900-01-01' AND R.PlotOverDate <= CAST(GETDATE() AS DATE) THEN ISNULL(R.Extent, 0) ELSE 0 END) AS plotover_ext,
                    COUNT(DISTINCT R.RyotM_UID) AS farmers,
                    COUNT(DISTINCT R.PlotM_UID) AS plots
                FROM dbo.MIS_CMS_Registration AS R
                WHERE {r_cond} {r_filter} {r_date}
            """),
            params,
        ).fetchone()

        plt_row = conn.execute(
            text(f"""
                SELECT
                    SUM(ISNULL(P.Extent, 0)) AS surveyed_ext,
                    SUM(ISNULL(P.Total_Qty, 0)) AS total_qty_mt
                FROM dbo.MIS_CMS_Plotwise_Supply AS P
                WHERE {p_cond} {p_filter} {p_date}
            """),
            params,
        ).fetchone()

        # Deduplicate plot extent across weighbridge trips by PlotM_UID (or location/plotno/wgt_uid fallback)
        wgt_row = conn.execute(
            text(f"""
                SELECT
                    SUM(plot_ext) AS crushed_ext,
                    SUM(plot_mt) AS crushed_qty_mt
                FROM (
                    SELECT
                        COALESCE(
                            CAST(NULLIF(W.PlotM_UID, 0) AS VARCHAR(50)),
                            CONCAT(
                                LTRIM(RTRIM(ISNULL(W.Location_cd, ''))), '|',
                                LTRIM(RTRIM(ISNULL(W.plotno, ''))), '|',
                                CAST(W.wgt_uid AS VARCHAR(50))
                            )
                        ) AS plot_key,
                        MAX(ISNULL(W.extent, 0)) AS plot_ext,
                        SUM(ISNULL(W.NetWeight, 0)) AS plot_mt
                    FROM dbo.mis_cms_weighment AS W
                    WHERE {w_cond} {w_filter} {w_date}
                    GROUP BY COALESCE(
                        CAST(NULLIF(W.PlotM_UID, 0) AS VARCHAR(50)),
                        CONCAT(
                            LTRIM(RTRIM(ISNULL(W.Location_cd, ''))), '|',
                            LTRIM(RTRIM(ISNULL(W.plotno, ''))), '|',
                            CAST(W.wgt_uid AS VARCHAR(50))
                        )
                    )
                ) AS WP
            """),
            params,
        ).fetchone()

        target_ext = _f(tgt_row.target_ext if tgt_row else 0)
        reg_ext = _f(reg_row.reg_ext if reg_row else 0)
        plotover_ext = _f(reg_row.plotover_ext if reg_row else 0)
        surveyed_ext = _f(plt_row.surveyed_ext if plt_row else 0)
        crushed_ext = _f(wgt_row.crushed_ext if wgt_row else 0)
        crushed_mt = _f(wgt_row.crushed_qty_mt if wgt_row else 0)
        total_mt = _f(plt_row.total_qty_mt if plt_row else 0)

        raw_stages = [
            {
                "key": "target",
                "label": "Target Area",
                "value": target_ext,
                "unit": "Acres",
                "sub_detail": "Planned planting target",
            },
            {
                "key": "registered",
                "label": "Registered",
                "value": reg_ext,
                "unit": "Acres",
                "sub_detail": f"{_i(reg_row.farmers if reg_row else 0):,} farmers",
            },
            {
                "key": "plot_over",
                "label": "Plot-Over / Harvested",
                "value": plotover_ext,
                "unit": "Acres",
                "sub_detail": "Closed field agreements",
            },
            {
                "key": "surveyed",
                "label": "Surveyed Supply",
                "value": surveyed_ext,
                "unit": "Acres",
                "sub_detail": f"{_i(total_mt):,} MT total disposal" if total_mt > 0 else "No plotwise survey yet",
            },
            {
                "key": "crushed",
                "label": "Crushed",
                "value": crushed_ext,
                "unit": "Acres",
                "sub_detail": f"{_i(crushed_mt):,} MT crushed" if crushed_mt > 0 else "Crushing pending",
            },
        ]

        max_val = max((s["value"] for s in raw_stages), default=0.0)
        stages = []
        for idx, st in enumerate(raw_stages):
            prev_val = raw_stages[idx - 1]["value"] if idx > 0 else None
            conv_pct = _pct(st["value"], prev_val, 1) if (prev_val is not None and prev_val > 0) else None
            # Keep funnel visual width monotonically tapering while reflecting relative magnitude
            rel_pct = (st["value"] / max_val * 100.0) if max_val > 0 else 0.0
            floor_pct = max(36.0, 94.0 - idx * 13.0)
            bar_width = round(min(100.0, max(floor_pct * 0.65, rel_pct)), 1) if st["value"] > 0 else 32.0
            stages.append({**st, "conversion_pct": conv_pct, "bar_width_pct": bar_width})

        return {
            "stages": stages,
            "overall_crushed_vs_registered_pct": _pct(crushed_ext, reg_ext, 1),
            "source_note": ANALYTICS_SOURCE_NOTES["conversion_funnel"],
        }

    def _build_division_performance(
        self,
        conn,
        params: dict[str, Any],
        unit_upper: str,
        division_clean: str,
        range_start: date | None,
        range_end: date | None,
        is_fy_mode: bool = False,
    ) -> dict[str, Any]:
        is_unit_mode = unit_upper == "ALL" and division_clean.upper() == "ALL"
        r_filter = self._unit_div_clause(unit_upper, division_clean, "R.location_cd", "R.division")
        r_date = self._date_clause("R.RegisteredDate", range_start, range_end)
        p_filter = self._unit_div_clause(unit_upper, division_clean, "P.Location_cd", "P.Division_Name")
        p_date = self._date_clause("P.PlotOverDate", range_start, range_end)
        r_cond = self._season_clause("R.season", "season", is_fy_mode)
        p_cond = self._season_clause("P.season", "season_str", is_fy_mode)

        if is_unit_mode:
            rows = conn.execute(
                text(f"""
                    WITH Reg AS (
                        SELECT
                            LTRIM(RTRIM(R.location_cd)) AS unit_code,
                            SUM(ISNULL(R.Extent, 0)) AS reg_area,
                            COUNT(DISTINCT R.RyotM_UID) AS farmers
                        FROM dbo.MIS_CMS_Registration AS R
                        WHERE {r_cond}
                          AND R.location_cd IS NOT NULL
                          AND LTRIM(RTRIM(R.location_cd)) != ''
                          {r_date}
                        GROUP BY LTRIM(RTRIM(R.location_cd))
                    ),
                    Sup AS (
                        SELECT
                            LTRIM(RTRIM(P.Location_cd)) AS unit_code,
                            SUM(ISNULL(P.Extent, 0)) AS harv_area,
                            SUM(ISNULL(P.Crushed_Qty, 0)) AS crushed_mt
                        FROM dbo.MIS_CMS_Plotwise_Supply AS P
                        WHERE {p_cond}
                          AND P.Location_cd IS NOT NULL
                          AND LTRIM(RTRIM(P.Location_cd)) != ''
                          {p_date}
                        GROUP BY LTRIM(RTRIM(P.Location_cd))
                    )
                    SELECT
                        COALESCE(Reg.unit_code, Sup.unit_code) AS unit_code,
                        COALESCE(Reg.unit_code, Sup.unit_code) AS division,
                        ISNULL(Reg.reg_area, 0) AS registered_area,
                        ISNULL(Reg.farmers, 0) AS farmers,
                        ISNULL(Sup.harv_area, 0) AS harvested_area,
                        ISNULL(Sup.crushed_mt, 0) AS cane_crushed_mt,
                        CASE
                            WHEN ISNULL(Sup.harv_area, 0) > 0
                            THEN ROUND(ISNULL(Sup.crushed_mt, 0) / Sup.harv_area, 1)
                            ELSE 0
                        END AS yield_ta
                    FROM Reg
                    FULL OUTER JOIN Sup
                        ON Reg.unit_code = Sup.unit_code
                    ORDER BY cane_crushed_mt DESC, registered_area DESC
                """),
                params,
            ).fetchall()

            all_items = []
            for idx, r in enumerate(rows, start=1):
                u_code = str(r.unit_code or "").strip().upper()
                full_lbl = ANALYTICS_UNIT_LABELS.get(u_code, u_code)
                clean_name = full_lbl.replace(f" ({u_code})", "")
                all_items.append(
                    {
                        "rank": idx,
                        "entity_type": "unit",
                        "unit_code": u_code,
                        "unit_short": ANALYTICS_UNIT_SHORT_LABELS.get(u_code, u_code),
                        "division": clean_name,
                        "registered_area": _f(r.registered_area, 0),
                        "farmers": _i(r.farmers),
                        "harvested_area": _f(r.harvested_area, 0),
                        "cane_crushed_mt": _f(r.cane_crushed_mt, 0),
                        "yield_ta": _f(r.yield_ta, 1),
                    }
                )

            return {
                "mode": "unit",
                "top_3": all_items[:3],
                "top_5": all_items[:3],
                "bottom_5": [],
                "all_divisions": all_items,
                "total_count": len(all_items),
            }

        rows = conn.execute(
            text(f"""
                WITH Reg AS (
                    SELECT
                        LTRIM(RTRIM(R.location_cd)) AS unit_code,
                        LTRIM(RTRIM(R.division)) AS division,
                        SUM(ISNULL(R.Extent, 0)) AS reg_area,
                        COUNT(DISTINCT R.RyotM_UID) AS farmers
                    FROM dbo.MIS_CMS_Registration AS R
                    WHERE {r_cond}
                      AND R.division IS NOT NULL
                      AND LTRIM(RTRIM(R.division)) != ''
                      {r_filter}
                      {r_date}
                    GROUP BY LTRIM(RTRIM(R.location_cd)), LTRIM(RTRIM(R.division))
                ),
                Sup AS (
                    SELECT
                        LTRIM(RTRIM(P.Location_cd)) AS unit_code,
                        LTRIM(RTRIM(P.Division_Name)) AS division,
                        SUM(ISNULL(P.Extent, 0)) AS harv_area,
                        SUM(ISNULL(P.Crushed_Qty, 0)) AS crushed_mt
                    FROM dbo.MIS_CMS_Plotwise_Supply AS P
                    WHERE {p_cond}
                      AND P.Division_Name IS NOT NULL
                      AND LTRIM(RTRIM(P.Division_Name)) != ''
                      {p_filter}
                      {p_date}
                    GROUP BY LTRIM(RTRIM(P.Location_cd)), LTRIM(RTRIM(P.Division_Name))
                )
                SELECT
                    COALESCE(Reg.unit_code, Sup.unit_code) AS unit_code,
                    COALESCE(Reg.division, Sup.division) AS division,
                    ISNULL(Reg.reg_area, 0) AS registered_area,
                    ISNULL(Reg.farmers, 0) AS farmers,
                    ISNULL(Sup.harv_area, 0) AS harvested_area,
                    ISNULL(Sup.crushed_mt, 0) AS cane_crushed_mt,
                    CASE
                        WHEN ISNULL(Sup.harv_area, 0) > 0
                        THEN ROUND(ISNULL(Sup.crushed_mt, 0) / Sup.harv_area, 1)
                        ELSE 0
                    END AS yield_ta
                FROM Reg
                FULL OUTER JOIN Sup
                    ON Reg.unit_code = Sup.unit_code AND Reg.division = Sup.division
                ORDER BY cane_crushed_mt DESC, registered_area DESC
            """),
            params,
        ).fetchall()

        all_divisions = []
        for idx, r in enumerate(rows, start=1):
            u_code = str(r.unit_code or "").strip().upper()
            all_divisions.append(
                {
                    "rank": idx,
                    "entity_type": "division",
                    "unit_code": u_code,
                    "unit_short": ANALYTICS_UNIT_SHORT_LABELS.get(u_code, u_code),
                    "division": str(r.division or "").strip(),
                    "registered_area": _f(r.registered_area, 0),
                    "farmers": _i(r.farmers),
                    "harvested_area": _f(r.harvested_area, 0),
                    "cane_crushed_mt": _f(r.cane_crushed_mt, 0),
                    "yield_ta": _f(r.yield_ta, 1),
                }
            )

        bottom_5 = list(reversed(all_divisions[-5:])) if all_divisions else []

        return {
            "mode": "division",
            "top_3": all_divisions[:3],
            "top_5": all_divisions[:5],
            "bottom_5": bottom_5,
            "all_divisions": all_divisions,
            "total_count": len(all_divisions),
        }

    def _build_balance_disposal(
        self,
        conn,
        params: dict[str, Any],
        unit_upper: str,
        division_clean: str,
        range_start: date | None,
        range_end: date | None,
        is_fy_mode: bool = False,
    ) -> dict[str, Any]:
        r_filter = self._unit_div_clause(unit_upper, division_clean, "R.location_cd", "R.division")
        r_date = self._date_clause("R.RegisteredDate", range_start, range_end)
        d_filter = self._unit_div_clause(unit_upper, division_clean, "D.Location_cd", "D.division")
        d_date = self._date_clause("D.DocumentDate", range_start, range_end)
        r_cond = self._season_clause("R.season", "season", is_fy_mode)
        d_cond = self._season_clause("D.Season", "season", is_fy_mode)

        reg_row = conn.execute(
            text(f"""
                SELECT
                    SUM(CASE WHEN R.PlotOverDate IS NULL OR R.PlotOverDate = '1900-01-01' OR R.PlotOverDate > CAST(GETDATE() AS DATE) THEN ISNULL(R.Extent, 0) ELSE 0 END) AS balance_area,
                    SUM(CASE WHEN R.PlotOverDate > '1900-01-01' AND R.PlotOverDate <= CAST(GETDATE() AS DATE) THEN ISNULL(R.Extent, 0) ELSE 0 END) AS plotover_area,
                    SUM(ISNULL(R.Extent, 0)) AS total_reg
                FROM dbo.MIS_CMS_Registration AS R
                WHERE {r_cond} {r_filter} {r_date}
            """),
            params,
        ).fetchone()

        disp_rows = conn.execute(
            text(f"""
                SELECT
                    UPPER(LTRIM(RTRIM(ISNULL(D.DisposalType, 'OTHERS')))) AS dtype,
                    SUM(ISNULL(D.odextent, 0)) AS ext
                FROM dbo.MIS_CMS_Plot_DisposalExtent AS D
                WHERE {d_cond} {d_filter} {d_date}
                GROUP BY UPPER(LTRIM(RTRIM(ISNULL(D.DisposalType, 'OTHERS'))))
            """),
            params,
        ).fetchall()

        balance_area = _f(reg_row.balance_area if reg_row else 0, 1)
        plotover_area = _f(reg_row.plotover_area if reg_row else 0, 1)
        disp_map = {str(r.dtype): _f(r.ext, 1) for r in disp_rows}

        supplied_crush = disp_map.get("SUPPLY TO CRUSHING", 0.0)
        perished = disp_map.get("PERISHED", 0.0)
        setts = disp_map.get("CUT FOR SETTS", 0.0)
        others_disp = round(
            sum(
                v
                for k, v in disp_map.items()
                if k not in {"SUPPLY TO CRUSHING", "PERISHED", "CUT FOR SETTS"}
            ),
            1,
        )

        if (supplied_crush + perished + setts + others_disp) > 0:
            raw_items = [
                {"name": "Supplied to Crushing", "acres": supplied_crush, "key": "crushing"},
                {"name": "Balance Area (Standing)", "acres": balance_area, "key": "balance"},
                {"name": "Perished / Crop Loss", "acres": perished, "key": "perished"},
                {"name": "Setts & Other Disposals", "acres": round(setts + others_disp, 1), "key": "others"},
            ]
            source_note = ANALYTICS_SOURCE_NOTES["balance_with_disposal"]
        else:
            raw_items = [
                {"name": "Balance Area (Standing)", "acres": balance_area, "key": "balance"},
                {"name": "Plot Over / Harvested", "acres": plotover_area, "key": "crushing"},
            ]
            source_note = ANALYTICS_SOURCE_NOTES["balance_registration_only"]

        items_nonzero = [it for it in raw_items if it["acres"] > 0] or raw_items
        total_acres = round(sum(it["acres"] for it in items_nonzero), 1)
        items = [
            {
                **it,
                "pct": _pct(it["acres"], total_acres, 1),
            }
            for it in items_nonzero
        ]

        return {
            "total_acres": total_acres,
            "balance_area_acres": balance_area,
            "perished_acres": perished,
            "items": items,
            "source_note": source_note,
        }

    def _fetch_farmer_count_maps(
        self,
        conn,
        seasons: list[int],
        unit_upper: str,
        division_clean: str,
        is_fy_mode: bool,
    ) -> tuple[dict[int, int], dict[int, int]]:
        """
        Fetch Newly Registered Farmers (new_farmer_nos) and Exit Farmers
        (discontined_nos) per season/FY directly from dbo.MIS_CMS_FARMER_COUNT_DATA1.
        The table stores FY-cumulative (Apr-Mar) daily snapshots and occasionally
        contains duplicate rows per rep_date, so we deduplicate at half-FY
        boundaries (Apr-Sep and Oct-Mar).
        """
        if not seasons:
            return {}, {}
        f_filter = self._unit_div_clause(unit_upper, division_clean, "F.location_cd", "F.divname")
        fc_params: dict[str, Any] = {
            "fc_min_dt": date(seasons[0], 4, 1).isoformat(),
            "fc_max_dt": date(seasons[-1] + 2, 4, 1).isoformat(),
        }
        if unit_upper != "ALL":
            fc_params["unit_code"] = unit_upper
        if division_clean.upper() != "ALL":
            fc_params["division_name"] = division_clean

        rows = conn.execute(
            text(f"""
                WITH HalfBounds AS (
                    SELECT
                        CASE WHEN MONTH(F.rep_date) >= 4 THEN YEAR(F.rep_date) ELSE YEAR(F.rep_date) - 1 END AS fy_yr,
                        CASE WHEN MONTH(F.rep_date) BETWEEN 4 AND 9 THEN 1 ELSE 2 END AS half_idx,
                        MAX(F.rep_date) AS snap_dt
                    FROM dbo.MIS_CMS_FARMER_COUNT_DATA1 AS F
                    WHERE F.rep_date IS NOT NULL
                      AND F.rep_date >= :fc_min_dt
                      AND F.rep_date < :fc_max_dt
                      {f_filter}
                    GROUP BY
                        CASE WHEN MONTH(F.rep_date) >= 4 THEN YEAR(F.rep_date) ELSE YEAR(F.rep_date) - 1 END,
                        CASE WHEN MONTH(F.rep_date) BETWEEN 4 AND 9 THEN 1 ELSE 2 END
                ),
                Dedup AS (
                    SELECT DISTINCT F.*
                    FROM dbo.MIS_CMS_FARMER_COUNT_DATA1 AS F
                    INNER JOIN HalfBounds AS HB ON F.rep_date = HB.snap_dt
                    WHERE 1=1 {f_filter}
                )
                SELECT
                    HB.fy_yr,
                    HB.half_idx,
                    SUM(ISNULL(D.new_farmer_nos, 0)) AS new_nos,
                    SUM(ISNULL(D.discontined_nos, 0)) AS exit_nos
                FROM Dedup AS D
                INNER JOIN HalfBounds AS HB ON D.rep_date = HB.snap_dt
                GROUP BY HB.fy_yr, HB.half_idx
            """),
            fc_params,
        ).fetchall()

        snap: dict[tuple[int, int], tuple[int, int]] = {
            (int(r.fy_yr), int(r.half_idx)): (_i(r.new_nos), _i(r.exit_nos))
            for r in rows
            if r.fy_yr is not None and r.half_idx is not None
        }

        new_map: dict[int, int] = {}
        exit_map: dict[int, int] = {}
        for s in seasons:
            if is_fy_mode:
                key = (s, 2) if (s, 2) in snap else (s, 1)
                new_map[s], exit_map[s] = snap.get(key, (0, 0))
            else:
                # Operational Season (Oct S - Sep S+1) = (Oct-Mar of FY S) + (Apr-Sep of FY S+1)
                h1_new, h1_exit = snap.get((s, 1), (0, 0))
                h2_new, h2_exit = snap.get((s, 2), (0, 0))
                oct_mar_new = max(0, h2_new - h1_new) if (s, 2) in snap else 0
                oct_mar_exit = max(0, h2_exit - h1_exit) if (s, 2) in snap else 0
                apr_sep_new, apr_sep_exit = snap.get((s + 1, 1), (0, 0))
                new_map[s] = oct_mar_new + apr_sep_new
                exit_map[s] = oct_mar_exit + apr_sep_exit

        return new_map, exit_map

    def _build_season_comparison(
        self,
        conn,
        selected_season: int,
        unit_upper: str,
        division_clean: str,
        is_fy_mode: bool = False,
    ) -> dict[str, Any]:
        w_filter = self._unit_div_clause(unit_upper, division_clean, "W.Location_cd", "W.division")
        p_filter = self._unit_div_clause(unit_upper, division_clean, "P.Location_cd", "P.Division_Name")
        r_filter = self._unit_div_clause(unit_upper, division_clean, "R.location_cd", "R.division")

        if is_fy_mode:
            w_fy_expr = "CASE WHEN MONTH(W.WeighmentDate) >= 4 THEN YEAR(W.WeighmentDate) ELSE YEAR(W.WeighmentDate) - 1 END"
            p_fy_expr = "CASE WHEN MONTH(P.PlotOverDate) >= 4 THEN YEAR(P.PlotOverDate) ELSE YEAR(P.PlotOverDate) - 1 END"
            r_fy_expr = "CASE WHEN MONTH(R.RegisteredDate) >= 4 THEN YEAR(R.RegisteredDate) ELSE YEAR(R.RegisteredDate) - 1 END"
            avail_rows = conn.execute(
                text(f"""
                    SELECT DISTINCT {w_fy_expr} AS s
                    FROM dbo.mis_cms_weighment AS W
                    WHERE W.WeighmentDate IS NOT NULL
                    ORDER BY s ASC
                """)
            ).fetchall()
            wgt_seasons = [int(r[0]) for r in avail_rows if r[0]]
            if not wgt_seasons:
                seasons = [selected_season - 2, selected_season - 1, selected_season]
            else:
                eligible = [s for s in wgt_seasons if s <= selected_season]
                seasons = eligible[-3:] if len(eligible) >= 3 else wgt_seasons[-3:]

            w_sql_in = ", ".join(f":s{i}" for i in range(len(seasons)))
            s_params: dict[str, Any] = {f"s{i}": seasons[i] for i in range(len(seasons))}
            if unit_upper != "ALL":
                s_params["unit_code"] = unit_upper
            if division_clean.upper() != "ALL":
                s_params["division_name"] = division_clean

            w_rows = conn.execute(
                text(f"""
                    SELECT {w_fy_expr} AS s, SUM(ISNULL(W.NetWeight, 0)) AS crushed_mt
                    FROM dbo.mis_cms_weighment AS W
                    WHERE W.WeighmentDate IS NOT NULL
                      AND {w_fy_expr} IN ({w_sql_in}) {w_filter}
                    GROUP BY {w_fy_expr}
                """),
                s_params,
            ).fetchall()
            w_map = {int(r.s): _f(r.crushed_mt, 0) for r in w_rows}

            p_rows = conn.execute(
                text(f"""
                    SELECT
                        {p_fy_expr} AS s,
                        SUM(ISNULL(P.Crushed_Qty, 0)) AS supply_mt,
                        SUM(ISNULL(P.Extent, 0)) AS ext
                    FROM dbo.MIS_CMS_Plotwise_Supply AS P
                    WHERE P.PlotOverDate IS NOT NULL
                      AND P.PlotOverDate > '1900-01-01'
                      AND {p_fy_expr} IN ({w_sql_in}) {p_filter}
                    GROUP BY {p_fy_expr}
                """),
                s_params,
            ).fetchall()
            p_map = {
                int(r.s): (
                    _f(r.supply_mt, 0),
                    round(_f(r.supply_mt) / _f(r.ext), 1) if _f(r.ext) > 0 else 0.0,
                )
                for r in p_rows
                if r.s is not None
            }

            r_rows = conn.execute(
                text(f"""
                    SELECT
                        {r_fy_expr} AS s,
                        SUM(ISNULL(R.Extent, 0)) AS reg_area,
                        COUNT(DISTINCT R.RyotM_UID) AS farmers
                    FROM dbo.MIS_CMS_Registration AS R
                    WHERE R.RegisteredDate IS NOT NULL
                      AND {r_fy_expr} IN ({w_sql_in}) {r_filter}
                    GROUP BY {r_fy_expr}
                """),
                s_params,
            ).fetchall()
            r_map = {int(r.s): (_f(r.reg_area, 0), _i(r.farmers)) for r in r_rows}
        else:
            # Compare 3 consecutive operational seasons (always include seasons with crushing data)
            avail_rows = conn.execute(
                text("SELECT DISTINCT CAST(wgt_season AS INT) AS s FROM dbo.mis_cms_weighment WHERE wgt_season IS NOT NULL ORDER BY s ASC")
            ).fetchall()
            wgt_seasons = [int(r[0]) for r in avail_rows if r[0]]
            if not wgt_seasons:
                seasons = [selected_season - 2, selected_season - 1, selected_season]
            else:
                eligible = [s for s in wgt_seasons if s <= selected_season]
                if len(eligible) >= 3:
                    seasons = eligible[-3:]
                else:
                    seasons = wgt_seasons[-3:]

            season_strs = [str(s) for s in seasons]
            w_sql_in = ", ".join(f":s{i}" for i in range(len(seasons)))
            s_params = {f"s{i}": seasons[i] for i in range(len(seasons))}
            s_params.update({f"ss{i}": season_strs[i] for i in range(len(seasons))})
            p_sql_in = ", ".join(f":ss{i}" for i in range(len(seasons)))
            if unit_upper != "ALL":
                s_params["unit_code"] = unit_upper
            if division_clean.upper() != "ALL":
                s_params["division_name"] = division_clean

            w_rows = conn.execute(
                text(f"""
                    SELECT CAST(W.wgt_season AS INT) AS s, SUM(ISNULL(W.NetWeight, 0)) AS crushed_mt
                    FROM dbo.mis_cms_weighment AS W
                    WHERE W.wgt_season IN ({w_sql_in}) {w_filter}
                    GROUP BY CAST(W.wgt_season AS INT)
                """),
                s_params,
            ).fetchall()
            w_map = {int(r.s): _f(r.crushed_mt, 0) for r in w_rows}

            p_rows = conn.execute(
                text(f"""
                    SELECT
                        TRY_CAST(P.season AS INT) AS s,
                        SUM(ISNULL(P.Crushed_Qty, 0)) AS supply_mt,
                        SUM(ISNULL(P.Extent, 0)) AS ext
                    FROM dbo.MIS_CMS_Plotwise_Supply AS P
                    WHERE P.season IN ({p_sql_in}) {p_filter}
                    GROUP BY TRY_CAST(P.season AS INT)
                """),
                s_params,
            ).fetchall()
            p_map = {
                int(r.s): (
                    _f(r.supply_mt, 0),
                    round(_f(r.supply_mt) / _f(r.ext), 1) if _f(r.ext) > 0 else 0.0,
                )
                for r in p_rows
                if r.s is not None
            }

            r_rows = conn.execute(
                text(f"""
                    SELECT
                        CAST(R.season AS INT) AS s,
                        SUM(ISNULL(R.Extent, 0)) AS reg_area,
                        COUNT(DISTINCT R.RyotM_UID) AS farmers
                    FROM dbo.MIS_CMS_Registration AS R
                    WHERE R.season IN ({w_sql_in}) {r_filter}
                    GROUP BY CAST(R.season AS INT)
                """),
                s_params,
            ).fetchall()
            r_map = {int(r.s): (_f(r.reg_area, 0), _i(r.farmers)) for r in r_rows}

        new_map, exit_map = self._fetch_farmer_count_maps(
            conn, seasons, unit_upper, division_clean, is_fy_mode
        )

        def _change_pct(vals: list[float]) -> float | None:
            if len(vals) < 2 or not vals[0]:
                return None
            return round(((vals[-1] - vals[0]) / vals[0]) * 100.0, 1)

        def _yoy_changes(vals: list[float]) -> list[float | None]:
            out: list[float | None] = []
            for idx, v in enumerate(vals):
                if idx == 0 or not vals[idx - 1]:
                    out.append(None)
                else:
                    out.append(round(((v - vals[idx - 1]) / vals[idx - 1]) * 100.0, 1))
            return out

        supply_vals = [p_map.get(s, (0.0, 0.0))[0] for s in seasons]
        crushed_vals = [w_map.get(s, 0.0) for s in seasons]
        yield_vals = [p_map.get(s, (0.0, 0.0))[1] for s in seasons]
        area_vals = [r_map.get(s, (0.0, 0))[0] for s in seasons]
        farmer_vals = [float(r_map.get(s, (0.0, 0))[1]) for s in seasons]
        new_farmer_vals = [float(new_map.get(s, 0)) for s in seasons]
        exit_farmer_vals = [float(exit_map.get(s, 0)) for s in seasons]

        metrics = [
            {"metric": "Cane Supply (MT)", "values": supply_vals, "yoy_changes": _yoy_changes(supply_vals), "change_pct": _change_pct(supply_vals), "decimals": 0},
            {"metric": "Cane Crushing (MT)", "values": crushed_vals, "yoy_changes": _yoy_changes(crushed_vals), "change_pct": _change_pct(crushed_vals), "decimals": 0},
            {"metric": "Yield (T/Acre)", "values": yield_vals, "yoy_changes": _yoy_changes(yield_vals), "change_pct": _change_pct(yield_vals), "decimals": 1},
            {"metric": "Registered Area (Acres)", "values": area_vals, "yoy_changes": _yoy_changes(area_vals), "change_pct": _change_pct(area_vals), "decimals": 0},
            {"metric": "Registered Farmers", "values": [int(v) for v in farmer_vals], "yoy_changes": _yoy_changes(farmer_vals), "change_pct": _change_pct(farmer_vals), "decimals": 0},
            {"metric": "Newly Registered Farmers", "values": [int(v) for v in new_farmer_vals], "yoy_changes": _yoy_changes(new_farmer_vals), "change_pct": _change_pct(new_farmer_vals), "decimals": 0},
            {"metric": "Exit Farmers", "values": [int(v) for v in exit_farmer_vals], "yoy_changes": _yoy_changes(exit_farmer_vals), "change_pct": _change_pct(exit_farmer_vals), "decimals": 0},
        ]

        return {
            "seasons": [{"season": s, "label": _season_label(s)} for s in seasons],
            "metrics": metrics,
        }

    def _build_variety_performance(
        self,
        conn,
        params: dict[str, Any],
        unit_upper: str,
        division_clean: str,
        range_start: date | None,
        range_end: date | None,
        is_fy_mode: bool = False,
    ) -> dict[str, Any]:
        p_filter = self._unit_div_clause(unit_upper, division_clean, "P.Location_cd", "P.Division_Name")
        p_date = self._date_clause("P.PlotOverDate", range_start, range_end)
        p_cond = self._season_clause("P.season", "season_str", is_fy_mode)

        rows = conn.execute(
            text(f"""
                SELECT
                    COALESCE(NULLIF(LTRIM(RTRIM(P.VarietyName)), ''), 'UNKNOWN') AS variety,
                    SUM(ISNULL(P.Extent, 0)) AS area_acres,
                    SUM(ISNULL(P.Crushed_Qty, 0)) AS crushed_mt
                FROM dbo.MIS_CMS_Plotwise_Supply AS P
                WHERE {p_cond} {p_filter} {p_date}
                GROUP BY COALESCE(NULLIF(LTRIM(RTRIM(P.VarietyName)), ''), 'UNKNOWN')
                ORDER BY crushed_mt DESC, area_acres DESC
            """),
            params,
        ).fetchall()

        mode = "harvest"
        if not rows:
            # Fallback to Registration varieties if Plotwise has no records yet (e.g., Season 2026)
            r_filter = self._unit_div_clause(unit_upper, division_clean, "R.location_cd", "R.division")
            r_date = self._date_clause("R.RegisteredDate", range_start, range_end)
            r_cond = self._season_clause("R.season", "season", is_fy_mode)
            rows = conn.execute(
                text(f"""
                    SELECT
                        COALESCE(NULLIF(LTRIM(RTRIM(R.varietyname)), ''), 'UNKNOWN') AS variety,
                        SUM(ISNULL(R.Extent, 0)) AS area_acres,
                        CAST(0 AS DECIMAL(18,2)) AS crushed_mt
                    FROM dbo.MIS_CMS_Registration AS R
                    WHERE {r_cond} {r_filter} {r_date}
                    GROUP BY COALESCE(NULLIF(LTRIM(RTRIM(R.varietyname)), ''), 'UNKNOWN')
                    ORDER BY area_acres DESC
                """),
                params,
            ).fetchall()
            mode = "registration"

        total_crushed = sum(_f(r.crushed_mt) for r in rows)
        total_area = sum(_f(r.area_acres) for r in rows)
        share_denom = total_crushed if (mode == "harvest" and total_crushed > 0) else total_area

        top_4 = rows[:4]
        rest = rows[4:]
        out_rows = []
        for r in top_4:
            area = _f(r.area_acres, 0)
            crushed = _f(r.crushed_mt, 0)
            raw_area = _f(r.area_acres)
            raw_cr = _f(r.crushed_mt)
            yld = round(raw_cr / raw_area, 1) if (raw_area > 0 and raw_cr > 0) else 0.0
            share = _pct(raw_cr if (mode == "harvest" and total_crushed > 0) else raw_area, share_denom, 1)
            out_rows.append(
                {
                    "variety": str(r.variety),
                    "area_acres": area,
                    "crushed_mt": crushed,
                    "yield_ta": yld,
                    "share_pct": share,
                }
            )

        if rest:
            r_area = sum(_f(r.area_acres) for r in rest)
            r_cr = sum(_f(r.crushed_mt) for r in rest)
            out_rows.append(
                {
                    "variety": "Others",
                    "area_acres": round(r_area, 0),
                    "crushed_mt": round(r_cr, 0),
                    "yield_ta": round(r_cr / r_area, 1) if (r_area > 0 and r_cr > 0) else 0.0,
                    "share_pct": _pct(r_cr if (mode == "harvest" and total_crushed > 0) else r_area, share_denom, 1),
                }
            )

        return {
            "mode": mode,
            "rows": out_rows,
            "total_varieties": len(rows),
        }

    def _build_support_and_spend_overview(
        self,
        conn,
        params: dict[str, Any],
        unit_upper: str,
        division_clean: str,
        range_start: date | None,
        range_end: date | None,
        is_fy_mode: bool = False,
    ) -> dict[str, Any]:
        # Mode 1: Crop Loan & Farmer Financing/Drip Coverage (MIS_CMS_Registration)
        r_filter = self._unit_div_clause(unit_upper, division_clean, "R.location_cd", "R.division")
        r_date = self._date_clause("R.RegisteredDate", range_start, range_end)
        r_cond = self._season_clause("R.season", "season", is_fy_mode)
        cat_rows = conn.execute(
            text(f"""
                SELECT
                    {ANALYTICS_FINANCING_CASE_SQL} AS category,
                    COUNT(DISTINCT R.RyotM_UID) AS farmers,
                    SUM(ISNULL(R.Extent, 0)) AS acres
                FROM dbo.MIS_CMS_Registration AS R
                WHERE {r_cond} {r_filter} {r_date}
                GROUP BY {ANALYTICS_FINANCING_CASE_SQL}
            """),
            params,
        ).fetchall()

        sorted_cats = sorted(cat_rows, key=lambda r: ANALYTICS_FINANCING_ORDER.get(str(r.category), 9))
        total_acres = sum(_f(r.acres, 1) for r in sorted_cats)
        loan_items = [
            {
                "name": str(r.category),
                "acres": _f(r.acres, 0),
                "farmers": _i(r.farmers),
                "pct": _pct(_f(r.acres), total_acres, 1),
            }
            for r in sorted_cats
            if _f(r.acres) > 0
        ]

        # Mode 2: Operational Harvest & Seed Setts Spend in ₹ Cr (mis_cms_weighment + MIS_CMS_Setts_Supply_Receipt)
        w_filter = self._unit_div_clause(unit_upper, division_clean, "W.Location_cd", "W.division")
        w_date = self._date_clause("W.WeighmentDate", range_start, range_end)
        w_cond = self._season_clause("W.wgt_season", "season", is_fy_mode)
        w_spend = conn.execute(
            text(f"""
                SELECT
                    SUM(ISNULL(W.NetWeight, 0) * ISNULL(W.CuttingRate, 0)) AS cutting_amt,
                    SUM(ISNULL(W.NetWeight, 0) * ISNULL(W.TransportRate, 0)) AS transport_amt
                FROM dbo.mis_cms_weighment AS W
                WHERE {w_cond} {w_filter} {w_date}
            """),
            params,
        ).fetchone()

        s_filter = self._unit_div_clause(unit_upper, division_clean, "S.Location_cd", "S.Rec_division")
        s_date = self._date_clause("S.Rec_Docdate", range_start, range_end)
        s_cond = self._season_clause("S.Rec_Season", "season", is_fy_mode)
        s_spend = conn.execute(
            text(f"""
                SELECT
                    SUM(ISNULL(S.Rec_Qtyintonnes, 0) * ISNULL(S.Rec_Rate, 0)) AS setts_amt,
                    SUM(ISNULL(S.Rec_tr_amount, 0) + ISNULL(S.Rec_tr_subs_amount, 0)) AS setts_trans_subs
                FROM dbo.MIS_CMS_Setts_Supply_Receipt AS S
                WHERE {s_cond} {s_filter} {s_date}
            """),
            params,
        ).fetchone()

        cutting_cr = _format_cr(_f(w_spend.cutting_amt if w_spend else 0))
        transport_cr = _format_cr(_f(w_spend.transport_amt if w_spend else 0))
        setts_cr = _format_cr(_f(s_spend.setts_amt if s_spend else 0))
        subs_cr = _format_cr(_f(s_spend.setts_trans_subs if s_spend else 0))
        total_spend_cr = round(cutting_cr + transport_cr + setts_cr + subs_cr, 2)

        spend_items = [
            {"name": "Cutting Charges", "amount_cr": cutting_cr, "pct": _pct(cutting_cr, total_spend_cr, 1)},
            {"name": "Transport Charges", "amount_cr": transport_cr, "pct": _pct(transport_cr, total_spend_cr, 1)},
            {"name": "Setts Seed Value", "amount_cr": setts_cr, "pct": _pct(setts_cr, total_spend_cr, 1)},
            {"name": "Setts Trans. & Subsidy", "amount_cr": subs_cr, "pct": _pct(subs_cr, total_spend_cr, 1)},
        ]
        spend_items = [it for it in spend_items if it["amount_cr"] > 0]

        return {
            "financing": {
                "total_acres": round(total_acres, 0),
                "crop_loan_acres": next((it["acres"] for it in loan_items if it["name"] == "Crop Loan"), 0),
                "items": loan_items,
            },
            "ops_spend": {
                "total_cr": total_spend_cr,
                "items": spend_items,
            },
            "source_note": ANALYTICS_SOURCE_NOTES["support_overview"],
        }

    @staticmethod
    def _build_key_insights(
        season: int,
        unit_upper: str,
        division_clean: str,
        target_achievement: dict[str, Any],
        conversion_funnel: dict[str, Any],
        division_performance: dict[str, Any],
        balance_disposal: dict[str, Any],
        season_comparison: dict[str, Any],
        is_fy_mode: bool = False,
    ) -> list[dict[str, Any]]:
        insights: list[dict[str, Any]] = []
        s_lbl = _season_label(season)
        cycle_word = "FY" if is_fy_mode else "Season"
        scope_lbl = (
            division_clean
            if division_clean.upper() != "ALL"
            else (ANALYTICS_UNIT_SHORT_LABELS.get(unit_upper, unit_upper) if unit_upper != "ALL" else "all 3 units")
        )

        # 1. Supply / Crushing YoY comparison
        comp_seasons = [s["season"] for s in season_comparison.get("seasons", [])]
        metrics_by_name = {m["metric"]: m for m in season_comparison.get("metrics", [])}
        supply_m = metrics_by_name.get("Cane Supply (MT)", {})
        yield_m = metrics_by_name.get("Yield (T/Acre)", {})
        reg_area_m = metrics_by_name.get("Registered Area (Acres)", {})

        if season in comp_seasons:
            idx = comp_seasons.index(season)
            cur_sup = supply_m.get("values", [0])[idx] if idx < len(supply_m.get("values", [])) else 0
            prev_sup = supply_m.get("values", [0])[idx - 1] if idx > 0 else 0
            if prev_sup > 0 and cur_sup > 0:
                diff_pct = round(((cur_sup - prev_sup) / prev_sup) * 100.0, 1)
                trend = "up" if diff_pct >= 0 else "down"
                direction_word = "up" if diff_pct >= 0 else "down"
                top_div = (division_performance.get("top_3") or [None])[0]
                if top_div and division_clean.upper() == "ALL":
                    top_note = (
                        f", led by {top_div['division']} ({top_div['unit_code']})"
                        if division_performance.get("mode") == "unit"
                        else f", led by {top_div['division']} ({top_div['unit_short']})"
                    )
                else:
                    top_note = ""
                insights.append(
                    {
                        "type": trend,
                        "headline": f"Cane supply is {direction_word} by {abs(diff_pct):.1f}%",
                        "detail": f"vs {_season_label(comp_seasons[idx - 1])} across {scope_lbl}{top_note}.",
                    }
                )
        else:
            # Standing season fallback (e.g. 2026)
            ach = target_achievement.get("achievement_pct", 0)
            insights.append(
                {
                    "type": "info",
                    "headline": f"{cycle_word} {s_lbl} is in planting & growth phase",
                    "detail": f"{_i(target_achievement.get('actual_acres', 0)):,} Acres registered ({ach:.1f}% of target).",
                }
            )

        # 2. Target achievement / registration change
        ach_pct = target_achievement.get("achievement_pct", 0)
        delta_pct = target_achievement.get("delta_pct")
        if delta_pct is not None:
            insights.append(
                {
                    "type": "up" if delta_pct >= 0 else "down",
                    "headline": f"Target achievement at {ach_pct:.1f}% ({'+' if delta_pct >= 0 else ''}{delta_pct:.1f}%)",
                    "detail": f"vs {target_achievement.get('prev_season_label')} ({_i(target_achievement.get('actual_acres', 0)):,} / {_i(target_achievement.get('target_acres', 0)):,} Acres).",
                }
            )
        elif reg_area_m.get("change_pct") is not None:
            chg = reg_area_m["change_pct"]
            insights.append(
                {
                    "type": "up" if chg >= 0 else "down",
                    "headline": f"Registered area shifted {'+' if chg >= 0 else ''}{chg:.1f}%",
                    "detail": f"across {scope_lbl} over the last 3 seasons.",
                }
            )

        # 3. Yield performance
        if season in comp_seasons:
            idx = comp_seasons.index(season)
            cur_y = yield_m.get("values", [0])[idx] if idx < len(yield_m.get("values", [])) else 0
            prev_y = yield_m.get("values", [0])[idx - 1] if idx > 0 else 0
            if prev_y > 0 and cur_y > 0:
                y_diff = round(((cur_y - prev_y) / prev_y) * 100.0, 1)
                insights.append(
                    {
                        "type": "up" if y_diff >= 0 else "down",
                        "headline": f"Cane yield {'improved' if y_diff >= 0 else 'declined'} by {abs(y_diff):.1f}%",
                        "detail": f"averaging {cur_y:.1f} T/Acre vs {prev_y:.1f} T/Acre in {_season_label(comp_seasons[idx - 1])}.",
                    }
                )

        # 4. Balance area & perished crop alert
        bal_ac = balance_disposal.get("balance_area_acres", 0)
        per_ac = balance_disposal.get("perished_acres", 0)
        per_note = f" ({_i(per_ac):,} Acres marked perished)" if per_ac > 0 else ""
        insights.append(
            {
                "type": "info",
                "headline": f"{_i(bal_ac):,} Acres standing balance area",
                "detail": f"awaiting harvest in {cycle_word} {s_lbl}{per_note}.",
            }
        )

        return insights[:4]
