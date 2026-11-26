from services.data_availability import DataCoverage
from orchestrator.orchestrator import AIOrchestrator
from orchestrator.query_governance import QueryGovernanceService
from sql.answer_generator import AnswerGenerator
from sql.executor import SQLExecutor
from validation.sql_validator import SQLValidator
from knowledge_base.business_rules.verified_business_rules import (
    FACTORY_UNITS_RULES,
    get_relevant_business_rules,
)
from knowledge_base.knowledge_retriever import knowledge_retriever


class FixtureAvailability:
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


class FakeStateManager:
    def get_state(self, conversation_id):
        return object()


class UnexpectedUnderstanding:
    def understand(self, **kwargs):
        raise AssertionError("The LLM question-understanding stage must not run.")


def build_governance():
    return QueryGovernanceService(availability_service=FixtureAvailability())


def test_supported_business_questions_are_routed_to_llm():
    governance = build_governance()
    questions = [
        "Show cane crushing for 2025",
        "Give me registration for FY 2025",
        "2025 division wise yield",
        "Farmer count for 2024",
        "Show rainfall by division",
    ]

    for question in questions:
        decision = governance.evaluate(question)
        assert decision.scope == "IN_SCOPE"
        assert decision.llm_required is True


def test_out_of_domain_and_unsupported_business_questions_do_not_route_to_llm():
    governance = build_governance()
    out_of_domain = [
        "What is the capital of India?",
        "Who is the CM of Tamil Nadu?",
        "What is Python?",
        "Tell me a joke.",
    ]
    unsupported = [
        "Show employee salary",
        "Show HR attendance",
        "Show customer bank balance",
    ]

    for question in out_of_domain:
        decision = governance.evaluate(question)
        assert decision.scope == "OUT_OF_SCOPE"
        assert decision.llm_required is False

    for question in unsupported:
        decision = governance.evaluate(question)
        assert decision.scope == "UNSUPPORTED_BUSINESS"
        assert decision.llm_required is False


def test_unavailable_years_are_rejected_before_llm():
    governance = build_governance()

    for question in (
        "Show cane crushing for 2030",
        "Show registration for 2005",
    ):
        decision = governance.evaluate(question)
        assert decision.scope == "SUPPORTED_BUT_NO_DATA"
        assert decision.llm_required is False
        assert "not available" in decision.response.lower()

    unknown_coverage = QueryGovernanceService().evaluate(
        "Show cane crushing for 2030"
    )
    assert unknown_coverage.scope == "DATA_AVAILABILITY_UNKNOWN"
    assert unknown_coverage.llm_required is False


def test_all_unit_seasonal_questions_retrieve_unit_scope_rules():
    questions = [
        "Show all units' crushing for the 2025 season",
        "Give the total crushing across SNR, SGA, and MOD for the 2025 season",
        "Compare unit-wise cane registration during the 2025 season",
        "Show all factories' monthly cane supply for the selected season",
        "Show overall crushing for the 2025 season",
        "Show unit-wise rainfall for the specified season",
        "Compare the three units' registration targets and achievements",
    ]

    for question in questions:
        assert FACTORY_UNITS_RULES in get_relevant_business_rules(question)

    rule_text = FACTORY_UNITS_RULES.lower()
    assert "in ('snr', 'sga', 'mod')" in rule_text
    assert "explicitly include all three codes in the where scope" in rule_text
    assert "w.location_cd" in rule_text
    assert "r.location_cd" in rule_text
    assert "p.location_cd" in rule_text
    assert "t.location_cd" in rule_text
    assert "season and unit are independent filters" in rule_text
    assert "operational season" in rule_text
    assert "do not substitute a date range for an operational season field or vice versa" in rule_text
    assert "a plain all-units/all-factories request defaults to this unit-wise breakdown" in rule_text
    assert "do not select or group by unit" in rule_text
    assert "left join" in rule_text

    table_filter_cases = [
        ("Show all units' crushing for the 2025 season", "mis_cms_weighment", "Location_cd"),
        ("Compare unit-wise cane registration during the 2025 season", "mis_cms_registration", "location_cd"),
        ("Show unit-wise rainfall for the specified season", "mis_rainfall_data", "Location_cd"),
        ("Compare the three units' registration targets and achievements", "mis_cms_target_data", "Location_CD"),
    ]
    for question, expected_table, unit_column in table_filter_cases:
        retrieval = knowledge_retriever.retrieve_for_question(question)
        assert retrieval["matched"] is True
        assert retrieval["primary_table"]["table_id"] == expected_table
        assert FACTORY_UNITS_RULES in retrieval["business_rules"]
        assert unit_column in retrieval["prompt_context"]


