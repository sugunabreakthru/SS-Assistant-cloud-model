from typing import Any

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError

from knowledge_base.relationships.table_relationships import get_relationship


class SQLValidator:
    """
    Validates LLM-generated SQL before execution.

    This application is READ-ONLY.

    Allowed:
        - SELECT
        - SELECT with JOIN
        - SELECT with WHERE
        - SELECT with GROUP BY
        - SELECT with ORDER BY
        - SELECT with subqueries
        - WITH ... SELECT (CTE)
        - UNION / UNION ALL

    Rejected:
        - Any write operation
        - Any schema-changing operation
        - Multiple SQL statements
        - Unauthorized tables

    This class does not execute SQL.
    """

    def validate(
        self,
        sql: str,
        allowed_tables: set[str] | None = None,
        allowed_columns: dict[str, set[str]] | None = None,
        allowed_schemas: set[str] | None = None,
    ) -> dict[str, Any]:
        """
        Validate a SQL query.

        Returns:
            {
                "valid": bool,
                "message": str,
                "sql": str,
                "tables": list[str]
            }
        """

        # --------------------------------------------------
        # 1. Check empty SQL
        # --------------------------------------------------

        if not sql or not sql.strip():
            return self._failure(
                "SQL query is empty.",
                sql,
            )

        # --------------------------------------------------
        # 2. Clean LLM markdown
        # --------------------------------------------------

        sql = self._clean_sql(sql)

        # --------------------------------------------------
        # 3. Parse as Microsoft SQL Server / T-SQL
        # --------------------------------------------------

        try:
            statements = sqlglot.parse(
                sql,
                read="tsql",
            )

        except ParseError as exc:
            return self._failure(
                f"Invalid SQL syntax: {exc}",
                sql,
                is_syntax_error=True,
            )

        except Exception as exc:
            return self._failure(
                f"SQL parsing failed: {exc}",
                sql,
                is_syntax_error=True,
            )

        # --------------------------------------------------
        # 4. Only one statement is allowed
        # --------------------------------------------------

        if len(statements) != 1:
            return self._failure(
                "Only one SQL statement is allowed.",
                sql,
            )

        tree = statements[0]

        schemas = {schema.casefold() for schema in (allowed_schemas or {"dbo"})}
        for table in tree.find_all(exp.Table):
            if table.catalog:
                return self._failure(
                    "Cross-database table references are not allowed.",
                    sql,
                )
            if table.db and table.db.casefold() not in schemas:
                return self._failure(
                    f"Query references unauthorized schema '{table.db}'.",
                    sql,
                )

        # --------------------------------------------------
        # 5. Check read-only
        # --------------------------------------------------

        if not self._is_read_only(tree):
            return self._failure(
                "Only read-only SELECT queries are allowed.",
                sql,
            )

        # --------------------------------------------------
        # 6. Extract tables
        # --------------------------------------------------

        used_tables = self._get_used_tables(tree)

        # --------------------------------------------------
        # 7. Check allowed tables
        # --------------------------------------------------

        if allowed_tables is not None:

            allowed_normalized = {
                self._normalize_table_name(table)
                for table in allowed_tables
            }

            unauthorized_tables = {
                table
                for table in used_tables
                if self._normalize_table_name(table)
                not in allowed_normalized
            }

            if unauthorized_tables:
                return self._failure(
                    "Query references unauthorized table(s): "
                    + ", ".join(sorted(unauthorized_tables)),
                    sql,
                    sorted(used_tables),
                )

        if allowed_columns is not None:
            column_error = self._validate_columns(
                tree,
                used_tables,
                allowed_columns,
            )
            if column_error:
                return self._failure(column_error, sql, sorted(used_tables))

        join_error = self._validate_joins(tree)
        if join_error:
            return self._failure(join_error, sql, sorted(used_tables))

        # --------------------------------------------------
        # 8. Check for aggregates inside GROUP BY (T-SQL Error 144)
        # --------------------------------------------------

        for group in tree.find_all(exp.Group):
            for expr in group.expressions:
                if expr.find(exp.AggFunc) is not None:
                    return self._failure(
                        "Cannot use an aggregate function (e.g. SUM, AVG) in the GROUP BY clause (SQL Server Error 144). Calculate the value in a CTE first.",
                        sql,
                        sorted(used_tables),
                        is_syntax_error=True,
                    )

        # --------------------------------------------------
        # 9. Check for outer SELECT missing FROM clause (truncated query)
        # --------------------------------------------------

        if isinstance(tree, exp.Select):
            outer_from = tree.args.get("from_")
            if outer_from is None:
                has_col_aliases = any(
                    col.table
                    for expr in tree.expressions
                    for col in (expr.find_all(exp.Column) if not isinstance(expr, exp.Column) else [expr])
                )
                if has_col_aliases or tree.args.get("with_"):
                    return self._failure(
                        "The outer SELECT statement is missing a FROM clause (references table columns or a CTE without selecting FROM a table/CTE). The query appears incomplete or truncated.",
                        sql,
                        sorted(used_tables),
                        is_syntax_error=True,
                    )

        # --------------------------------------------------
        # 10. Validation successful
        # --------------------------------------------------

        return {
            "valid": True,
            "message": "SQL query passed read-only validation.",
            "sql": sql,
            "tables": sorted(used_tables),
        }

    def _validate_columns(
        self,
        tree: exp.Expression,
        used_tables: set[str],
        allowed_columns: dict[str, set[str]],
    ) -> str | None:
        normalized_columns = {
            self._normalize_table_name(table): {column.casefold() for column in columns}
            for table, columns in allowed_columns.items()
        }
        for table, columns in list(normalized_columns.items()):
            normalized_columns.setdefault(table.split(".")[-1], columns)
        columns_by_table: dict[str, set[str]] = {}
        for table_name in used_tables:
            table_key = self._normalize_table_name(table_name)
            table_leaf = table_key.split(".")[-1]
            columns = normalized_columns.get(table_key) or normalized_columns.get(table_leaf)
            if columns is not None:
                columns_by_table[table_key] = columns

        table_aliases: dict[str, str] = {}
        derived_aliases = {
            str(node.alias_or_name).casefold()
            for node in tree.find_all(exp.CTE)
            if node.alias_or_name
        }
        for table in tree.find_all(exp.Table):
            if table.name.casefold() in derived_aliases and table.alias_or_name:
                derived_aliases.add(str(table.alias_or_name).casefold())
            table_key = self._normalize_table_name(self._table_full_name(table))
            if table_key not in {
                self._normalize_table_name(name) for name in used_tables
            }:
                continue
            table_aliases[str(table.alias_or_name).casefold()] = table_key
            table_aliases[table.name.casefold()] = table_key

        for subquery in tree.find_all(exp.Subquery):
            if subquery.alias_or_name:
                derived_aliases.add(str(subquery.alias_or_name).casefold())
        output_aliases = {
            str(alias.alias).casefold()
            for alias in tree.find_all(exp.Alias)
            if alias.alias
        }

        for column in tree.find_all(exp.Column):
            column_name = str(column.name).casefold()
            if not column_name or column_name == "*":
                continue
            qualifier = str(column.table).casefold() if column.table else ""
            if qualifier in derived_aliases:
                continue
            if qualifier:
                table_key = table_aliases.get(qualifier)
                if table_key is None:
                    return f"Column '{column.name}' uses an unknown table or alias '{column.table}'."
                if column_name not in columns_by_table.get(table_key, set()):
                    return f"Column '{column.name}' is not allowed for table '{table_key}'."
            elif column_name not in output_aliases and not any(
                column_name in columns for columns in columns_by_table.values()
            ):
                return f"Column '{column.name}' is not present in the allowed schema."
        return None

    @staticmethod
    def _validate_joins(tree: exp.Expression) -> str | None:
        cte_sources = {
            str(cte.alias_or_name).casefold(): SQLValidator._base_tables(cte.this)
            for cte in tree.find_all(exp.CTE)
            if cte.alias_or_name
        }
        # Recursively expand CTE sources to underlying physical tables
        changed = True
        while changed:
            changed = False
            for cte_name, bases in list(cte_sources.items()):
                expanded = []
                for b in bases:
                    if b in cte_sources:
                        expanded.extend(cte_sources[b])
                        changed = True
                    else:
                        expanded.append(b)
                cte_sources[cte_name] = expanded

        for select in tree.find_all(exp.Select):
            from_clause = select.args.get("from_")
            known_tables = SQLValidator._relationship_tables(from_clause, cte_sources)
            for join in select.args.get("joins") or []:
                joined_tables = SQLValidator._relationship_tables(join.this, cte_sources)
                for joined in joined_tables:
                    # Allow self-joins or joins where joined table matches existing table/CTE source
                    if known_tables and not any(
                        existing == joined or get_relationship(existing, joined) for existing in known_tables
                    ):
                        return (
                            f"Join between '{known_tables[-1]}' and '{joined}' "
                            "is not defined in the verified business relationships."
                        )
                known_tables.extend(joined_tables)
        return None

    @staticmethod
    def _relationship_tables(
        node: exp.Expression | None,
        cte_sources: dict[str, list[str]],
    ) -> list[str]:
        tables = []
        if node is None:
            return tables
        for table in node.find_all(exp.Table):
            if table.catalog:
                continue
            name = table.name.casefold()
            tables.extend(cte_sources.get(name, [name]))
        return tables

    @staticmethod
    def _base_tables(node: exp.Expression | None) -> list[str]:
        if node is None:
            return []
        tables = []
        for table in node.find_all(exp.Table):
            if table.catalog:
                continue
            tables.append(table.name.casefold())
        return tables

    @staticmethod
    def _table_full_name(table: exp.Table) -> str:
        return ".".join(part for part in (table.db, table.name) if part)

    # ======================================================
    # READ-ONLY CHECK
    # ======================================================

    @staticmethod
    def _is_read_only(
        tree: exp.Expression,
    ) -> bool:
        """
        Allow only read-oriented SQL statements.
        """

        # Explicitly reject write/schema operations.
        forbidden_types = (
            exp.Insert,
            exp.Update,
            exp.Delete,
            exp.Merge,
            exp.Create,
            exp.Alter,
            exp.Drop,
            exp.Command,
            getattr(exp, "Truncate", exp.Command),
            getattr(exp, "Into", exp.Command),
        )

        for forbidden_type in forbidden_types:
            if tree.find(forbidden_type):
                return False

        # Check for SELECT.
        if tree.find(exp.Select) is None:
            return False

        # Root expression must represent a read query.
        allowed_roots = (
            exp.Select,
            exp.Union,
            exp.Intersect,
            exp.Except,
        )

        if isinstance(tree, allowed_roots):
            return True

        # CTEs are generally represented as a SELECT
        # with a WITH clause.
        if tree.find(exp.Select) is not None:
            return True

        return False

    # ======================================================
    # TABLE EXTRACTION
    # ======================================================

    @staticmethod
    def _get_used_tables(
        tree: exp.Expression,
    ) -> set[str]:
        """
        Extract table names referenced by the SQL query, excluding
        Common Table Expression (CTE) aliases defined in WITH clauses.
        """
        cte_names = {
            str(cte.alias_or_name).lower().strip("[]\"'`")
            for cte in tree.find_all(exp.CTE)
            if cte.alias_or_name
        }

        tables: set[str] = set()

        for table in tree.find_all(exp.Table):
            catalog = table.args.get("catalog")
            db = table.args.get("db")
            name = table.args.get("this")

            parts = []

            if catalog:
                parts.append(str(catalog))

            if db:
                parts.append(str(db))

            if name:
                parts.append(str(name))

            if parts:
                raw_name = str(name).strip("[]\"'`").lower() if name else ""
                # Skip if this is a CTE reference (no schema/db prefix and matches defined CTE name)
                if len(parts) == 1 and raw_name in cte_names:
                    continue
                tables.add(".".join(parts))

        return tables

    # ======================================================
    # TABLE NAME NORMALIZATION
    # ======================================================

    @staticmethod
    def _normalize_table_name(
        table_name: str,
    ) -> str:
        """
        Normalize table names for comparison.

        Examples:

            dbo.Crushing
            DBO.Crushing
            [dbo].[Crushing]

        become comparable.
        """

        normalized = table_name.strip().lower()

        normalized = normalized.replace("[", "")
        normalized = normalized.replace("]", "")

        return normalized

    # ======================================================
    # CLEAN LLM OUTPUT
    # ======================================================

    @staticmethod
    def _clean_sql(sql: str) -> str:
        """
        Remove Markdown code fences from LLM output.
        """

        sql = sql.strip()

        if sql.startswith("```sql"):
            sql = sql[len("```sql"):].strip()

        elif sql.startswith("```SQL"):
            sql = sql[len("```SQL"):].strip()

        elif sql.startswith("```"):
            sql = sql[len("```"):].strip()

        if sql.endswith("```"):
            sql = sql[:-3].strip()

        return sql

    # ======================================================
    # FAILURE RESPONSE
    # ======================================================

    @staticmethod
    def _failure(
        message: str,
        sql: str | None,
        tables: list[str] | None = None,
        is_syntax_error: bool = False,
    ) -> dict[str, Any]:
        """
        Return a consistent validation failure response.
        """

        return {
            "valid": False,
            "message": message,
            "sql": sql,
            "tables": tables or [],
            "is_syntax_error": is_syntax_error,
        }