from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError


class SQLExecutor:
    """
    Executes SQL queries that have already passed validation.

    This class does not generate or validate SQL.
    """

    def __init__(
        self,
        engine: Engine | None = None,
        query_timeout_seconds: int = 30,
        max_result_rows: int = 1000,
    ):
        if query_timeout_seconds <= 0:
            raise ValueError("query_timeout_seconds must be greater than zero.")
        if max_result_rows <= 0:
            raise ValueError("max_result_rows must be greater than zero.")
        self.engine = engine
        self.query_timeout_seconds = query_timeout_seconds
        self.max_result_rows = max_result_rows

    def execute(self, sql: str) -> dict[str, Any]:
        """
        Execute a validated read-only SQL query.

        The actual SQL Server connection will be supplied
        later when database credentials are available.
        """

        if not sql or not sql.strip():
            return {
                "success": False,
                "message": "SQL query is empty.",
                "columns": [],
                "rows": [],
                "row_count": 0,
            }

        if self.engine is None:
            return {
                "success": False,
                "message": "SQL Server connection is not configured yet.",
                "columns": [],
                "rows": [],
                "row_count": 0,
            }

        import time
        max_retries = 2
        for attempt in range(max_retries):
            try:
                with self.engine.connect() as connection:
                    proxied_connection = connection.connection
                    driver_connection = getattr(
                        proxied_connection,
                        "driver_connection",
                        proxied_connection,
                    )
                    if not hasattr(driver_connection, "timeout"):
                        return {
                            "success": False,
                            "message": "The database driver does not support query timeouts.",
                            "columns": [],
                            "rows": [],
                            "row_count": 0,
                        }
                    try:
                        driver_connection.timeout = self.query_timeout_seconds
                    except Exception as exc:
                        return {
                            "success": False,
                            "message": f"Could not apply the database query timeout: {exc}",
                            "columns": [],
                            "rows": [],
                            "row_count": 0,
                        }
                    result = connection.execute(text(sql))

                    columns = list(result.keys())
                    fetched_rows = result.fetchmany(self.max_result_rows + 1)
                    truncated = len(fetched_rows) > self.max_result_rows
                    rows = [
                        dict(row._mapping)
                        for row in fetched_rows[: self.max_result_rows]
                    ]

                    return {
                        "success": True,
                        "message": (
                            f"SQL query results were limited to {self.max_result_rows} rows."
                            if truncated
                            else "SQL query executed successfully."
                        ),
                        "columns": columns,
                        "rows": rows,
                        "row_count": len(rows),
                        "truncated": truncated,
                        "result_limit": self.max_result_rows,
                    }

            except SQLAlchemyError as exc:
                if attempt < max_retries - 1 and ("08001" in str(exc) or "timeout" in str(exc).lower() or "communication link" in str(exc).lower()):
                    time.sleep(1.0)
                    continue
                return {
                    "success": False,
                    "message": f"SQL execution failed: {exc}",
                    "columns": [],
                    "rows": [],
                    "row_count": 0,
                }