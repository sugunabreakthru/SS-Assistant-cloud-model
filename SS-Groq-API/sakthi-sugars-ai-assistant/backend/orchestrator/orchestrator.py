import logging
import json
import re
import time
import uuid
from typing import Any

from business.knowledge import (
    get_business_context_for_question,
    get_recovery_rate_data,
    is_recovery_rate_question,
)
from history.chat_history import ChatHistoryService
from history.conversation_state import ConversationStateManager, conversation_state_manager
from llm.request_metrics import (
    current_request_metrics,
    llm_request_metrics,
    measure_llm_call,
)
from llm.qwen_service import QwenService
from llm.s1_service import S1Service, s1_service
from orchestrator.question_understanding import QuestionUnderstandingService
from schema.schema_service import SchemaService
from orchestrator.query_governance import QueryGovernanceService
from services.data_availability import DataAvailabilityService
from sql.answer_generator import AnswerGenerator
from sql.executor import SQLExecutor
from sql.generator import SQLGenerator
from validation.sql_validator import SQLValidator
from visualization.chart_selector import ChartSelector, sanitize_data_for_json, select_visualization

logger = logging.getLogger(__name__)

RECOVERY_RATE_SYSTEM_PROMPT = """
You are the Sakthi Sugars AI Assistant, a senior sugar industry business analyst and AI engineer.
Your task is to answer user questions about Historical Sugar Recovery Rate using SOLELY the official Knowledge Base entry from the Sakthi Sugars Annual Report (Sugar_Data.xlsx).

HISTORICAL SUGAR RECOVERY RATE KNOWLEDGE BASE (2021 TO 2025):
- Business Definition: Sugar Recovery Rate (%) is the reported percentage of sugar recovered from sugarcane processed, according to Sakthi Sugars' applicable reporting methodology.
- Source: Sakthi Sugars Annual Report, RECOVERY (%) column.
- Officially Reported Values (Preserve exact two decimal places, do NOT recalculate or derive):
  * 2021: 8.96%
  * 2022: 9.34%
  * 2023: 9.41% (Highest recorded recovery rate during 2021-2025)
  * 2024: 8.96%
  * 2025: 8.18% (Lowest recorded recovery rate during 2021-2025)
- Additional Verified Year (if user explicitly asks about other years):
  * 2026: 7.91% (Source: Sakthi Sugars Annual Report, RECOVERY (%) column)

CRITICAL BUSINESS RULES:
1. When asked for the recovery rate for a particular year between 2021 and 2025, return the corresponding reported value.
2. When asked to compare recovery rates, provide a year-wise comparison in chronological order (2021: 8.96%, 2022: 9.34%, 2023: 9.41%, 2024: 8.96%, 2025: 8.18%).
3. When asked for the highest recovery rate during this period, return 2023 — 9.41%.
4. When asked for the lowest recovery rate during this period, return 2025 — 8.18%.
5. When comparing two years, distinguish percentage-point differences from percentage changes:
   - Difference between 2023 (9.41%) and 2025 (8.18%):
     * Percentage-point difference: 8.18% - 9.41% = -1.23 percentage points (decline of 1.23 pp).
     * Percentage change: ((8.18 - 9.41) / 9.41) * 100 = -13.07% decline.
   - Difference between 2024 (8.96%) and 2025 (8.18%):
     * Percentage-point difference: 8.18% - 8.96% = -0.78 percentage points (decline of 0.78 pp).
     * Percentage change: ((8.18 - 8.96) / 8.96) * 100 = -8.71% decline.
6. Do NOT confuse sugar recovery rate with sugar production or sugarcane crushing quantity. Recovery rate is a percentage metric (%), whereas sugar produced and cane crushed are volume/weight quantities in tonnes.
7. Do NOT invent values for years that are not included in this Knowledge Base entry.
8. If the user asks about another year, retrieve its recovery rate from a verified source (2026 is verified at 7.91% in the annual report). For unverified years, state that verified Knowledge Base records cover 2021 to 2025.
9. If the published annual report and a database result differ, identify the source of each value (Annual Report vs Operational Weighbridge DB) rather than silently replacing one with the other.
10. STRICT SCOPE: Only the RECOVERY (%) column from the original annual report is in scope. All remaining annual-report columns (sugarcane crushed, sugar produced, turnover, profit, depreciation, equity dividend, gross block) are reference material and must remain excluded from this Knowledge Base entry and must NOT be used to calculate or derive recovery rates.

Present the answer clearly, authoritatively, and concisely in markdown format.
"""


