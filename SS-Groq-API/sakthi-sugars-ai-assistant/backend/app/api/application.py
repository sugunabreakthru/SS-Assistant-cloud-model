import logging
import json
import os
from typing import Any

from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware

from app.api.schemas import (
    AnalyticsOverviewRequest,
    AssistantRequest,
    ChatRequest,
    ChartGenerationRequest,
    DashboardReportRequest,
    RenameConversationRequest,
    SQLExecutionRequest,
    SQLGenerationRequest,
    SQLValidationRequest,
)
from business.filter_service import filter_resolution_service
from services.analytics_service import AnalyticsService
from services.dashboard_report_service import DashboardReportService
from database import create_db_engine, create_postgres_engine
from history.chat_history import ChatHistoryService
from llm.qwen_service import QwenService
from llm.s1_service import s1_service
from llm.whisper_service import whisper_service
from orchestrator.orchestrator import AIOrchestrator
from orchestrator.question_understanding import QuestionUnderstandingService
from schema.schema_service import SchemaService
from sql.answer_generator import AnswerGenerator
from sql.executor import SQLExecutor
from sql.generator import SQLGenerator
from validation.sql_validator import SQLValidator
from visualization.chart_selector import chart_selector, sanitize_data_for_json

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
)
logger = logging.getLogger("sakthi_ai_api")


# ============================================================
# FASTAPI APPLICATION
# ============================================================

app = FastAPI(
    title="Sakthi Sugars AI Assistant",
    description="Conversational AI Assistant API for Sakthi Sugars Business Intelligence",
    version="1.0.0",
)

# Enable CORS for React UI
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# DATABASE INITIALIZATION
# ============================================================

# 1. Microsoft SQL Server (Read-only Business Data)
db_engine = create_db_engine()

# 2. PostgreSQL (Chat History & Query Audit)
postgres_engine = None
try:
    postgres_engine = create_postgres_engine()
except Exception as e:
    logger.warning(f"PostgreSQL engine initialization warning: {e}")


# ============================================================
# SERVICE INITIALIZATION
# ============================================================

# LLM (Qwen3 8B via OpenRouter)
qwen_service = QwenService()

# Schema Service
schema_service = SchemaService(engine=db_engine)

# Question Understanding Service
question_understanding = QuestionUnderstandingService(qwen_service=qwen_service)

# SQL Generator
sql_generator = SQLGenerator(qwen_service=qwen_service)

# SQL Validator (Mandatory Read-Only Gatekeeper)
sql_validator = SQLValidator()

# SQL Executor (SQL Server MIS_AI)
sql_executor = SQLExecutor(engine=db_engine)

# Answer Generator
answer_generator = AnswerGenerator(qwen_service=qwen_service)

# Chat History Service (PostgreSQL ssl_ai schema)
chat_history_service = None
if postgres_engine:
    try:
        chat_history_service = ChatHistoryService(engine=postgres_engine)
    except Exception as e:
        logger.error(f"ChatHistoryService initialization error: {e}")

# Dashboard Report Service (SQL Server MIS_AI)
dashboard_report_service = DashboardReportService(
    engine=db_engine,
    filter_service=filter_resolution_service,
)

# Executive Business Analytics Service (SQL Server MIS_AI)
analytics_service = AnalyticsService(
    engine=db_engine,
    filter_service=filter_resolution_service,
)

# AI Orchestrator
orchestrator = AIOrchestrator(
    schema_service=schema_service,
    qwen_service=qwen_service,
    sql_generator=sql_generator,
    sql_validator=sql_validator,
    sql_executor=sql_executor,
    chat_history_service=chat_history_service,
    question_understanding_service=question_understanding,
    answer_generator=answer_generator,
    s1_service=s1_service,
)

def _record_verification_safe(
    question: str,
    sql: Any = None,
    status: str = "unknown",
    latency_ms: float = 0,
    answer: Any = None,
) -> None:
    """Helper to safely record assistant interactions into verification document without duplicating logic."""
    try:
        from verification_recorder import record_verification_interaction
        record_verification_interaction(
            question=question,
            sql=sql,
            status=status,
            latency_ms=latency_ms,
            answer=answer,
        )
    except Exception as _rec_err:
        logger.debug(f"Verification recording note: {_rec_err}")



