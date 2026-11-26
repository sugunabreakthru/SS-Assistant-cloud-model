import logging
import time
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Engine

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DataCoverage:
    domain: str
    available: bool
    min_date: date | None = None
    max_date: date | None = None
    calendar_years: tuple[int, ...] = ()
    financial_years: tuple[int, ...] = ()
    seasons: tuple[int, ...] = ()
    reason: str | None = None


_COVERAGE_SOURCES = {
    "cane_crushing": ("dbo.mis_cms_weighment", "WeighmentDate", "wgt_season"),
    "cane_supply": ("dbo.mis_cms_weighment", "WeighmentDate", "wgt_season"),
    "plotwise_supply": ("dbo.MIS_CMS_Plotwise_Supply", "DateOfPlantRatoon", "season"),
    "cane_registration": ("dbo.MIS_CMS_Registration", "DateOfPlantRatoon", "season"),
    "farmer_count": ("dbo.MIS_CMS_FARMER_COUNT_DATA1", "rep_date", None),
    "rainfall_weather": ("dbo.MIS_Rainfall_data", "DocumentDate", "season"),
}


class DataAvailabilityService:
    """Reads and briefly caches date and season coverage from approved business tables."""

    def __init__(self, engine: Engine | None = None, cache_seconds: int = 300):
        self.engine = engine
        self.cache_seconds = cache_seconds
        self._cache: dict[str, tuple[float, DataCoverage]] = {}

    def get_coverage(self, domain: str) -> DataCoverage:
        source = _COVERAGE_SOURCES.get(domain)
        if source is None:
            return DataCoverage(
                domain=domain,
                available=False,
                reason="No date-coverage source is configured for this business domain.",
            )

        cached = self._cache.get(domain)
        if cached and time.monotonic() - cached[0] < self.cache_seconds:
            return cached[1]

        if self.engine is None:
            return DataCoverage(
                domain=domain,
                available=False,
                reason="Database engine is not configured.",
            )

        table, date_column, season_column = source
        try:
            with self.engine.connect() as connection:
                date_row = connection.execute(
                    text(
                        f"SELECT MIN([{date_column}]) AS min_date, "
                        f"MAX([{date_column}]) AS max_date FROM {table}"
                    )
                ).mappings().one()

                calendar_years = self._read_years(
                    connection,
                    f"SELECT DISTINCT YEAR([{date_column}]) AS period_year "
                    f"FROM {table} WHERE [{date_column}] IS NOT NULL "
                    f"ORDER BY period_year",
                )
                financial_years = self._read_years(
                    connection,
                    f"SELECT DISTINCT CASE WHEN MONTH([{date_column}]) >= 4 "
                    f"THEN YEAR([{date_column}]) ELSE YEAR([{date_column}]) - 1 "
                    f"END AS period_year FROM {table} "
                    f"WHERE [{date_column}] IS NOT NULL ORDER BY period_year",
                )
                seasons = (
                    self._read_years(
                        connection,
                        f"SELECT DISTINCT TRY_CONVERT(int, [{season_column}]) AS period_year "
                        f"FROM {table} WHERE TRY_CONVERT(int, [{season_column}]) IS NOT NULL "
                        f"ORDER BY period_year",
                    )
                    if season_column
                    else ()
                )

            coverage = DataCoverage(
                domain=domain,
                available=date_row["min_date"] is not None or bool(seasons),
                min_date=self._as_date(date_row["min_date"]),
                max_date=self._as_date(date_row["max_date"]),
                calendar_years=calendar_years,
                financial_years=financial_years,
                seasons=seasons,
                reason=None if date_row["min_date"] is not None or seasons else "No records found.",
            )
            self._cache[domain] = (time.monotonic(), coverage)
            return coverage
        except Exception as exc:
            logger.warning(
                "Could not load data coverage for domain %s: %s", domain, exc
            )
            return DataCoverage(
                domain=domain,
                available=False,
                reason=f"Coverage lookup failed: {exc}",
            )

    @staticmethod
    def _read_years(connection: Any, query: str) -> tuple[int, ...]:
        return tuple(
            sorted(
                {
                    int(row[0])
                    for row in connection.execute(text(query)).fetchall()
                    if row[0] is not None
                }
            )
        )

    @staticmethod
    def _as_date(value: Any) -> date | None:
        if isinstance(value, datetime):
            return value.date()
        if isinstance(value, date):
            return value
        return None

    def check_period(
        self,
        domain: str,
        period_type: str | None,
        years: tuple[int, ...],
    ) -> tuple[str, DataCoverage]:
        """Return available, unavailable, or unknown without guessing when metadata is offline."""
        coverage = self.get_coverage(domain)
        if not years:
            return "not_requested", coverage
        if not coverage.available:
            return "unknown", coverage

        if period_type == "financial_year":
            known_years = coverage.financial_years
        elif period_type == "season":
            known_years = coverage.seasons
        else:
            known_years = coverage.calendar_years

        if known_years:
            if all(year in known_years for year in years):
                return "available", coverage
            if (
                period_type == "season"
                and domain in {"cane_crushing", "cane_supply"}
                and coverage.seasons
                and coverage.max_date
                and all(
                    year == max(coverage.seasons) + 1
                    and coverage.max_date.year >= year
                    for year in years
                )
            ):
                # The weighbridge's active season is one greater than its stored batch season.
                return "available", coverage
            return "unavailable", coverage

        if coverage.min_date and coverage.max_date:
            min_year = coverage.min_date.year
            max_year = coverage.max_date.year
            if all(min_year <= year <= max_year for year in years):
                return "available", coverage
            return "unavailable", coverage

        return "unknown", coverage
