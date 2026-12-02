"""
Automated Governance Regression Test Suite for Sakthi Sugars AI Assistant.
Validates:
1. Existing valid business questions reach the correct pipeline.
2. Natural-language variations for all 20+ major business capabilities resolve correctly.
3. SQL + Knowledge questions resolve correctly.
4. Ambiguous queries ask for clarification instead of returning OUT_OF_SCOPE.
5. Unsupported / out-of-domain requests remain strictly blocked.
6. Unsupported internal departments (HR, payroll, bank accounts) remain blocked.
7. Supported capabilities with unavailable years return SUPPORTED_BUT_NO_DATA.
"""

import sys
import os
from pathlib import Path
import pytest

_BACKEND_DIR = str(Path(__file__).resolve().parent.parent)
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from orchestrator.query_governance import QueryGovernanceService, QueryDecision
from services.data_availability import DataCoverage


class FixtureAvailability:
    """Mock availability service with verified project coverage."""
    def check_period(self, domain, period_type, years):
        if any(year < 2010 or year > 2026 for year in years):
            return "unavailable", DataCoverage(
                domain=domain,
                available=True,
                calendar_years=tuple(range(2010, 2027)),
                financial_years=tuple(range(2010, 2027)),
                seasons=(2023, 2024, 2025, 2026),
            )
        return "available", DataCoverage(
            domain=domain,
            available=True,
            calendar_years=tuple(range(2010, 2027)),
            financial_years=tuple(range(2010, 2027)),
            seasons=(2023, 2024, 2025, 2026),
        )


def build_governance():
    return QueryGovernanceService(availability_service=FixtureAvailability())


# ==============================================================================
# 1. Existing Valid Questions
# ==============================================================================

def test_existing_valid_questions():
    gov = build_governance()
    questions = [
        ("Show cane crushing for 2025", "IN_SCOPE", "cane_crushing"),
        ("Give me registration for FY 2025", "IN_SCOPE", "cane_registration"),
        ("2025 division wise yield", "IN_SCOPE", "plotwise_supply"),
        ("Farmer count for 2024", "IN_SCOPE", "farmer_count"),
        ("Show rainfall by division", "IN_SCOPE", "rainfall_weather"),
    ]
    for q, expected_scope, expected_domain in questions:
        dec = gov.evaluate(q)
        assert dec.scope == expected_scope, f"Failed scope for {q}"
        assert dec.llm_required is True, f"LLM required failed for {q}"
        assert dec.business_domain == expected_domain, f"Domain mismatch for {q}: {dec.business_domain} vs {expected_domain}"


# ==============================================================================
# 2. Natural Language Variations for Major Business Capabilities
# ==============================================================================

def test_cane_crushing_natural_variations():
    gov = build_governance()
    questions = [
        "How much cane was crushed in 2025?",
        "What was the total crushing in 2025?",
        "Give me the factory crushing for 2025.",
        "Show total cane crushed during 2025.",
        "What was our crushing performance in 2025?",
        "How much cane did SNR crush?",
        "How did the factory perform last season?",
        "Which division had the highest crushing?",
        "What was the monthly crushing trend?",
        "Show plant vs ratoon crushing.",
    ]
    for q in questions:
        dec = gov.evaluate(q)
        assert dec.scope in {"IN_SCOPE", "UNCERTAIN"}, f"Failed for {q}: {dec.scope}"
        assert dec.llm_required is True, f"LLM required failed for {q}"
        assert dec.status in {"IN_SCOPE", "UNCERTAIN"}, f"Status failed for {q}: {dec.status}"


def test_cane_supply_variations():
    gov = build_governance()
    questions = [
        "Give me the cane received during the previous season.",
        "Which division supplies the highest quantity of cane?",
        "Show registered vs unregistered cane supply",
        "Total cane supplied for the latest season",
        "Broker and other mills cane deliveries",
    ]
    for q in questions:
        dec = gov.evaluate(q)
        assert dec.scope in {"IN_SCOPE", "UNCERTAIN"}, f"Failed for {q}: {dec.scope}"
        assert dec.llm_required is True
        assert dec.business_domain in {"cane_supply", "cane_crushing"}