# ============================================================
# ROOT ENDPOINT
# ============================================================

@app.get("/")
def root():
    return {
        "message": "Sakthi Sugars AI Assistant API is running",
        "version": "1.0.0",
        "status": "online",
    }


# ============================================================
# HEALTH CHECKS
# ============================================================

@app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "service": "sakthi-sugars-ai-assistant",
        "model": qwen_service.model,
    }


@app.get("/api/db/health")
def database_health_check():
    """
    Check connectivity to Microsoft SQL Server and PostgreSQL.
    """
    from sqlalchemy import text

    status = {
        "status": "ok",
        "sql_server": {"connected": False},
        "postgresql": {"connected": False},
    }

    # SQL Server check
    try:
        with db_engine.connect() as connection:
            result = connection.execute(
                text("SELECT @@SERVERNAME AS server_name, DB_NAME() AS database_name")
            )
            row = result.fetchone()
            status["sql_server"] = {
                "connected": True,
                "server": row.server_name,
                "database": row.database_name,
            }
    except Exception as exc:
        status["sql_server"] = {"connected": False, "error": str(exc)}
        status["status"] = "degraded"

    # PostgreSQL check
    if postgres_engine:
        try:
            with postgres_engine.connect() as connection:
                result = connection.execute(
                    text("SELECT current_database(), current_user")
                )
                row = result.fetchone()
                status["postgresql"] = {
                    "connected": True,
                    "database": row[0],
                    "user": row[1],
                }
        except Exception as exc:
            status["postgresql"] = {"connected": False, "error": str(exc)}
            status["status"] = "degraded"

    return status


# ============================================================
# PRIMARY CHAT ENDPOINT (/api/chat)
# ============================================================

@app.post("/api/chat")
def chat_endpoint(request: ChatRequest):
    """
    Primary conversational endpoint for the React Chat UI.
    """
    try:
        # If user submitted structured filter selections, pre-apply to conversation state
        if request.selected_filters and request.conversation_id:
            state = orchestrator.state_manager.get_state(request.conversation_id)
            state.active_filters.update(request.selected_filters)

        result = orchestrator.process_question(
            question=request.message,
            conversation_id=request.conversation_id,
        )

        # Generate ChatGPT-style topic title for recent chats
        try:
            from services.title_generator import generate_chat_title
            conv_title = generate_chat_title(request.message, qwen_service=None)
            result["conversation_title"] = conv_title

            if chat_history_service and request.conversation_id:
                chat_history_service.rename_conversation(request.conversation_id, conv_title)
        except Exception as _title_err:
            logger.debug(f"Title generation note: {_title_err}")

        # Auto-record query, status, and latency into verification document
        _record_verification_safe(
            question=request.message,
            sql=result.get("sql"),
            status=result.get("status", "unknown"),
            latency_ms=result.get("response_time_ms", 0),
            answer=result.get("answer"),
        )

        return result
    except Exception as exc:
        logger.error(f"Chat processing error: {exc}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"An error occurred while processing your request: {exc}",
        )


# ============================================================
# DYNAMIC BUSINESS FILTER ENDPOINTS
# ============================================================

@app.get("/api/filters/options")
def get_filter_options(dimension: str = "division", domain: str = "cane_crushing"):
    """
    Retrieve real database-driven options for a specific dimension.
    Supports: division, financial_year, season, month, unit, variety, crop_type, harvesting_method.
    """
    dim_lower = dimension.lower()
    if dim_lower in ["division", "divisions"]:
        options = filter_resolution_service.get_divisions()
    elif dim_lower in ["financial_year", "fy", "financial_years"]:
        options = filter_resolution_service.get_financial_years()
    elif dim_lower in ["season", "seasons"]:
        options = filter_resolution_service.get_seasons(domain=domain)
    elif dim_lower in ["month", "months"]:
        options = filter_resolution_service.get_months()
    elif dim_lower in ["unit", "units"]:
        options = filter_resolution_service.get_units()
    elif dim_lower in ["variety", "varieties"]:
        options = filter_resolution_service.get_varieties()
    elif dim_lower in ["crop_type", "crop", "plant_ratoon"]:
        options = filter_resolution_service.get_crop_types()
    elif dim_lower in ["harvesting_method", "harvest", "harvesting"]:
        options = filter_resolution_service.get_harvesting_methods()
    else:
        raise HTTPException(status_code=400, detail=f"Unsupported dimension: {dimension}")

    return {
        "status": "success",
        "dimension": dimension,
        "options": options,
        "count": len(options),
    }