def test_unit_wise_cane_registration_routes_to_registration_knowledge():
    retrieval = knowledge_retriever.retrieve_for_question(
        "Compare unit-wise cane registration during the 2025 season"
    )

    assert retrieval["matched"] is True
    assert retrieval["primary_table"]["table_id"] == "mis_cms_registration"
    assert FACTORY_UNITS_RULES in retrieval["business_rules"]
    assert "SNR, SGA, and MOD" in retrieval["prompt_context"]


def test_no_verb_queries_and_action_synonyms_normalize_consistently():
    governance = build_governance()
    no_verb = governance.evaluate("2025 division wise yield")
    assert no_verb.scope == "IN_SCOPE"
    assert no_verb.metric == "AVERAGE_YIELD"
    assert "DIVISION" in no_verb.dimensions

    normalized = {
        governance.evaluate(question).normalized_question
        for question in (
            "Give me cane crushing",
            "Show cane crushing",
            "Provide cane crushing",
            "Get cane crushing",
            "I need cane crushing",
            "List cane crushing",
        )
    }
    assert normalized == {"Show cane crushing"}

    financial_year = governance.evaluate("Give cane crushing for FY 2025-26")
    assert financial_year.filters["financial_year"] == 2025


def test_natural_sakthi_sugars_variations_route_to_existing_pipeline():
    governance = build_governance()
    questions = (
        "How much cane was crushed in 2025?",
        "What was the total crushing in 2025?",
        "Give me the factory crushing for 2025.",
        "What was our crushing performance in 2025?",
        "Give me the cane received during the previous season.",
        "How did the factory perform last season?",
    )

    for question in questions:
        decision = governance.evaluate(question)
        assert decision.scope in {"IN_SCOPE", "UNCERTAIN"}
        assert decision.llm_required is True
        assert decision.status in {"IN_SCOPE", "UNCERTAIN"}


def test_sql_plus_knowledge_and_ambiguous_queries_are_handled():
    governance = build_governance()

    financial_year = governance.evaluate("How much cane was crushed in FY 2025-26?")
    assert financial_year.scope == "IN_SCOPE"
    assert financial_year.filters["financial_year"] == 2025

    ambiguous_yield = governance.evaluate("Show yield.")
    assert ambiguous_yield.scope == "SUPPORTED_BUT_AMBIGUOUS"
    assert ambiguous_yield.llm_required is False

    ambiguous_history = governance.evaluate("Show farmer history.")
    assert ambiguous_history.scope == "SUPPORTED_BUT_AMBIGUOUS"
    assert ambiguous_history.llm_required is False


def test_capability_registry_routes_more_valid_domains():
    governance = build_governance()
    cases = (
        ("Show mechanized harvesting eligibility", "mechanized_harvesting"),
        ("Give the planting targets and achievement", "target_vs_achievement"),
        ("Show cane diversion between units", "cane_diversion"),
        ("Show perished cane and crop loss", "plot_disposal_loss"),
        ("What is the sugar recovery rate for 2025?", "historical_sugar_recovery_rate"),
    )

    for question, expected_domain in cases:
        decision = governance.evaluate(question)
        assert decision.scope == "IN_SCOPE"
        assert decision.llm_required is True
        assert decision.business_domain == expected_domain


def test_pre_llm_gate_short_circuits_without_question_understanding():
    orchestrator = AIOrchestrator(
        schema_service=None,
        qwen_service=None,
        sql_generator=None,
        sql_validator=None,
        sql_executor=None,
        question_understanding_service=UnexpectedUnderstanding(),
        state_manager=FakeStateManager(),
        query_governance=build_governance(),
    )

    out_of_domain = orchestrator.process_question("What is the capital of India?")
    no_data = orchestrator.process_question("Show cane crushing for 2030")

    assert out_of_domain["diagnostics"]["query_governance"]["scope"] == "OUT_OF_SCOPE"
    assert no_data["diagnostics"]["query_governance"]["scope"] == "SUPPORTED_BUT_NO_DATA"
    assert out_of_domain["diagnostics"]["llm_call_count"] == 0
    assert no_data["diagnostics"]["llm_call_count"] == 0


