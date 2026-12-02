"""
Knowledge Base: Historical Sugar Recovery Rate (Annual Report)
Authoritative Sugar Recovery Rate (%) from Sakthi Sugars Annual Report (Sugar_Data.xlsx).
"""

from typing import Any

KNOWLEDGE_METADATA: dict[str, Any] = {
    "source": "Sakthi Sugars Annual Report (Sugar_Data.xlsx), RECOVERY (%) column",
    "is_sql_table": False,
    "table_identifier": "historical_sugar_recovery_rate",
    "purpose": "Officially published annual sugar recovery rates (%) representing the percentage of sugar recovered from sugarcane processed at Sakthi Sugars mills.",
    
    "reported_data": [
        {"Year": 2021, "RecoveryRate": 8.96, "RecoveryRateStr": "8.96%"},
        {"Year": 2022, "RecoveryRate": 9.34, "RecoveryRateStr": "9.34%"},
        {"Year": 2023, "RecoveryRate": 9.41, "RecoveryRateStr": "9.41%"},
        {"Year": 2024, "RecoveryRate": 8.96, "RecoveryRateStr": "8.96%"},
        {"Year": 2025, "RecoveryRate": 8.18, "RecoveryRateStr": "8.18%"},
    ],

    "additional_verified_data": {
        2026: {"Year": 2026, "RecoveryRate": 7.91, "RecoveryRateStr": "7.91%"}
    },

    "benchmarks": {
        "period": "2021 to 2025",
        "highest": {"year": 2023, "recovery_rate": 9.41, "recovery_rate_str": "9.41%"},
        "lowest": {"year": 2025, "recovery_rate": 8.18, "recovery_rate_str": "8.18%"},
        "diff_2023_2025_pp": -1.23,
        "diff_2023_2025_pct": -13.07,
        "diff_2024_2025_pp": -0.78,
        "diff_2024_2025_pct": -8.71,
    },

    "business_terms": [
        "sugar recovery rate", "recovery rate", "recovery %", "recovery percentage",
        "sugar recovery", "annual recovery rate", "recovery trend", "highest recovery rate", "lowest recovery rate"
    ],

    "rules": [
        "Sugar Recovery Rate (%) is the reported percentage of sugar recovered from processed cane. Preserve exact 2 decimal places.",
        "Use ONLY the officially reported values from the Annual Report. Do NOT recalculate or derive these values.",
        "STRICT SCOPE: Only RECOVERY (%) column is in scope. All other columns (crushed, produced, turnover, profit, depreciation, dividend) are excluded.",
        "NOT IN SQL SERVER: This metric is stored directly in the Knowledge Base and is NOT stored in SQL Server operational tables. Do not generate SQL queries for it."
    ]
}


def is_recovery_rate_question(question: str) -> bool:
    """Check if the user question is asking about historical sugar recovery rate."""
    q_l = question.lower()
    recovery_terms = [
        "recovery rate", "recovery %", "recovery percentage",
        "sugar recovery", "recovery trend", "highest recovery",
        "lowest recovery", "recovery", "recoveries"
    ]
    return any(t in q_l for t in recovery_terms)


def get_recovery_rate_data() -> list[dict[str, Any]]:
    """Return historical sugar recovery rate dataset."""
    return [dict(item) for item in KNOWLEDGE_METADATA["reported_data"]]