@app.get("/api/filters/state/{conversation_id}")
def get_conversation_filter_state(conversation_id: str):
    """
    Retrieve the current active business filters and state for a conversation.
    """
    state = orchestrator.state_manager.get_state(conversation_id)
    return {
        "conversation_id": conversation_id,
        "active_filters": state.active_filters,
        "dimensions": state.dimensions,
        "pending_clarification": state.pending_clarification,
        "last_domain": state.last_domain,
        "last_question": state.last_question,
    }


@app.post("/api/filters/clear/{conversation_id}")
def clear_conversation_filter_state(conversation_id: str):
    """
    Clear all active filters for a specific conversation.
    """
    state = orchestrator.state_manager.get_state(conversation_id)
    state.active_filters = {}
    state.dimensions = []
    state.pending_clarification = None
    return {
        "status": "success",
        "conversation_id": conversation_id,
        "message": "Active filters cleared successfully.",
    }


# ============================================================
# DASHBOARD REPORT ENDPOINTS
# ============================================================

@app.get("/api/dashboard/filters")
def get_dashboard_filters():
    """
    Dynamically fetch available units, divisions, years, and months from SQL Server MIS_AI.
    """
    try:
        return dashboard_report_service.get_dashboard_filters()
    except Exception as exc:
        logger.error(f"Failed to load dashboard filters: {exc}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Unable to load dashboard filter options from SQL Server: {exc}",
        ) from exc


