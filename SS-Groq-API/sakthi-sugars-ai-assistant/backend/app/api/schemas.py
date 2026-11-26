"""Request and response models for the FastAPI endpoints."""

from typing import Any, Literal

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(..., description="User's natural language question")
    conversation_id: str | None = Field(
        default="default_session",
        description="Conversation session ID",
    )
    selected_filters: dict[str, Any] | None = Field(
        default=None,
        description="Structured filter selections from UI controls",
    )


class SQLGenerationRequest(BaseModel):
    question: str


class SQLValidationRequest(BaseModel):
    sql: str


class SQLExecutionRequest(BaseModel):
    sql: str


class AssistantRequest(BaseModel):
    question: str
    conversation_id: str | None = "default_session"


class ChartGenerationRequest(BaseModel):
    question: str
    sql: str | None = None
    rows: list[dict[str, Any]] = Field(default_factory=list)
    columns: list[str] = Field(default_factory=list)
    intent: str | None = ""


class DashboardReportRequest(BaseModel):
    report_type: Literal["overview", "cane_review", "cane_harvest"]
    unit: str = Field(default="ALL", min_length=1, max_length=20)
    division: str = Field(default="ALL", min_length=1, max_length=120)
    start_year: int = Field(..., ge=1990, le=2100)
    start_month: int = Field(..., ge=1, le=12)
    end_year: int = Field(..., ge=1990, le=2100)
    end_month: int = Field(..., ge=1, le=12)


class AnalyticsOverviewRequest(BaseModel):
    calendar_mode: Literal["season", "fy"] | None = None
    season: int = Field(default=2025, ge=2000, le=2100)
    financial_year: str = Field(default="ALL", min_length=1, max_length=20)
    unit: str = Field(default="ALL", min_length=1, max_length=20)
    division: str = Field(default="ALL", min_length=1, max_length=120)
    period: Literal["FULL", "H1", "H2", "Q1", "Q2", "Q3", "Q4", "CUSTOM"] = "FULL"
    start_year: int | None = Field(default=None, ge=1990, le=2100)
    start_month: int | None = Field(default=None, ge=1, le=12)
    end_year: int | None = Field(default=None, ge=1990, le=2100)
    end_month: int | None = Field(default=None, ge=1, le=12)


class RenameConversationRequest(BaseModel):
    title: str