def test_registration_and_cultivated_area_variations():
    gov = build_governance()
    questions = [
        "How many farmers are registered in Unit 1?",
        "How many acres of sugar cultivated under Sakthinagar?",
        "What is the total registered extent for 2025?",
        "Planted area and ratoon area for FY 2025",
        "Compare unit-wise cane registration during the 2025 season",
    ]
    for q in questions:
        dec = gov.evaluate(q)
        assert dec.scope == "IN_SCOPE"
        assert dec.llm_required is True
        assert dec.business_domain == "cane_registration"


def test_plotwise_yield_variations():
    gov = build_governance()
    questions = [
        "Past 5 years cane supplied, extent and yield of the 3 units",
        "Sectionwise figures - Cane Supplied-extent-avg Yield - 3 units",
        "Average yield by division for 2024",
        "Farmers with yield greater than 40T per acre",
        "Give a Variety - Age - Yield Slab for the FY - 3 units separately.",
    ]
    for q in questions:
        dec = gov.evaluate(q)
        assert dec.scope == "IN_SCOPE"
        assert dec.llm_required is True
        assert dec.business_domain == "plotwise_supply"


def test_balance_area_and_standing_crop_variations():
    gov = build_governance()
    questions = [
        "Get me the Balance area of cane for the day .",
        "Pending harvest balance",
        "Standing crop balance area in Unit 1",
        "Plant ratoon breakup for the balance area of cane",
        "Monthly MD registration review balance area",
    ]
    for q in questions:
        dec = gov.evaluate(q)
        assert dec.scope == "IN_SCOPE"
        assert dec.llm_required is True
        assert dec.business_domain == "cane_balance_area"


def test_active_farmer_count_variations():
    gov = build_governance()
    questions = [
        "Active farmer count for 2024",
        "Closing extent and closing nos in Unit 1",
        "Net farmer count after discontinued farmers",
        "How many farmers exited from sugar cane cultivation?",
    ]
    for q in questions:
        dec = gov.evaluate(q)
        assert dec.scope == "IN_SCOPE"
        assert dec.llm_required is True
        assert dec.business_domain == "farmer_count"


def test_mechanized_harvesting_variations():
    gov = build_governance()
    questions = [
        "Show mechanized harvesting eligibility",
        "Fields facilitating mechanized harvesting >= 4.5 ft spacing",
        "In unit 1 how many harvesting are done by machine?",
        "Machine harvesting vs manual cutting comparison",
    ]
    for q in questions:
        dec = gov.evaluate(q)
        assert dec.scope == "IN_SCOPE"
        assert dec.llm_required is True
        assert dec.business_domain in {"mechanized_harvesting", "cane_crushing", "plotwise_supply"}


def test_rainfall_and_weather_variations():
    gov = build_governance()
    questions = [
        "Show rainfall by division",
        "Daily rainfall in Bhavani division for June 2025",
        "Compare rainfall and cane supply across seasons",
        "Weather impact on crushing: temperature and rainfall",
    ]
    for q in questions:
        dec = gov.evaluate(q)
        assert dec.scope == "IN_SCOPE"
        assert dec.llm_required is True
        assert dec.business_domain == "rainfall_weather"


def test_disposal_loss_and_crop_damage_variations():
    gov = build_governance()
    questions = [
        "Show perished cane and crop loss",
        "Cane cut for local crushing and jaggery in 2025",
        "Otherwise disposal extent (OD extent) across divisions",
    ]
    for q in questions:
        dec = gov.evaluate(q)
        assert dec.scope == "IN_SCOPE"
        assert dec.llm_required is True
        assert dec.business_domain == "plot_disposal_loss"


def test_target_vs_achievement_variations():
    gov = build_governance()
    questions = [
        "Target vs achievement divisionwise for FY 2025",
        "Give the planting targets and achievement",
        "Compare the three units' registration targets and achievements",
    ]
    for q in questions:
        dec = gov.evaluate(q)
        assert dec.scope == "IN_SCOPE"
        assert dec.llm_required is True
        assert dec.business_domain == "target_vs_achievement"