@app.post("/api/dashboard/report")
def generate_dashboard_report(request: DashboardReportRequest):
    """
    Generate Overview, Cane Review Report, or Cane Harvest Report from SQL Server MIS_AI.
    """
    if (request.end_year, request.end_month) < (request.start_year, request.start_month):
        raise HTTPException(
            status_code=400,
            detail="End period cannot be earlier than start period.",
        )

    try:
        return dashboard_report_service.generate_report(
            report_type=request.report_type,
            unit=request.unit,
            division=request.division,
            start_year=request.start_year,
            start_month=request.start_month,
            end_year=request.end_year,
            end_month=request.end_month,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.error(f"Dashboard report generation failed: {exc}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Report generation failed: {exc}",
        ) from exc


# ============================================================
# ANALYTICS ENDPOINTS
# ============================================================

@app.get("/api/analytics/filters")
def get_analytics_filters():
    """
    Dynamically fetch available crushing seasons, financial years, units,
    divisions, period presets, and month/year ranges from SQL Server MIS_AI.
    """
    try:
        return analytics_service.get_analytics_filters()
    except Exception as exc:
        logger.error(f"Failed to load analytics filters: {exc}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Unable to load analytics filter options from SQL Server: {exc}",
        ) from exc


@app.post("/api/analytics/overview")
def generate_analytics_overview(request: AnalyticsOverviewRequest):
    """
    Generate live business performance analytics, trends, conversion funnel,
    division rankings, variety breakdown, and financing/spend overview from MIS_AI.
    """
    if request.period == "CUSTOM":
        if not all([request.start_year, request.start_month, request.end_year, request.end_month]):
            raise HTTPException(
                status_code=400,
                detail="Custom period requires start_year, start_month, end_year, and end_month.",
            )
        if (request.end_year, request.end_month) < (request.start_year, request.start_month):
            raise HTTPException(
                status_code=400,
                detail="End period cannot be earlier than start period.",
            )

    try:
        return analytics_service.get_analytics_overview(
            calendar_mode=request.calendar_mode,
            season=request.season,
            financial_year=request.financial_year,
            unit=request.unit,
            division=request.division,
            period=request.period,
            start_year=request.start_year,
            start_month=request.start_month,
            end_year=request.end_year,
            end_month=request.end_month,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.error(f"Analytics overview generation failed: {exc}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Analytics generation failed: {exc}",
        ) from exc



# ============================================================
# CONVERSATION HISTORY & MANAGEMENT ENDPOINTS
# ============================================================

@app.get("/api/conversations")
def get_conversations(limit: int = 100):
    """
    Retrieve recent conversations from PostgreSQL ssl_ai2 for the UI sidebar.
    """
    if not chat_history_service:
        return {"success": True, "conversations": []}

    try:
        conversations = chat_history_service.get_conversations(limit=limit)
        return {
            "success": True,
            "conversations": conversations,
            "count": len(conversations),
        }
    except Exception as exc:
        logger.error(f"Failed to fetch conversations: {exc}")
        return {"success": False, "conversations": [], "error": str(exc)}


@app.get("/api/history/{conversation_id}")
def get_conversation_history(conversation_id: str):
    """
    Retrieve message history for a conversation from PostgreSQL.
    """
    if not chat_history_service:
        return {"success": True, "conversation_id": conversation_id, "messages": []}

    try:
        messages = chat_history_service.get_conversation_history(conversation_id)
        return {
            "success": True,
            "conversation_id": conversation_id,
            "message_count": len(messages),
            "messages": messages,
        }
    except Exception as exc:
        logger.error(f"Error fetching history for conversation {conversation_id}: {exc}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to fetch conversation history: {exc}",
        )


@app.delete("/api/conversations/{conversation_id}")
def delete_conversation(conversation_id: str):
    """
    Delete a conversation and its messages from PostgreSQL.
    """
    if not chat_history_service:
        return {"success": False, "message": "Chat history service unavailable"}

    try:
        success = chat_history_service.delete_conversation(conversation_id)
        return {"success": success, "conversation_id": conversation_id}
    except Exception as exc:
        logger.error(f"Error deleting conversation {conversation_id}: {exc}")
        return {"success": False, "error": str(exc)}


@app.patch("/api/conversations/{conversation_id}")
def rename_conversation(conversation_id: str, request: RenameConversationRequest):
    """
    Rename a conversation in PostgreSQL.
    """
    if not chat_history_service:
        return {"success": False, "message": "Chat history service unavailable"}

    try:
        success = chat_history_service.rename_conversation(conversation_id, request.title)
        return {"success": success, "conversation_id": conversation_id, "title": request.title}
    except Exception as exc:
        logger.error(f"Error renaming conversation {conversation_id}: {exc}")
        return {"success": False, "error": str(exc)}


# ============================================================
# CONVERSATION CHARTS & ON-DEMAND VISUALIZATION ENDPOINTS
# ============================================================

@app.post("/api/charts/generate")
def generate_chart_endpoint(request: ChartGenerationRequest):
    """
    Generate optimal ECharts visualization metadata on-demand for given query rows and columns.
    Used by the 'Show Charts' button to deterministically produce rich charts from stored conversation results.
    """
    try:
        vis = chart_selector.select(
            question=request.question,
            sql=request.sql,
            rows=request.rows,
            columns=request.columns,
            intent=request.intent or "",
            force=True,  # On-demand generation triggered by Show Charts button
        )
        if not vis:
            return {
                "success": False,
                "message": "Data is not suitable for chart visualization (no numeric measures found or empty).",
                "visualization": None,
            }
        return {
            "success": True,
            "visualization": vis,
        }
    except Exception as exc:
        logger.error(f"Error generating chart on demand: {exc}")
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/api/conversations/{conversation_id}/charts")
def get_conversation_charts(conversation_id: str):
    """
    Retrieve or reconstruct all chartable visualizations for an entire conversation.
    Inspects stored query results from PostgreSQL / memory, executes safe queries if needed,
    and returns a structured list of charts ready for rendering in the ConversationCharts deck.
    """
    charts = []

    # Inspect PostgreSQL query history if available
    queries = []
    if chat_history_service:
        queries = chat_history_service.get_conversation_queries(conversation_id)

    for item in queries:
        sql = item.get("sql")
        q = item.get("question") or "Sakthi Sugars Business Intelligence"
        if not sql:
            continue

        # Re-execute query safely through existing validator & read-only executor
        val = sql_validator.validate(sql)
        if not val.get("valid", False):
            continue

        exec_res = sql_executor.execute(val["sql"])
        if not exec_res.get("success", False) or not exec_res.get("rows"):
            continue

        rows = exec_res.get("rows", [])
        cols = exec_res.get("columns", [])
        vis = chart_selector.select(
            question=q,
            sql=sql,
            rows=rows,
            columns=cols,
            force=True,
        )
        if vis:
            charts.append({
                "message_id": item.get("message_id"),
                "question": q,
                "sql": sql,
                "visualization": vis,
                "data": sanitize_data_for_json(rows),
                "columns": cols,
                "row_count": len(rows),
            })

    return {
        "conversation_id": conversation_id,
        "total_charts": len(charts),
        "has_chartable_data": len(charts) > 0,
        "charts": charts,
    }


# ============================================================
# SCHEMA ENDPOINTS
# ============================================================

@app.get("/api/schema")
def get_schema():
    """
    Retrieve the complete database schema from MIS_AI.
    """
    try:
        return schema_service.get_schema()
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Schema retrieval failed: {exc}",
        ) from exc


@app.post("/api/schema/relevant")
def get_relevant_schema(request: SQLGenerationRequest):
    """
    Retrieve relevant schema for a question.
    """
    try:
        relevant_tables = schema_service.get_relevant_schema(
            question=request.question, top_k=5
        )
        schema_context = schema_service.build_relevant_schema_context(
            question=request.question, top_k=5
        )
        return {
            "status": "success",
            "question": request.question,
            "table_count": len(relevant_tables),
            "relevant_tables": relevant_tables,
            "schema_context": schema_context,
        }
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Relevant schema retrieval failed: {exc}",
        ) from exc