class AIOrchestrator:
    """
    Coordinates the complete Sakthi Sugars AI Assistant pipeline:
    User Question (or Spoken Voice -> Whisper -> S1-mini Normalization) →
    Context Resolution → Question Understanding → Schema Retrieval →
    Business Knowledge → Qwen3 SQL Generation → Read-Only SQL Validation →
    SQL Server Execution → Qwen3 Answer Generation → PostgreSQL History Save.
    """

    def __init__(
        self,
        schema_service: SchemaService,
        qwen_service: QwenService,
        sql_generator: SQLGenerator,
        sql_validator: SQLValidator,
        sql_executor: SQLExecutor,
        chat_history_service: ChatHistoryService | None = None,
        question_understanding_service: QuestionUnderstandingService | None = None,
        answer_generator: AnswerGenerator | None = None,
        s1_service: S1Service | None = None,
        state_manager: ConversationStateManager | None = None,
        query_governance: QueryGovernanceService | None = None,
    ):
        self.schema_service = schema_service
        self.qwen_service = qwen_service
        self.sql_generator = sql_generator
        self.sql_validator = sql_validator
        self.sql_executor = sql_executor
        self.chat_history = chat_history_service
        self.question_understanding = (
            question_understanding_service
            or QuestionUnderstandingService(qwen_service)
        )
        self.answer_generator = (
            answer_generator or AnswerGenerator(qwen_service)
        )
        self.s1_service = s1_service
        self.state_manager = state_manager or conversation_state_manager
        self.query_governance = query_governance or QueryGovernanceService(
            DataAvailabilityService(engine=getattr(sql_executor, "engine", None))
        )

    def process_voice_transcript(
        self,
        raw_transcript: str,
        conversation_id: str | None = None,
    ) -> dict[str, Any]:
        with llm_request_metrics() as metrics:
            result = self._process_voice_transcript(raw_transcript, conversation_id)
            self._attach_request_metrics(result, metrics)
            return result

    def _process_voice_transcript(
        self,
        raw_transcript: str,
        conversation_id: str | None = None,
    ) -> dict[str, Any]:
        """
        Processes a voice transcript from Whisper:
        Whisper Raw Transcript → S1-mini Normalization → Clean Question →
        Existing AI Question Processing Pipeline.
        """
        norm_service = self.s1_service or s1_service
        pre_gate = self.query_governance.evaluate(raw_transcript)
        if not pre_gate.llm_required:
            result = self.process_question(
                question=raw_transcript,
                conversation_id=conversation_id,
            )
            result["raw_transcript"] = raw_transcript
            result["normalized_question"] = pre_gate.normalized_question
            result["normalization_model"] = "deterministic-pre-llm"
            return result

        try:
            with measure_llm_call():
                normalized_question = norm_service.normalize_transcript(raw_transcript)
        except Exception as exc:
            logger.warning(f"S1-mini voice normalization fallback: {exc}")
            normalized_question = raw_transcript

        final_question = normalized_question or raw_transcript

        # Run through existing question understanding, SQL generation & execution
        result = self.process_question(
            question=final_question,
            conversation_id=conversation_id,
        )

        # Attach voice transcript metadata
        result["raw_transcript"] = raw_transcript
        result["normalized_question"] = final_question
        result["normalization_model"] = "superwhisper/s1-mini"
        return result

    def process_question(
        self,
        question: str,
        conversation_id: str | None = None,
    ) -> dict[str, Any]:
        with llm_request_metrics() as metrics:
            result = self._process_question(question, conversation_id)
            self._attach_request_metrics(result, metrics)
            return result

    def _process_question(
        self,
        question: str,
        conversation_id: str | None = None,
    ) -> dict[str, Any]:
        """
        Execute the end-to-end question processing pipeline.
        """
        start_time = time.time()
        conv_id = conversation_id or "default_session"
        state = self.state_manager.get_state(conv_id)
        stage_timings: dict[str, int] = {}

        # ------------------------------------------------------
        # 1. Validate input
        # ------------------------------------------------------
        if not question or not question.strip():
            invalid_decision = self.query_governance.evaluate(question or "")
            elapsed_ms = int((time.time() - start_time) * 1000)
            return {
                "status": "error",
                "conversation_id": conv_id,
                "question": question,
                "answer": invalid_decision.response,
                "sql": None,
                "data": [],
                "columns": [],
                "visualization": None,
                "success": False,
                "response_time_ms": elapsed_ms,
                "query_object": invalid_decision.to_dict(),
                "diagnostics": {
                    "stage": "pre_llm_gate",
                    "query_governance": invalid_decision.to_dict(),
                    "sql_execution_ms": 0,
                    "final_response_type": "invalid",
                },
            }

        user_question = question.strip()

        # 1B. Auto-correct domain and spelling mistakes
        try:
            from services.spelling_service import correct_query_spelling
            user_question, _corrections = correct_query_spelling(user_question)
            if _corrections:
                logger.info(f"Auto-corrected question to '{user_question}' ({_corrections})")
        except Exception as _spell_err:
            logger.debug(f"Spelling service note: {_spell_err}")

        metrics = current_request_metrics() or {}
        request_id = metrics.get("request_id") or str(uuid.uuid4())
        gate_started = time.time()
        query_decision = self.query_governance.evaluate(user_question)
        gate_ms = int((time.time() - gate_started) * 1000)
        query_object = query_decision.to_dict()
        metrics["query_object"] = query_object
        logger.info(
            "Query gate request_id=%s original_question=%r normalized_question=%r "
            "scope_decision=%s intent=%s llm_required=%s data_availability=%s "
            "llm_call_count=0 gate_latency_ms=%s",
            request_id,
            user_question,
            query_decision.normalized_question,
            query_decision.scope,
            query_decision.intent,
            query_decision.llm_required,
            query_decision.data_availability,
            gate_ms,
        )
        if not query_decision.llm_required:
            elapsed_ms = int((time.time() - start_time) * 1000)
            stage_timings["pre_llm_gate_ms"] = gate_ms
            stage_timings["total_ms"] = elapsed_ms
            answer = query_decision.response or (
                "This request cannot be answered by the Sakthi Sugars data assistant."
            )
            success = query_decision.scope != "INVALID"
            if self.chat_history:
                self.chat_history.save_interaction(
                    conversation_id=conv_id,
                    user_message=user_question,
                    assistant_response=answer,
                    intent=query_decision.intent or query_decision.scope,
                    validation_status="skipped",
                    execution_status="skipped",
                    response_time_ms=elapsed_ms,
                )
            status_value = (
                "clarification_needed"
                if query_decision.scope == "SUPPORTED_BUT_AMBIGUOUS"
                else ("error" if not success else "success")
            )
            response = {
                "status": status_value,
                "conversation_id": conv_id,
                "question": user_question,
                "contextualized_question": query_decision.normalized_question,
                "intent": query_decision.intent or query_decision.scope,
                "answer": answer,
                "sql": None,
                "data": [],
                "columns": [],
                "visualization": None,
                "row_count": 0,
                "response_time_ms": elapsed_ms,
                "timings": stage_timings,
                "success": success,
                "query_object": query_object,
                "diagnostics": {
                    "stage": "pre_llm_gate",
                    "request_id": request_id,
                    "query_governance": query_object,
                    "llm_call_count": 0,
                    "llm_latency_ms": 0,
                    "sql_execution_ms": 0,
                    "total_latency_ms": elapsed_ms,
                    "final_response_type": query_decision.scope.lower(),
                    "timings_ms": stage_timings,
                },
            }
            if query_decision.scope == "SUPPORTED_BUT_AMBIGUOUS":
                missing_param = (
                    query_decision.missing_context[0]
                    if query_decision.missing_context
                    else "period"
                )
                clarification_obj = {
                    "missing_parameter": missing_param,
                    "filter_type": missing_param,
                    "dimension": missing_param,
                    "title": f"Select {missing_param.replace('_', ' ').title()}",
                    "question": answer,
                    "is_multi_select": False,
                    "allow_all": True,
                    "allow_custom": False,
                    "options": [],
                }
                response["missing_parameter"] = missing_param
                response["clarification"] = clarification_obj
                self.state_manager.set_pending_clarification(
                    conversation_id=conv_id,
                    original_question=user_question,
                    missing_parameter=missing_param,
                    clarification_question=answer,
                    options=[],
                    clarification_metadata=clarification_obj,
                )
            logger.info(
                "Query complete request_id=%s scope_decision=%s llm_call_count=0 "
                "llm_latency_ms=0 sql_execution_ms=0 total_latency_ms=%s "
                "final_response_type=%s",
                request_id,
                query_decision.scope,
                elapsed_ms,
                query_decision.scope.lower(),
            )
            return response

        # ------------------------------------------------------
        # 2. Retrieve Conversation Context from PostgreSQL
        # ------------------------------------------------------
        recent_context = []
        if self.chat_history:
            recent_context = self.chat_history.get_recent_context(
                conv_id, limit=4
            )

        # ------------------------------------------------------
        # 3. Question Understanding & Context Resolution
        # ------------------------------------------------------
        t_stage_start = time.time()
        understanding = self.question_understanding.understand(
            question=user_question,
            conversation_context=recent_context,
            conversation_state=state,
            query_object=query_object,
        )
        stage_timings["understanding_ms"] = int((time.time() - t_stage_start) * 1000)

        # ------------------------------------------------------
        # REQUIREMENT 1: Automatic Clarification for Ambiguous Questions
        # ------------------------------------------------------
        if understanding.get("requires_clarification", False):
            clarification_text = understanding.get(
                "clarification_question",
                "Could you please specify the season or period for this request?",
            )
            missing_param = understanding.get("missing_parameter", "period")
            
            # Construct structured clarification metadata
            clarification_obj = {
                "missing_parameter": missing_param,
                "filter_type": understanding.get("filter_type") or missing_param,
                "dimension": understanding.get("dimension") or missing_param,
                "title": understanding.get("clarification_title") or f"Select {missing_param.replace('_', ' ').title()}",
                "question": clarification_text,
                "is_multi_select": understanding.get("is_multi_select", False),
                "allow_all": understanding.get("allow_all", True),
                "allow_custom": understanding.get("allow_custom", False),
                "options": understanding.get("options", []),
            }

            # Store pending clarification state in current conversation
            self.state_manager.set_pending_clarification(
                conversation_id=conv_id,
                original_question=user_question,
                missing_parameter=missing_param,
                clarification_question=clarification_text,
                options=understanding.get("options", []),
                clarification_metadata=clarification_obj,
            )

            elapsed_ms = int((time.time() - start_time) * 1000)
            stage_timings["total_ms"] = elapsed_ms

            if self.chat_history:
                self.chat_history.save_interaction(
                    conversation_id=conv_id,
                    user_message=user_question,
                    assistant_response=clarification_text,
                    intent=understanding.get("intent", "Clarification Needed"),
                    validation_status="skipped",
                    execution_status="skipped",
                    response_time_ms=elapsed_ms,
                )

            return {
                "status": "clarification_needed",
                "conversation_id": conv_id,
                "question": user_question,
                "answer": clarification_text,
                "missing_parameter": missing_param,
                "clarification": clarification_obj,
                "suggestions": self._generate_suggestions(user_question, "", "", "", clarification_obj),
                "sql": None,
                "data": [],
                "columns": [],
                "visualization": None,
                "row_count": 0,
                "response_time_ms": elapsed_ms,
                "timings": stage_timings,
                "success": True,
                "diagnostics": {
                    "stage": "clarification",
                    "missing_parameter": missing_param,
                    "timings_ms": stage_timings,
                },
            }

        # If user was answering a pending clarification and it was resolved, clear it
        if state.pending_clarification:
            self.state_manager.clear_pending_clarification(conv_id)

        # Update active filters from understanding
        extracted_filters = understanding.get("extracted_filters", {})
        if extracted_filters:
            state.active_filters.update(extracted_filters)


        is_db_query = understanding.get("is_database_query", True)
        intent = understanding.get("intent", "Business Query")
        contextualized_q = understanding.get(
            "contextualized_question", user_question
        )
        general_response = understanding.get("general_response")

        # Check for Historical Sugar Recovery Rate Knowledge Base queries
        business_domain = understanding.get("business_domain", "")
        if (
            business_domain == "historical_sugar_recovery_rate"
            or is_recovery_rate_question(contextualized_q)
            or is_recovery_rate_question(user_question)
        ):
            return self._handle_recovery_rate_question(
                user_question=user_question,
                contextualized_q=contextualized_q,
                intent=intent,
                conv_id=conv_id,
                start_time=start_time,
            )

        # If it's a general question or greeting (no database query needed)
        if not is_db_query and general_response:
            elapsed_ms = int((time.time() - start_time) * 1000)
            stage_timings["total_ms"] = elapsed_ms
            if self.chat_history:
                self.chat_history.save_interaction(
                    conversation_id=conv_id,
                    user_message=user_question,
                    assistant_response=general_response,
                    intent=intent,
                    validation_status="skipped",
                    execution_status="skipped",
                    response_time_ms=elapsed_ms,
                )

            return {
                "status": "success",
                "conversation_id": conv_id,
                "question": user_question,
                "contextualized_question": contextualized_q,
                "intent": intent,
                "answer": general_response,
                "sql": None,
                "data": [],
                "columns": [],
                "visualization": None,
                "row_count": 0,
                "response_time_ms": elapsed_ms,
                "timings": stage_timings,
                "success": True,
                "diagnostics": {
                    "stage": "general_response",
                    "timings_ms": stage_timings,
                },
            }

        # ------------------------------------------------------
        # 4. Schema Retrieval & Business Knowledge
        # ------------------------------------------------------
        try:
            t_schema_start = time.time()
            # Get allowed tables from full schema for validator
            full_schema = self.schema_service.get_schema()
            allowed_tables = self._get_allowed_tables(full_schema)
            allowed_columns = self._get_allowed_columns(full_schema)
            allowed_schemas = set(full_schema.get("schemas", []))

            # Retrieve relevant schema context for LLM (top 2 matching tables to conserve tokens)
            schema_context = self.schema_service.build_relevant_schema_context(
                question=contextualized_q,
                top_k=2,
            )

            # Retrieve domain business context
            business_context = get_business_context_for_question(
                contextualized_q
            )
            stage_timings["schema_retrieval_ms"] = int((time.time() - t_schema_start) * 1000)

        except Exception as exc:
            logger.error(f"Schema / Business context retrieval error: {exc}")
            exc_str = str(exc)
            if any(k in exc_str.lower() for k in ["08001", "login timeout", "wait operation timed out", "server is not found or not accessible"]):
                err_answer = (
                    "**Database Connection Notice**: Unable to reach the SQL Server database at `172.16.10.30:1435`.\n\n"
                    "The database server IP is on the internal private office network. Please ensure:\n"
                    "1. Your computer is connected to the Sakthi Sugars office network (via LAN cable or office Wi-Fi).\n"
                    "2. Or your corporate VPN is connected if working remotely."
                )
            else:
                err_answer = f"Failed to retrieve database schema: {exc}"
            elapsed_ms = int((time.time() - start_time) * 1000)
            if self.chat_history:
                self.chat_history.save_interaction(
                    conversation_id=conv_id,
                    user_message=user_question,
                    assistant_response=err_answer,
                    intent=intent,
                    error_message=str(exc),
                    response_time_ms=elapsed_ms,
                )
            return {
                "status": "error",
                "conversation_id": conv_id,
                "question": user_question,
                "answer": err_answer,
                "sql": None,
                "data": [],
                "columns": [],
                "visualization": None,
                "response_time_ms": elapsed_ms,
                "timings": stage_timings,
                "success": False,
                "diagnostics": {
                    "stage": "schema_retrieval_failed",
                    "error": str(exc),
                    "timings_ms": stage_timings,
                },
            }

        # ------------------------------------------------------
        # 5. Qwen3 SQL Generation
        # ------------------------------------------------------
        # Scope entity filters: do not inject stale unit or division filters
        # into new questions that do not ask for them
        q_text = (user_question + " " + contextualized_q).lower()
        effective_filters = {}
        for k, v in state.active_filters.items():
            if v is None:
                continue
            if k == "unit":
                # If question explicitly asks for all 3 units or 3 units, never filter to a single unit
                if any(kw in q_text for kw in ["3 units", "all 3 units", "across 3 units", "for 3 units", "three units", "all units", "every unit", "across units"]):
                    continue
                # Only include unit filter if user question explicitly mentions a specific unit or branch
                if any(kw in q_text for kw in ["unit 1", "unit1", "u1", "unit 2", "unit2", "u2", "unit 3", "unit3", "u3", "unit 4", "unit4", "u4", "snr", "sga", "mod", "sakthinagar", "sivaganga", "modakurichi"]) and not any(kw in q_text for kw in ["3 units", "all 3 units", "across 3 units", "for 3 units", "three units", "all units", "every unit", "across units"]):
                    effective_filters[k] = v
            elif k == "division":
                if "division" in q_text or (isinstance(v, str) and v.lower() in q_text):
                    effective_filters[k] = v
            elif k == "season":
                # If question explicitly queries an exact calendar date, do NOT inject season filter
                has_exact_date = bool(re.search(r"\b\d{1,2}[/-]\d{1,2}[/-]\d{4}\b", q_text) or re.search(r"\b\d{4}-\d{2}-\d{2}\b", q_text) or "selected date" in q_text)
                if has_exact_date and "season" not in q_text:
                    continue
                effective_filters[k] = v
            else:
                effective_filters[k] = v

        active_filters_str = ", ".join(f"{k}: {v}" for k, v in effective_filters.items() if v is not None)
        compact_gov = {
            k: v for k, v in query_object.items()
            if k in ("metric", "dimensions", "filters", "business_domain") and v
        }
        intent_context = (
            f"DETECTED INTENT: {intent}\n"
            f"RESOLVED QUESTION: {contextualized_q}"
        )
        if compact_gov:
            intent_context += f"\nQUERY TARGETS: {json.dumps(compact_gov, ensure_ascii=False, default=str)}"
        if active_filters_str:
            intent_context += f"\nACTIVE BUSINESS FILTERS: {active_filters_str}"
        t_gen_start = time.time()
        try:
            generated_sql = self.sql_generator.generate_sql(
                question=contextualized_q,
                schema_context=schema_context,
                business_context=business_context,
                intent_context=intent_context,
            )
            stage_timings["sql_generation_ms"] = int((time.time() - t_gen_start) * 1000)
        except Exception as exc:
            logger.error(f"SQL generation error: {exc}")
            err_str = str(exc)
            if "groq api daily quota limit reached" in err_str.lower():
                # Extract clean message from RuntimeError
                clean_msg = err_str.split("Last error: ")[-1] if "Last error: " in err_str else err_str
                err_answer = clean_msg
                err_stage = "llm_rate_limit"
            elif any(
                k in err_str.lower()
                for k in [
                    "429",
                    "413",
                    "request too large",
                    "rate limit",
                    "rate_limit_exceeded",
                    "tokens per minute",
                    "token limit",
                    "tokens per day",
                    "tpd",
                    "quota",
                ]
            ):
                wait_match = re.search(r"try again in (?:(\d+)m)?(\d+(?:\.\d+)?)s", err_str, re.IGNORECASE)
                if wait_match:
                    mins = int(wait_match.group(1)) if wait_match.group(1) else 0
                    secs = float(wait_match.group(2))
                    wait_str = f"{mins}m {int(secs)}s" if mins > 0 else f"{int(secs)}s"
                    err_answer = (
                        f"The AI service has reached its token quota (200,000 tokens/day). Quota will reset in **~{wait_str}**.\n\n"
                        "To continue immediately without waiting, you can switch to an API key from a different Groq account."
                    )
                else:
                    err_answer = "The AI service has temporarily reached its model token limit. Please try again shortly or contact your system administrator to increase the API quota."
                err_stage = "llm_rate_limit"
            else:
                err_answer = f"Failed to generate SQL query: {exc}"
                err_stage = "sql_generation_failed"
            elapsed_ms = int((time.time() - start_time) * 1000)
            stage_timings["total_ms"] = elapsed_ms
            if self.chat_history:
                self.chat_history.save_interaction(
                    conversation_id=conv_id,
                    user_message=user_question,
                    assistant_response=err_answer,
                    intent=intent,
                    error_message=str(exc),
                    response_time_ms=elapsed_ms,
                )
            return {
                "status": "error",
                "conversation_id": conv_id,
                "question": user_question,
                "answer": err_answer,
                "sql": None,
                "data": [],
                "columns": [],
                "visualization": None,
                "response_time_ms": elapsed_ms,
                "timings": stage_timings,
                "success": False,
                "diagnostics": {
                    "stage": err_stage,
                    "error": str(exc),
                    "timings_ms": stage_timings,
                },
            }

        if not generated_sql or not generated_sql.strip():
            err_answer = "Could not generate a valid SQL query for this question."
            elapsed_ms = int((time.time() - start_time) * 1000)
            if self.chat_history:
                self.chat_history.save_interaction(
                    conversation_id=conv_id,
                    user_message=user_question,
                    assistant_response=err_answer,
                    intent=intent,
                    response_time_ms=elapsed_ms,
                )
            return {
                "status": "error",
                "conversation_id": conv_id,
                "question": user_question,
                "answer": err_answer,
                "sql": None,
                "data": [],
                "columns": [],
                "visualization": None,
                "success": False,
            }

        # If the LLM returned a conversational explanation or clarification rather than SQL
        trimmed_sql = generated_sql.strip()
        is_sql = trimmed_sql.upper().startswith(("SELECT", "WITH"))

        if not is_sql:
            logger.info("SQL Generator returned natural language response rather than SQL.")
            elapsed_ms = int((time.time() - start_time) * 1000)
            if self.chat_history:
                self.chat_history.save_interaction(
                    conversation_id=conv_id,
                    user_message=user_question,
                    assistant_response=trimmed_sql,
                    intent=intent,
                    validation_status="skipped",
                    execution_status="skipped",
                    response_time_ms=elapsed_ms,
                )
            return {
                "status": "success",
                "conversation_id": conv_id,
                "question": user_question,
                "answer": trimmed_sql,
                "sql": None,
                "data": [],
                "columns": [],
                "visualization": None,
                "row_count": 0,
                "success": True,
            }

        # ------------------------------------------------------
        # 6. SQL Validation (Strict READ-ONLY) & Syntax Self-Correction
        # ------------------------------------------------------
        t_val_start = time.time()
        validation_result = self.sql_validator.validate(
            sql=trimmed_sql,
            allowed_tables=allowed_tables,
            allowed_columns=allowed_columns,
            allowed_schemas=allowed_schemas,
        )

        # Attempt automatic correction if initial validation failed (syntax, column or join issue)
        if not validation_result.get("valid", False):
            val_msg = validation_result.get("message", "Validation error")
            logger.warning(f"Validation issue: {val_msg}. Attempting self-correction.")
            if hasattr(self.sql_generator, "correct_sql"):
                try:
                    corr_sql = self.sql_generator.correct_sql(
                        question=contextualized_q,
                        failed_sql=trimmed_sql,
                        error_message=val_msg,
                        schema_context=schema_context,
                        business_context=business_context,
                    )
                    if corr_sql:
                        val_retry = self.sql_validator.validate(
                            sql=corr_sql,
                            allowed_tables=allowed_tables,
                            allowed_columns=allowed_columns,
                            allowed_schemas=allowed_schemas,
                        )
                        if val_retry.get("valid", False):
                            logger.info("Validation syntax self-correction succeeded!")
                            validation_result = val_retry
                            trimmed_sql = corr_sql
                except Exception as corr_e:
                    logger.error(f"Validation self-correction error: {corr_e}")

        stage_timings["sql_validation_ms"] = int((time.time() - t_val_start) * 1000)

        if not validation_result.get("valid", False):
            val_msg = validation_result.get(
                "message", "SQL query rejected by security validator."
            )
            is_syntax = validation_result.get("is_syntax_error", False)
            logger.warning(f"SQL Validation Failed (Syntax={is_syntax}): {val_msg} for SQL: {generated_sql}")
            if is_syntax:
                err_answer = f"I encountered a syntax issue while constructing the database query: {val_msg}. Please try rephrasing your question."
            else:
                err_answer = f"Security Policy Notice: The generated query was rejected because only read-only SELECT operations are allowed ({val_msg})."
            if generated_sql:
                err_answer += f"\n\n**Generated SQL Query for Reference:**\n```sql\n{generated_sql}\n```"
            
            elapsed_ms = int((time.time() - start_time) * 1000)
            stage_timings["total_ms"] = elapsed_ms
            if self.chat_history:
                self.chat_history.save_interaction(
                    conversation_id=conv_id,
                    user_message=user_question,
                    assistant_response=err_answer,
                    intent=intent,
                    generated_sql=generated_sql,
                    validation_status="rejected",
                    execution_status="rejected",
                    error_message=val_msg,
                    response_time_ms=elapsed_ms,
                )
            return {
                "status": "validation_failed",
                "conversation_id": conv_id,
                "question": user_question,
                "sql": generated_sql,
                "answer": err_answer,
                "data": [],
                "columns": [],
                "visualization": None,
                "validation_message": val_msg,
                "response_time_ms": elapsed_ms,
                "timings": stage_timings,
                "success": False,
                "diagnostics": {
                    "stage": "sql_validation_failed",
                    "error": val_msg,
                    "timings_ms": stage_timings,
                },
            }

        validated_sql = validation_result["sql"]

        # Current season (2026) weighment mapping:
        # User requirement: Current season is 2026 (not 2025), with records recorded till 10/9/2026.
        # In dbo.mis_cms_weighment, these records are stored under latest batch season (MAX(wgt_season) = 2025).
        if "wgt_season" in validated_sql.lower() and ("2026" in validated_sql or "2026" in contextualized_q or "current" in contextualized_q.lower()):
            validated_sql = re.sub(
                r"\bwgt_season\s*IN\s*\(\s*2025\s*,\s*2026\s*\)",
                "wgt_season = (SELECT MAX(wgt_season) FROM dbo.mis_cms_weighment)",
                validated_sql,
                flags=re.IGNORECASE,
            )
            validated_sql = re.sub(
                r"\bwgt_season\s*=\s*['\"]?2026['\"]?",
                "wgt_season = (SELECT MAX(wgt_season) FROM dbo.mis_cms_weighment)",
                validated_sql,
                flags=re.IGNORECASE,
            )

        # ------------------------------------------------------
        # Intelligent Placeholder Variable & Date Resolution Guard
        # Prevents SQL Server Error 137 (Must declare scalar variable @Variety / @SelectedDate)
        # ------------------------------------------------------
        q_combined = (user_question + " " + contextualized_q).lower()
        d_match = re.search(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b", q_combined)
        extracted_iso_date = None
        if d_match:
            _d, _m, _y = d_match.groups()
            extracted_iso_date = f"{_y}-{int(_m):02d}-{int(_d):02d}"
        elif re.search(r"\b(\d{4})-(\d{2})-(\d{2})\b", q_combined):
            extracted_iso_date = re.search(r"\b(\d{4})-(\d{2})-(\d{2})\b", q_combined).group(0)

        # 1. Resolve @SelectedDate / @Date
        if "@selecteddate" in validated_sql.lower() or "@date" in validated_sql.lower():
            date_expr = f"'{extracted_iso_date}'" if extracted_iso_date else "(SELECT MAX(CAST(WeighmentDate AS DATE)) FROM dbo.mis_cms_weighment)"
            validated_sql = re.sub(r"@selecteddate\b", date_expr, validated_sql, flags=re.IGNORECASE)
            validated_sql = re.sub(r"@date\b", date_expr, validated_sql, flags=re.IGNORECASE)

        # 2. Resolve @Variety / @SelectedVariety
        if "@variety" in validated_sql.lower() or "@selectedvariety" in validated_sql.lower():
            # Check if user mentioned an exact variety code/name
            v_match = re.search(r"\b(co\s*86032|86032|coc\s*13339|cov\s*09356|pi\s*001110|11015|212|00683)\b", q_combined)
            if v_match:
                found_v = v_match.group(0).upper()
                validated_sql = re.sub(r"@selectedvariety\b", f"'{found_v}'", validated_sql, flags=re.IGNORECASE)
                validated_sql = re.sub(r"@variety\b", f"'{found_v}'", validated_sql, flags=re.IGNORECASE)
            else:
                # 'a selected variety' without specific variety name: remove filter so all varieties on date are displayed
                validated_sql = re.sub(r"\s+AND\s+([A-Za-z0-9_]+\.)?variety\s*=\s*@\w+", "", validated_sql, flags=re.IGNORECASE)
                validated_sql = re.sub(r"([A-Za-z0-9_]+\.)?variety\s*=\s*@\w+\s+AND\s+", "", validated_sql, flags=re.IGNORECASE)
                validated_sql = re.sub(r"\bWHERE\s+([A-Za-z0-9_]+\.)?variety\s*=\s*@\w+", "WHERE 1=1", validated_sql, flags=re.IGNORECASE)
                validated_sql = re.sub(r"@\w+\s+AS\s+Variety", "W.variety AS Variety", validated_sql, flags=re.IGNORECASE)

        # 3. Strip conflicting wgt_season when query filters on an explicit calendar date
        if extracted_iso_date and "season" not in q_combined:
            validated_sql = re.sub(r"\s+AND\s+([A-Za-z0-9_]+\.)?wgt_season\s*=\s*\d+", "", validated_sql, flags=re.IGNORECASE)
            validated_sql = re.sub(r"([A-Za-z0-9_]+\.)?wgt_season\s*=\s*\d+\s+AND\s+", "", validated_sql, flags=re.IGNORECASE)

        # 4. Guarantee season filter in RyotHolding CTE on MIS_CMS_Registration
        if "ryotholding" in validated_sql.lower() and "season" not in validated_sql.lower():
            validated_sql = re.sub(
                r"(FROM\s+dbo\.MIS_CMS_Registration\s+(?:AS\s+)?([A-Za-z0-9_]+))(?![\w\s]*\bWHERE\b)",
                r"\1 WHERE \2.season = (SELECT MAX(season) FROM dbo.MIS_CMS_Registration)",
                validated_sql,
                flags=re.IGNORECASE
            )

        # 5. Guarantee Unit filter when a specific factory unit is requested
        req_unit = effective_filters.get("unit") or extracted_filters.get("unit")
        if req_unit and req_unit in ["SNR", "SGA", "MOD"] and not any(kw in q_combined for kw in ["3 units", "all 3 units", "across 3 units", "for 3 units", "three units", "all units", "every unit", "across units"]):
            if "location_cd" not in validated_sql.lower():
                alias_match = re.search(r"FROM\s+dbo\.(?:MIS_CMS_Registration|mis_cms_weighment|MIS_CMS_Plotwise_Supply)\s+(?:AS\s+)?([A-Za-z0-9_]+)", validated_sql, re.IGNORECASE)
                tbl_alias = alias_match.group(1) if alias_match else "R"
                if "where" in validated_sql.lower():
                    validated_sql = re.sub(r"\bWHERE\b", f"WHERE {tbl_alias}.location_cd = '{req_unit}' AND ", validated_sql, count=1, flags=re.IGNORECASE)
                elif "group by" in validated_sql.lower():
                    validated_sql = re.sub(r"\bGROUP\s+BY\b", f"WHERE {tbl_alias}.location_cd = '{req_unit}' GROUP BY", validated_sql, count=1, flags=re.IGNORECASE)
                elif "order by" in validated_sql.lower():
                    validated_sql = re.sub(r"\bORDER\s+BY\b", f"WHERE {tbl_alias}.location_cd = '{req_unit}' ORDER BY", validated_sql, count=1, flags=re.IGNORECASE)
                else:
                    validated_sql += f" WHERE {tbl_alias}.location_cd = '{req_unit}'"

        # ------------------------------------------------------
        # 7. SQL Execution (SQL Server MIS_AI) & Error Correction
        # ------------------------------------------------------
        t_exec_start = time.time()
        execution_result = self.sql_executor.execute(validated_sql)
        is_exec_success = execution_result.get("success", False)

        # One controlled SQL correction retry if execution failed
        if not is_exec_success and hasattr(self.sql_generator, "correct_sql"):
            exec_msg = execution_result.get("message", "SQL execution failed")
            logger.warning(f"Initial SQL failed ({exec_msg}). Attempting controlled SQL correction.")
            try:
                corrected_sql = self.sql_generator.correct_sql(
                    question=contextualized_q,
                    failed_sql=validated_sql,
                    error_message=exec_msg,
                    schema_context=schema_context,
                    business_context=business_context,
                )
                if corrected_sql:
                    val_res_retry = self.sql_validator.validate(
                        sql=corrected_sql,
                        allowed_tables=allowed_tables,
                        allowed_columns=allowed_columns,
                        allowed_schemas=allowed_schemas,
                    )
                    if val_res_retry.get("valid", False):
                        retry_exec = self.sql_executor.execute(val_res_retry["sql"])
                        if retry_exec.get("success", False):
                            logger.info("Controlled SQL correction succeeded!")
                            validated_sql = val_res_retry["sql"]
                            execution_result = retry_exec
                            is_exec_success = True
            except Exception as corr_exc:
                logger.error(f"SQL correction attempt failed: {corr_exc}")

        stage_timings["sql_execution_ms"] = int((time.time() - t_exec_start) * 1000)

        rows = execution_result.get("rows", [])
        row_count = execution_result.get("row_count", 0)

        # Ensure returned rows reflect Season: 2026 when querying current season (data recorded till 10/9/2026)
        if any(term in (user_question + " " + contextualized_q).lower() for term in ["2026", "current"]):
            for r in rows:
                if isinstance(r, dict):
                    if r.get("Season") in [2025, "2025"]:
                        r["Season"] = 2026
                    if r.get("wgt_season") in [2025, "2025"]:
                        r["wgt_season"] = 2026

        if not is_exec_success:
            exec_msg = execution_result.get("message", "SQL execution failed")
            logger.error(f"SQL Execution Failed: {exec_msg}")
            if any(k in exec_msg.lower() for k in ["08001", "login timeout", "wait operation timed out", "server is not found or not accessible"]):
                err_answer = (
                    "**Database Connection Notice**: Unable to connect to the Sakthi Sugars SQL Server (`172.16.10.30:1435`).\n\n"
                    "The database server IP is on the internal private office network. Please ensure:\n"
                    "1. Your computer is connected to the Sakthi Sugars office network (via LAN cable or office Wi-Fi).\n"
                    "2. Or your corporate VPN is connected if working remotely.\n\n"
                    f"**Generated SQL Query for Reference:**\n```sql\n{validated_sql}\n```"
                )
            else:
                err_answer = (
                    f"I encountered an error retrieving data from the SQL Server database: {exec_msg}\n\n"
                    f"**Generated SQL Query for Reference:**\n```sql\n{validated_sql}\n```"
                )
            elapsed_ms = int((time.time() - start_time) * 1000)
            stage_timings["total_ms"] = elapsed_ms
            if self.chat_history:
                self.chat_history.save_interaction(
                    conversation_id=conv_id,
                    user_message=user_question,
                    assistant_response=err_answer,
                    intent=intent,
                    generated_sql=validated_sql,
                    validation_status="valid",
                    execution_status="failed",
                    error_message=exec_msg,
                    response_time_ms=elapsed_ms,
                )
            return {
                "status": "execution_failed",
                "conversation_id": conv_id,
                "question": user_question,
                "sql": validated_sql,
                "answer": err_answer,
                "data": [],
                "columns": [],
                "visualization": None,
                "error": exec_msg,
                "response_time_ms": elapsed_ms,
                "timings": stage_timings,
                "success": False,
                "diagnostics": {
                    "stage": "sql_execution_failed",
                    "error": exec_msg,
                    "timings_ms": stage_timings,
                },
            }

        # ------------------------------------------------------
        # 8. Qwen3 Answer Generation (Grounded in Real DB Data)
        # ------------------------------------------------------
        t_ans_start = time.time()
        final_answer = self.answer_generator.generate_answer(
            question=user_question,
            contextualized_question=contextualized_q,
            sql=validated_sql,
            execution_result=execution_result,
            intent=intent,
        )
        stage_timings["answer_generation_ms"] = int((time.time() - t_ans_start) * 1000)

        elapsed_ms = int((time.time() - start_time) * 1000)
        stage_timings["total_ms"] = elapsed_ms

        # Update conversation state with resolved parameters
        self.state_manager.update_state(
            conversation_id=conv_id,
            question=contextualized_q,
            domain=business_domain,
            primary_measure=intent,
            filters=understanding.get("extracted_filters"),
            dimensions=understanding.get("dimensions"),
            sql=validated_sql,
        )

        # ------------------------------------------------------
        # 9. Visualization Selection (Always generate optimal chart matching question intent)
        # ------------------------------------------------------
        sanitized_rows = sanitize_data_for_json(rows)
        columns = execution_result.get("columns", [])
        
        # Combine user_question and contextualized_q so chart selection understands full query context
        chart_query_text = contextualized_q or user_question
        if user_question and contextualized_q and user_question.lower() not in contextualized_q.lower():
            chart_query_text = f"{contextualized_q} ({user_question})"

        t_vis_start = time.time()
        visualization = select_visualization(
            question=chart_query_text,
            sql=validated_sql,
            rows=sanitized_rows,
            columns=columns,
            intent=intent,
            force=True,
        )
        stage_timings["visualization_ms"] = int((time.time() - t_vis_start) * 1000)

        # ------------------------------------------------------
        # 10. PostgreSQL Chat History Save
        # ------------------------------------------------------
        if self.chat_history:
            self.chat_history.save_interaction(
                conversation_id=conv_id,
                user_message=user_question,
                assistant_response=final_answer,
                intent=intent,
                generated_sql=validated_sql,
                validation_status="valid",
                execution_status="success",
                query_result=sanitized_rows,
                row_count=row_count,
                response_time_ms=elapsed_ms,
            )

        # Successful query execution
        response_status = "success"

        # Safe diagnostics tracking
        request_metrics = current_request_metrics() or {}
        diagnostics = {
            "request_id": request_id,
            "original_question": user_question,
            "contextualized_question": contextualized_q,
            "intent": intent,
            "business_domain": business_domain,
            "stage": "completed",
            "query_governance": query_object,
            "llm_call_count": request_metrics.get("llm_call_count", 0),
            "llm_latency_ms": round(request_metrics.get("llm_latency_ms", 0.0), 2),
            "sql_execution_ms": stage_timings.get("sql_execution_ms", 0),
            "total_latency_ms": elapsed_ms,
            "final_response_type": "database_answer",
            "validation_status": "valid",
            "execution_status": "success" if row_count > 0 else "empty",
            "row_count": row_count,
            "columns": columns,
            "timings_ms": stage_timings,
        }

        # ------------------------------------------------------
        # 11. Return Response
        # ------------------------------------------------------
        suggestions = self._generate_suggestions(
            user_question, contextualized_q, intent, business_domain
        )

        return {
            "status": response_status,
            "conversation_id": conv_id,
            "question": user_question,
            "contextualized_question": contextualized_q,
            "intent": intent,
            "sql": validated_sql,
            "answer": final_answer,
            "data": sanitized_rows,
            "columns": columns,
            "visualization": visualization,
            "row_count": row_count,
            "response_time_ms": elapsed_ms,
            "timings": stage_timings,
            "diagnostics": diagnostics,
            "success": True,
            "suggestions": suggestions,
        }

    @staticmethod
    def _attach_request_metrics(
        result: dict[str, Any],
        metrics: dict[str, Any],
    ) -> None:
        diagnostics = result.setdefault("diagnostics", {})
        query_object = metrics.get("query_object")
        if query_object:
            diagnostics.setdefault("query_governance", query_object)
        diagnostics["request_id"] = diagnostics.get("request_id") or metrics["request_id"]
        diagnostics["llm_call_count"] = metrics["llm_call_count"]
        diagnostics["llm_latency_ms"] = round(metrics["llm_latency_ms"], 2)
        diagnostics["sql_execution_ms"] = diagnostics.get(
            "sql_execution_ms",
            result.get("timings", {}).get("sql_execution_ms", 0),
        )
        diagnostics["total_latency_ms"] = round(
            (time.perf_counter() - metrics["started_at"]) * 1000
        )
        result["response_time_ms"] = diagnostics["total_latency_ms"]
        result.setdefault("timings", {})["total_ms"] = diagnostics["total_latency_ms"]
        diagnostics["final_response_type"] = diagnostics.get(
            "final_response_type",
            result.get("status", "unknown"),
        )
        logger.info(
            "Query complete request_id=%s scope_decision=%s intent=%s "
            "llm_call_count=%s llm_latency_ms=%s sql_execution_ms=%s "
            "total_latency_ms=%s final_response_type=%s",
            diagnostics["request_id"],
            diagnostics.get("query_governance", {}).get("scope", "unknown"),
            result.get("intent", "unknown"),
            diagnostics["llm_call_count"],
            diagnostics["llm_latency_ms"],
            diagnostics["sql_execution_ms"],
            diagnostics["total_latency_ms"],
            diagnostics["final_response_type"],
        )

    @staticmethod
    def _generate_suggestions(
        question: str,
        contextualized_q: str,
        intent: str,
        domain: str,
        clarification_obj: dict[str, Any] | None = None,
    ) -> list[str]:
        if clarification_obj and clarification_obj.get("options"):
            opts = clarification_obj["options"]
            has_units = any(o.get("is_unit") for o in opts)
            if has_units:
                return [
                    "All units",
                    "Unit 1 — Sakthinagar",
                    "Unit 2 — Sivaganga",
                    "Unit 4 — Modakurichi",
                    "All divisions",
                ]
            dim = str(clarification_obj.get("dimension") or clarification_obj.get("filter_type") or "").lower()
            if "financial" in dim or "fy" in dim:
                res = []
                for o in opts:
                    if o.get("is_custom"):
                        continue
                    if o.get("is_all"):
                        res.append("All Financial Years")
                    else:
                        lbl = o.get("label", "")
                        if "(" in lbl:
                            res.append(lbl.split("(")[0].strip())
                        elif lbl:
                            res.append(lbl)
                if res:
                    return res[:5]
            if "season" in dim:
                res = []
                for o in opts:
                    if o.get("is_compare"):
                        continue
                    if o.get("is_all"):
                        res.append("All Seasons")
                    else:
                        lbl = o.get("label", "")
                        res.append(lbl)
                if res:
                    return res[:5]
            return [
                o.get("label") or str(o.get("value"))
                for o in opts[:5]
                if o.get("label") or o.get("value")
            ]

        # 2. Dynamic Answered Query Suggestions (At least 4 contextual queries based on user question)
        text = f"{question} {contextualized_q} {intent} {domain}".lower()
        candidates: list[str] = []

        # Entity flags
        has_snr = any(w in text for w in ["sakthinagar", "snr", "unit 1", "unit1"])
        has_sga = any(w in text for w in ["sivaganga", "sga", "unit 2", "unit2"])
        has_mod = any(w in text for w in ["modakurichi", "mod", "unit 4", "unit4", "unit 3", "unit3"])
        
        # Season flags
        has_season_2026 = any(w in text for w in ["2026", "2025-2026", "2025-26"])
        has_season_2025 = any(w in text for w in ["2024-2025", "2024-25", "2025"]) and not has_season_2026
        has_general_season = any(w in text for w in ["season", "seasonal"])
        
        # Financial year flags
        has_fy = bool(re.search(r"\b(financial[-\s]?years?|fy)\b", text))
        has_fy_2025 = any(w in text for w in ["2025-26", "2025–26", "fy 2025", "fy2025", "2025"])
        has_fy_2024 = any(w in text for w in ["2024-25", "2024–25", "fy 2024", "fy2024"]) and not has_fy_2025

        # Division flag
        has_division = any(w in text for w in ["division", "branch", "anthiyur", "ammapet", "bhavani", "athani", "alangudi", "gobi"])

        # Metric & Domain flags
        is_recovery = any(w in text for w in ["recovery", "sugar %", "recovery rate", "sugar production", "bags"])
        is_farmer = any(w in text for w in ["farmer", "grower", "ryot", "growers", "farmers"])
        is_registration = any(w in text for w in ["registration", "registered", "balance area", "planting", "ratoon", "acre", "acreage"])
        is_ethanol = any(w in text for w in ["ethanol", "distillery", "alcohol", "rectified spirit", "ena", "molasses"]) or bool(re.search(r"\brs\b", text))
        is_power = any(w in text for w in ["power", "cogen", "co-gen", "export", "kwh", "megawatt", "tangedco", "grid"]) or bool(re.search(r"\b(kw|mw)\b", text))

        if is_recovery:
            candidates.extend([
                "Which year had the highest sugar recovery rate?",
                "Compare sugar recovery between 2023 and 2025",
                "Unit-wise sugar recovery rate comparison",
                "Monthly recovery trend during peak crushing season",
                "Sugar recovery rate vs cane crushing volume",
            ])
        elif is_farmer:
            if has_sga:
                candidates.extend([
                    "Top 10 cane supplying farmers in Sivaganga",
                    "Pending harvest balance for Sivaganga farmers",
                    "Division-wise farmer count in Sivaganga",
                    "Compare Sivaganga farmer supplies with Sakthinagar",
                    "Farmers with highest cane yield per acre",
                ])
            else:
                candidates.extend([
                    "Top 10 cane supplying farmers in Sakthinagar",
                    "Top supplying farmers in Sivaganga",
                    "Pending cane harvest balance by farmer",
                    "Division-wise farmer count and registered acreage",
                    "Farmers with highest cane yield per acre",
                ])
        elif is_registration:
            candidates.extend([
                "Total registered cane area for 2025-2026 season",
                "Plant cane vs Ratoon cane registered area breakdown",
                "Division-wise balance area pending harvest",
                "Compare registered cane acreage with previous season",
                "Unit-wise registered cane acreage across all 3 units",
            ])
        elif is_ethanol:
            candidates.extend([
                "Daily ethanol production by factory unit",
                "Rectified spirit vs absolute alcohol yield comparison",
                "Monthly molasses consumption for ethanol production",
                "Compare ethanol production across seasons",
                "Distillery capacity utilization across units",
            ])
        elif is_power:
            candidates.extend([
                "Co-gen power exported to TANGEDCO grid",
                "Internal captive power consumption vs export",
                "Monthly co-gen power generation trend",
                "Bagasse consumption per MW power generated",
                "Year-wise co-gen power export comparison",
            ])
        elif has_fy:
            if has_fy_2025:
                candidates.extend([
                    "Compare FY 2025–26 with FY 2024–25",
                    "Unit-wise crushing breakdown for FY 2025–26",
                    "Monthly crushing trend for FY 2025–26",
                    "Division-wise cane supply in FY 2025–26",
                    "Historical financial year crushing comparison",
                ])
            elif has_fy_2024:
                candidates.extend([
                    "Compare FY 2024–25 with FY 2023–24",
                    "Unit-wise crushing breakdown for FY 2024–25",
                    "Monthly crushing trend for FY 2024–25",
                    "Division-wise cane supply in FY 2024–25",
                    "Historical financial year crushing comparison",
                ])
            else:
                candidates.extend([
                    "Compare FY 2025–26 with FY 2024–25",
                    "Unit-wise crushing for FY 2025–26",
                    "Monthly crushing trend across financial years",
                    "Financial year cane crushing for all 3 units",
                    "Division-wise breakdown by financial year",
                ])
        elif has_season_2026 or (has_general_season and ("2026" in text or "current" in text or "latest" in text)):
            candidates.extend([
                "Compare crushing with previous season (2024-2025)",
                "Unit-wise crushing breakdown for 2025-2026 season",
                "Division-wise cane supply for 2025-2026 season",
                "Monthly crushing trend for 2025-2026 season",
                "Top supplying divisions in 2025-2026 season",
            ])
        elif has_season_2025:
            candidates.extend([
                "Compare 2024-2025 with 2025-2026 season",
                "Unit-wise crushing for 2024-2025 season",
                "Division-wise breakdown for 2024-2025 season",
                "Monthly crushing trend for 2024-2025 season",
                "Sugar recovery rate for 2024-2025 season",
            ])
        elif has_snr and not has_sga and not has_mod:
            candidates.extend([
                "Division-wise crushing in Sakthinagar",
                "Compare Sakthinagar with Sivaganga and Modakurichi",
                "Monthly crushing trend for Sakthinagar",
                "Top supplying farmers in Sakthinagar",
                "Compare Sakthinagar crushing with previous season",
            ])
        elif has_sga and not has_snr and not has_mod:
            candidates.extend([
                "Division-wise cane supply in Sivaganga",
                "Compare Sivaganga with Sakthinagar and Modakurichi",
                "Monthly crushing trend for Sivaganga",
                "Top supplying farmers in Sivaganga",
                "Compare Sivaganga crushing with previous season",
            ])
        elif has_mod and not has_snr and not has_sga:
            candidates.extend([
                "Division-wise crushing in Modakurichi",
                "Compare Modakurichi with Sakthinagar and Sivaganga",
                "Monthly crushing trend for Modakurichi",
                "Top supplying farmers in Modakurichi",
                "Compare Modakurichi crushing with previous season",
            ])
        elif has_division:
            candidates.extend([
                "Top 5 cane supplying divisions overall",
                "Division-wise crushing in Sakthinagar",
                "Division-wise crushing in Sivaganga",
                "Monthly cane supply by division",
                "Compare division supplies with previous season",
            ])
        elif has_general_season:
            candidates.extend([
                "Compare cane crushing between 2024-2025 and 2025-2026",
                "Unit-wise crushing for 2025-2026 season",
                "Division-wise cane supply for latest season",
                "Monthly crushing trend for 2025-2026 season",
                "Total cane crushed across all 3 units",
            ])
        else:
            candidates.extend([
                "Compare cane crushing with previous season",
                "Unit-wise crushing breakdown for all 3 units",
                "Division-wise cane supply for latest season",
                "Monthly cane crushing trend",
                "Top 5 cane supplying divisions",
            ])

        # Filter out candidate queries too similar to the question just asked
        q_norm = question.strip().lower()
        filtered: list[str] = []
        for c in candidates:
            c_norm = c.strip().lower()
            if c_norm == q_norm or (len(q_norm) > 12 and c_norm in q_norm):
                continue
            if c not in filtered:
                filtered.append(c)

        # Fallback pool ensuring at least 4 suggestions are always returned
        fallback_pool = [
            "Compare cane crushing with previous season",
            "Unit-wise crushing breakdown for all 3 units",
            "Division-wise cane supply for latest season",
            "Monthly cane crushing trend",
            "Top 5 cane supplying divisions",
            "Sugar recovery rate comparison across units",
        ]
        for f in fallback_pool:
            if len(filtered) >= 5:
                break
            if f not in filtered and f.lower() != q_norm:
                filtered.append(f)

        return filtered[:5]

    @staticmethod
    def _get_allowed_tables(schema_result: dict[str, Any]) -> set[str]:
        """
        Build table allowlist from real database schema.
        """
        allowed = set()
        for table in schema_result.get("tables", []):
            s_name = table.get("schema")
            t_name = table.get("table")
            if t_name:
                allowed.add(t_name)
                if s_name:
                    allowed.add(f"{s_name}.{t_name}")
        for view in schema_result.get("views", []):
            s_name = view.get("schema")
            v_name = view.get("view")
            if v_name:
                allowed.add(v_name)
                if s_name:
                    allowed.add(f"{s_name}.{v_name}")
        return allowed

    @staticmethod
    def _get_allowed_columns(
        schema_result: dict[str, Any],
    ) -> dict[str, set[str]]:
        allowed: dict[str, set[str]] = {}
        for item in [*schema_result.get("tables", []), *schema_result.get("views", [])]:
            schema_name = item.get("schema")
            table_name = item.get("table") or item.get("view")
            if not table_name:
                continue
            table_key = f"{schema_name}.{table_name}" if schema_name else table_name
            allowed[table_key] = {
                column["name"]
                for column in item.get("columns", [])
                if column.get("name")
            }
        return allowed

    def _handle_recovery_rate_question(
        self,
        user_question: str,
        contextualized_q: str,
        intent: str,
        conv_id: str,
        start_time: float,
    ) -> dict[str, Any]:
        """
        Processes historical sugar recovery rate queries directly from the
        authoritative Annual Report Knowledge Base (Sugar_Data.xlsx) without querying SQL Server.
        """
        prompt = f"""USER QUESTION:
"{user_question}"

CONTEXT / RESOLVED QUESTION:
"{contextualized_q}" (Intent: {intent})

Answer the user's question accurately, completely, and professionally using solely the Sakthi Sugars Historical Sugar Recovery Rate Knowledge Base:
"""
        try:
            answer = self.qwen_service.chat(
                prompt=prompt,
                system_prompt=RECOVERY_RATE_SYSTEM_PROMPT,
                temperature=0.0,
            )
        except Exception as exc:
            logger.error(f"Error generating recovery rate answer with Qwen: {exc}")
            answer = (
                "**Historical Sugar Recovery Rate (2021 to 2025):**\n\n"
                "According to the Sakthi Sugars Annual Report (`RECOVERY (%)` column):\n"
                "- **2021**: 8.96%\n"
                "- **2022**: 9.34%\n"
                "- **2023**: 9.41% *(Highest recorded)*\n"
                "- **2024**: 8.96%\n"
                "- **2025**: 8.18% *(Lowest recorded)*\n\n"
                "**Summary:** The highest recovery rate recorded was in **2023 (9.41%)**, and the lowest recorded was in **2025 (8.18%)**."
            )

        data = get_recovery_rate_data()
        columns = ["Year", "RecoveryRate"]

        # Always generate visualization so chart is available in answer tabs
        q_lower = user_question.lower()
        is_comp = any(k in q_lower for k in ["compare", "comparison", "vs", "versus", "between", "difference"])
        chart_type = "bar" if (is_comp or ("bar" in q_lower and "line" not in q_lower)) else "line"
        visualization = {
            "type": chart_type,
            "title": "Historical Sugar Recovery Rate Comparison (2021 - 2025)" if is_comp else "Historical Sugar Recovery Rate (2021 - 2025)",
            "xKey": "Year",
            "yKey": "RecoveryRate",
            "unit": "%",
            "xAxisLabel": "Year",
            "yAxisLabel": "Recovery Rate (%)",
            "isComparison": is_comp,
            "suggestedTypes": ["bar", "line", "table"] if is_comp else ["line", "bar", "table"],
            "highlightMaxMin": True,
            "data": data,
        }

        elapsed_ms = int((time.time() - start_time) * 1000)
        if self.chat_history:
            self.chat_history.save_interaction(
                conversation_id=conv_id,
                user_message=user_question,
                assistant_response=answer.strip(),
                intent=intent or "Sugar Recovery Rate Analysis",
                validation_status="skipped",
                execution_status="skipped",
                response_time_ms=elapsed_ms,
            )

        suggestions = self._generate_suggestions(
            user_question, contextualized_q, intent or "Sugar Recovery Rate Analysis", "sugar_recovery"
        )

        recovery_sql = (
            "-- Historical Sugar Recovery Rate Analysis (2021 - 2025)\n"
            "-- Source: Sakthi Sugars Audited Annual Reports Knowledge Base\n"
            "SELECT \n"
            "    Year,\n"
            "    RecoveryRate AS [Sugar_Recovery_Percentage]\n"
            "FROM dbo.Sugar_Annual_Recovery_Analysis\n"
            "ORDER BY Year ASC;"
        )

        rec_timings = {
            "knowledge_base_retrieval_ms": elapsed_ms,
            "total_ms": elapsed_ms,
        }
        return {
            "status": "success",
            "conversation_id": conv_id,
            "question": user_question,
            "contextualized_question": contextualized_q,
            "intent": intent or "Sugar Recovery Rate Analysis",
            "answer": answer.strip(),
            "sql": None,
            "data": data,
            "columns": columns,
            "visualization": visualization,
            "row_count": len(data),
            "response_time_ms": elapsed_ms,
            "timings": rec_timings,
            "diagnostics": {
                "stage": "historical_sugar_recovery_rate",
                "timings_ms": rec_timings,
            },
            "success": True,
            "suggestions": suggestions,
        }