def test_sql_validator_enforces_allowed_columns_schemas_and_relationships():
    validator = SQLValidator()
    tables = {
        "dbo.mis_cms_weighment",
        "dbo.MIS_Rainfall_data",
        "dbo.MIS_CMS_Target_data",
    }
    columns = {
        "dbo.mis_cms_weighment": {"NetWeight", "wgt_season"},
        "dbo.MIS_Rainfall_data": {"season", "Rainfallcms"},
        "dbo.MIS_CMS_Target_data": {"season", "target"},
    }

    valid = validator.validate(
        "SELECT W.NetWeight FROM dbo.mis_cms_weighment AS W",
        allowed_tables=tables,
        allowed_columns=columns,
        allowed_schemas={"dbo"},
    )
    invalid_column = validator.validate(
        "SELECT W.SecretValue FROM dbo.mis_cms_weighment AS W",
        allowed_tables=tables,
        allowed_columns=columns,
        allowed_schemas={"dbo"},
    )
    invalid_schema = validator.validate(
        "SELECT W.NetWeight FROM external.mis_cms_weighment AS W",
        allowed_tables=tables,
        allowed_columns=columns,
        allowed_schemas={"dbo"},
    )
    invalid_join = validator.validate(
        "SELECT W.NetWeight FROM dbo.mis_cms_weighment AS W "
        "JOIN dbo.MIS_CMS_Target_data AS T ON W.wgt_season = T.season",
        allowed_tables=tables,
        allowed_columns=columns,
        allowed_schemas={"dbo"},
    )

    assert valid["valid"] is True
    assert invalid_column["valid"] is False
    assert invalid_schema["valid"] is False
    assert invalid_join["valid"] is False


def test_sql_validator_rejects_write_and_schema_change_statements():
    validator = SQLValidator()
    statements = [
        "INSERT INTO dbo.mis_cms_weighment (NetWeight) VALUES (1)",
        "UPDATE dbo.mis_cms_weighment SET NetWeight = 1",
        "DELETE FROM dbo.mis_cms_weighment",
        "DROP TABLE dbo.mis_cms_weighment",
        "ALTER TABLE dbo.mis_cms_weighment ADD extra int",
        "TRUNCATE TABLE dbo.mis_cms_weighment",
        "EXEC dbo.SomeProcedure",
        "MERGE dbo.mis_cms_weighment AS W USING dbo.mis_cms_weighment AS X "
        "ON W.wgt_uid = X.wgt_uid WHEN MATCHED THEN DELETE",
        "SELECT W.NetWeight INTO dbo.TempResults FROM dbo.mis_cms_weighment AS W",
    ]

    for sql in statements:
        assert validator.validate(sql)["valid"] is False


def test_executor_applies_timeout_and_caps_returned_rows():
    class FakeDriverConnection:
        timeout = None

    class FakeRow:
        def __init__(self, value):
            self._mapping = {"value": value}

    class FakeResult:
        def keys(self):
            return ["value"]

        def fetchmany(self, size):
            return [FakeRow(value) for value in range(size)]

    class FakeConnection:
        def __init__(self):
            self.driver = FakeDriverConnection()
            self.connection = type(
                "ProxiedConnection",
                (),
                {"driver_connection": self.driver},
            )()

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def execute(self, query):
            return FakeResult()

    class FakeEngine:
        connection = None

        def connect(self):
            self.connection = FakeConnection()
            return self.connection

    engine = FakeEngine()
    result = SQLExecutor(
        engine=engine,
        query_timeout_seconds=12,
        max_result_rows=2,
    ).execute("SELECT 1")

    assert result["success"] is True
    assert result["truncated"] is True
    assert result["row_count"] == 2
    assert result["result_limit"] == 2
    assert engine.connection.driver.timeout == 12


def test_answer_generator_uses_only_database_results_without_answer_llm():
    class UnexpectedQwen:
        def chat(self, **kwargs):
            raise AssertionError("Answer synthesis must remain deterministic.")

    answer = AnswerGenerator(UnexpectedQwen()).generate_answer(
        question="Compare cane crushing",
        contextualized_question="Compare cane crushing",
        sql="SELECT 2024 AS Year, 1200 AS CaneCrushing",
        execution_result={
            "success": True,
            "columns": ["Year", "CaneCrushing"],
            "rows": [
                {"Year": 2024, "CaneCrushing": 1200},
                {"Year": 2025, "CaneCrushing": 1250},
            ],
            "row_count": 2,
        },
        intent="CANE_CRUSHING",
    )

    assert "1,200" in answer
    assert "1,250" in answer
    assert "rainfall improved" not in answer.lower()