# ============================================================
# TEXT → SQL ENDPOINT
# ============================================================

@app.post("/api/sql/generate")
def generate_sql(request: SQLGenerationRequest):
    """
    Generate SQL query using Qwen3 and relevant schema.
    """
    try:
        query_decision = orchestrator.query_governance.evaluate(request.question)
        if not query_decision.llm_required:
            return {
                "status": "blocked",
                "question": request.question,
                "scope": query_decision.scope,
                "query_object": query_decision.to_dict(),
                "answer": query_decision.response,
                "sql": None,
            }

        schema_context = schema_service.build_relevant_schema_context(
            question=request.question, top_k=5
        )
        sql = sql_generator.generate_sql(
            question=request.question,
            schema_context=schema_context,
            intent_context=(
                "DETERMINISTIC QUERY OBJECT:\n"
                f"{json.dumps(query_decision.to_dict(), ensure_ascii=False)}"
            ),
        )
        return {
            "status": "success",
            "question": request.question,
            "sql": sql,
        }
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"SQL generation failed: {exc}",
        ) from exc


# ============================================================
# SQL VALIDATION ENDPOINT
# ============================================================

@app.post("/api/sql/validate")
def validate_sql(request: SQLValidationRequest):
    """
    Validate SQL query as strictly READ-ONLY.
    """
    try:
        schema_result = schema_service.get_schema()
        return sql_validator.validate(
            sql=request.sql,
            allowed_tables=orchestrator._get_allowed_tables(schema_result),
            allowed_columns=orchestrator._get_allowed_columns(schema_result),
            allowed_schemas=set(schema_result.get("schemas", [])),
        )
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"SQL validation failed: {exc}",
        ) from exc


# ============================================================
# SQL EXECUTION ENDPOINT (Internal/Testing)
# ============================================================

@app.post("/api/sql/execute")
def execute_sql(request: SQLExecutionRequest):
    """
    Execute validated SQL query against SQL Server.
    """
    try:
        schema_result = schema_service.get_schema()
        validation_result = sql_validator.validate(
            sql=request.sql,
            allowed_tables=orchestrator._get_allowed_tables(schema_result),
            allowed_columns=orchestrator._get_allowed_columns(schema_result),
            allowed_schemas=set(schema_result.get("schemas", [])),
        )

        if not validation_result.get("valid", False):
            return {
                "success": False,
                "stage": "sql_validation",
                "message": validation_result.get("message", "SQL validation failed."),
                "sql": validation_result.get("sql"),
            }

        execution_result = sql_executor.execute(validation_result["sql"])
        return {
            "stage": "sql_execution",
            **execution_result,
        }
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"SQL execution failed: {exc}",
        ) from exc