def test_setts_supply_and_cane_diversion():
    gov = build_governance()
    cases = [
        ("Show cane diversion between units", "cane_diversion"),
        ("Setts supply and seed distribution for 2025", "setts_supply"),
    ]
    for q, exp_domain in cases:
        dec = gov.evaluate(q)
        assert dec.scope == "IN_SCOPE"
        assert dec.llm_required is True
        assert dec.business_domain == exp_domain


def test_farmer_holding_and_drip():
    gov = build_governance()
    questions = [
        "Get me the Large Ryots in Numbers , who have Drip facility at their disposal",
        "Get me the Small Ryots in Numbers , who do not have drips in their fields for irrigation",
        "Split up of Small, Medium, Large Ryots - Cane extent and Cane Supplied",
    ]
    for q in questions:
        dec = gov.evaluate(q)
        assert dec.scope == "IN_SCOPE"
        assert dec.llm_required is True


def test_sugar_recovery_rate_knowledge_base():
    gov = build_governance()
    questions = [
        "What is the sugar recovery rate for 2025?",
        "Compare recovery rates from 2021 to 2025",
        "Highest recovery rate recorded by Sakthi Sugars",
        "What was the recovery rate in the year 2023?",
    ]
    for q in questions:
        dec = gov.evaluate(q)
        assert dec.scope == "IN_SCOPE"
        assert dec.llm_required is True
        assert dec.business_domain == "historical_sugar_recovery_rate"


def test_administrative_hierarchy_exploration():
    gov = build_governance()
    questions = [
        "List the divisions in Unit 1",
        "list all the divisions",
        "list all the units?",
        "List down the divisions that are available in the database.",
        "How many divisions are involved in the sugarcane operations",
        "How many villages are in Unit 1?",
    ]
    for q in questions:
        dec = gov.evaluate(q)
        assert dec.scope in {"IN_SCOPE", "UNCERTAIN"}, f"Failed for {q}: {dec.scope}"
        assert dec.llm_required is True


def test_business_knowledge_questions():
    gov = build_governance()
    questions = [
        ("What is the financial year followed by Sakthi Sugars?", "calendar_seasons_master", "business_knowledge"),
        ("What is ratoon?", "cane_registration", "business_knowledge"),
        ("How they calculate the age of a cane ?", "cane_crushing", "business_knowledge"),
        ("What is SNR, SGA, and MOD in sakthi sugars?", "calendar_seasons_master", "business_knowledge"),
        ("Tell me about Sakthi Sugars and list the divisions.", "calendar_seasons_master", "business_knowledge"),
    ]
    for q, dom1, dom2 in questions:
        dec = gov.evaluate(q)
        assert dec.scope in {"IN_SCOPE", "UNCERTAIN"}, f"Failed for {q}: {dec.scope}"
        assert dec.llm_required is True
        assert dec.status in {"IN_SCOPE", "UNCERTAIN"}


def test_follow_up_refinement_queries():
    gov = build_governance()
    questions = [
        "Now show it by division.",
        "i need unit 1 alone.",
        "i am asking for only unit 2",
        "just give only for unit 3",
        "Compare that with 2024.",
        "Provide the same data by unit.",
        "provide it in unit wise",
        "All divisions",
        "all available years",
        "only AMMAPET",
        "GOBI (WEST)",
    ]
    for q in questions:
        dec = gov.evaluate(q)
        assert dec.scope in {"IN_SCOPE", "UNCERTAIN"}, f"Failed for {q}: {dec.scope}"
        assert dec.llm_required is True


# ==============================================================================
# 3. SQL + Knowledge Questions
# ==============================================================================

def test_sql_plus_knowledge_questions():
    gov = build_governance()

    dec1 = gov.evaluate("How much cane was crushed in FY 2025-26?")
    assert dec1.scope == "IN_SCOPE"
    assert dec1.llm_required is True
    assert dec1.filters.get("financial_year") == 2025
    assert dec1.filters.get("period_type") == "financial_year"

    dec2 = gov.evaluate("Give cane crushing for FY 2024-25")
    assert dec2.scope == "IN_SCOPE"
    assert dec2.filters.get("financial_year") == 2024

    dec3 = gov.evaluate("Compare crushing between the 2024 and 2025 seasons.")
    assert dec3.scope == "IN_SCOPE"
    assert dec3.filters.get("season") == [2024, 2025] or dec3.filters.get("season") == 2024