# ============================================================
# ASSISTANT TEST ENDPOINT
# ============================================================

@app.post("/api/assistant/test")
def assistant_test(request: AssistantRequest):
    try:
        res = orchestrator.process_question(
            question=request.question,
            conversation_id=request.conversation_id,
        )
        _record_verification_safe(
            question=request.question,
            sql=res.get("sql"),
            status=res.get("status", "unknown"),
            latency_ms=res.get("response_time_ms", 0),
            answer=res.get("answer"),
        )
        return res
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Assistant processing failed: {exc}",
        ) from exc


# ============================================================
# SPEECH-TO-TEXT & S1-MINI NORMALIZATION ENDPOINTS
# ============================================================

@app.post("/api/transcribe")
async def transcribe_audio(
    file: UploadFile = File(...),
    language: str | None = Form(None),
):
    """
    Transcribe spoken voice questions using Whisper-large-v3, normalized with
    Hugging Face S1-mini (superwhisper/s1-mini) for speech artifact removal
    and Sakthi Sugars domain preservation.
    """
    try:
        audio_bytes = await file.read()
        if not audio_bytes:
            raise HTTPException(status_code=400, detail="Empty audio file received.")

        result = whisper_service.transcribe_audio(
            file_bytes=audio_bytes,
            filename=file.filename or "audio.webm",
            content_type=file.content_type or "audio/webm",
            language=language,
        )

        if not result.get("success", False):
            raise HTTPException(
                status_code=500,
                detail=result.get("error", "Whisper transcription failed."),
            )

        raw_transcript = result.get("text", "").strip()

        # Step: S1-mini voice transcript normalization
        try:
            normalized_transcript = s1_service.normalize_transcript(raw_transcript)
        except Exception as norm_exc:
            logger.warning(f"S1 normalization error: {norm_exc}. Using raw transcript fallback.")
            normalized_transcript = raw_transcript

        final_text = normalized_transcript or raw_transcript

        return {
            "success": True,
            "text": final_text,
            "raw_transcript": raw_transcript,
            "normalized_question": final_text,
            "model": result.get("model", "whisper-large-v3"),
            "language": result.get("language", "en"),
            "duration": result.get("duration"),
            "normalization_model": "superwhisper/s1-mini",
        }

    except HTTPException:
        raise
    except Exception as exc:
        logger.error(f"Error handling /api/transcribe: {exc}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/api/chat/voice")
async def chat_voice_endpoint(
    file: UploadFile = File(...),
    conversation_id: str = Form("default_session"),
    language: str | None = Form(None),
):
    """
    End-to-end Voice Assistant Endpoint:
    Voice Audio → Whisper STT → S1-mini Normalization → AI Orchestrator → Response.
    """
    try:
        audio_bytes = await file.read()
        if not audio_bytes:
            raise HTTPException(status_code=400, detail="Empty audio file received.")

        # 1. Whisper Speech-to-Text
        whisper_res = whisper_service.transcribe_audio(
            file_bytes=audio_bytes,
            filename=file.filename or "audio.webm",
            content_type=file.content_type or "audio/webm",
            language=language,
        )
        if not whisper_res.get("success", False):
            raise HTTPException(
                status_code=500,
                detail=whisper_res.get("error", "Whisper transcription failed."),
            )

        raw_transcript = whisper_res.get("text", "").strip()

        # 2. Process Voice Transcript via S1-mini & AI Orchestrator
        response = orchestrator.process_voice_transcript(
            raw_transcript=raw_transcript,
            conversation_id=conversation_id,
        )
        _record_verification_safe(
            question=raw_transcript,
            sql=response.get("sql"),
            status=response.get("status", "unknown"),
            latency_ms=response.get("response_time_ms", 0),
            answer=response.get("answer"),
        )
        return response

    except HTTPException:
        raise
    except Exception as exc:
        logger.error(f"Error handling /api/chat/voice: {exc}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc)) from exc