# ==============================================================================
# 4. Ambiguous Questions (Clarification Required, NEVER OUT_OF_SCOPE)
# ==============================================================================

def test_ambiguous_queries_trigger_clarification():
    gov = build_governance()

    yield_cases = [
        "Show yield.",
        "Show yield",
        "average yield",
        "give me the yield",
        "please show average yield",
    ]
    for q in yield_cases:
        dec = gov.evaluate(q)
        assert dec.scope == "SUPPORTED_BUT_AMBIGUOUS", f"Failed for {q}: {dec.scope}"
        assert dec.action == "CLARIFY"
        assert dec.llm_required is False
        assert "period" in dec.missing_context or "season" in dec.missing_context
        assert dec.status == "SUPPORTED_BUT_AMBIGUOUS"

    history_cases = [
        "Show farmer history.",
        "Show farmer history",
        "plot history",
        "give farmer history",
    ]
    for q in history_cases:
        dec = gov.evaluate(q)
        assert dec.scope == "SUPPORTED_BUT_AMBIGUOUS", f"Failed for {q}: {dec.scope}"
        assert dec.action == "CLARIFY"
        assert dec.llm_required is False
        assert "farmer_identifier" in dec.missing_context
        assert dec.status == "SUPPORTED_BUT_AMBIGUOUS"


# ==============================================================================
# 5. Missing Data Handling (SUPPORTED_BUT_NO_DATA, NEVER OUT_OF_SCOPE)
# ==============================================================================

def test_unavailable_data_handling():
    gov = build_governance()

    cases = [
        ("Show cane crushing for 2030", "SUPPORTED_BUT_NO_DATA"),
        ("Show registration for 2005", "SUPPORTED_BUT_NO_DATA"),
        ("What was the sugar recovery rate in 2015?", "SUPPORTED_BUT_NO_DATA"),
        ("Sugar recovery rate for 2035", "SUPPORTED_BUT_NO_DATA"),
    ]
    for q, exp_scope in cases:
        dec = gov.evaluate(q)
        assert dec.scope == exp_scope, f"Failed for {q}: {dec.scope}"
        assert dec.llm_required is False
        assert dec.status == "SUPPORTED_BUT_NO_DATA"
        assert "not available" in dec.response.lower()


# ==============================================================================
# 6. Clearly Unrelated / Out-of-Scope (Strict Protection)
# ==============================================================================

def test_clearly_unrelated_questions_blocked():
    gov = build_governance()
    unrelated = [
        "Who is the Prime Minister of India?",
        "Who is the CM of Tamil Nadu?",
        "What is the capital of India?",
        "Write a Python program to sort a list.",
        "Tell me a joke.",
        "What is the weather in Chennai?",
        "Who won yesterday's cricket match?",
        "color of sky",
        "orange color",
        "who is Dr.SK",
        "tell me about ethanol",
        "qwerty keyboard",
        "when did ganthi born",
        "do you want to die?",
    ]
    for q in unrelated:
        dec = gov.evaluate(q)
        assert dec.scope == "OUT_OF_SCOPE", f"Should be OUT_OF_SCOPE: {q} (got {dec.scope})"
        assert dec.status == "OUT_OF_SCOPE"
        assert dec.llm_required is False
        assert dec.confidence >= 0.95


# ==============================================================================
# 7. Unsupported Internal Business Departments (Strict Protection)
# ==============================================================================

def test_unsupported_business_departments_blocked():
    gov = build_governance()
    unsupported = [
        "Show employee salary details.",
        "Show employee salary",
        "Show HR attendance.",
        "Show customer bank balance.",
        "Show customer credit card details",
        "Show legal case files",
        "What is Sakthi Finance?",
        "What is sakthi sugars total income?",
    ]
    for q in unsupported:
        dec = gov.evaluate(q)
        assert dec.scope == "UNSUPPORTED_BUSINESS", f"Should be UNSUPPORTED_BUSINESS: {q} (got {dec.scope})"
        assert dec.status == "OUT_OF_SCOPE"
        assert dec.llm_required is False
        assert dec.confidence >= 0.95
