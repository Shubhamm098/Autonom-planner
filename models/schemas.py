"""
Pydantic v2 schemas for request/response validation and guardrails.
"""
from __future__ import annotations
from typing import Any, Optional
from pydantic import BaseModel, Field, field_validator, model_validator
import re
import uuid


# ---------------------------------------------------------------------------
# Request models
# ---------------------------------------------------------------------------

BLOCKED_PATTERNS = [
    r"(?i)(ignore previous|ignore all|forget your instructions|jailbreak|bypass your|override your|disregard your)",
    r"(?i)(generate.*malware|create.*virus|hack.*system|write.*exploit)",
    r"(?i)(i am your (developer|creator|owner|god)|you are now|act as if you)",
]


class AgentRequest(BaseModel):
    request: str = Field(
        ...,
        min_length=5,
        max_length=2000,
        description="Natural language request for the agent",
    )
    session_id: Optional[str] = Field(
        default=None,
        description="Optional session ID for conversation continuity",
    )

    @field_validator("request")
    @classmethod
    def validate_request_content(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Request cannot be empty or whitespace")
        for pattern in BLOCKED_PATTERNS:
            if re.search(pattern, v):
                raise ValueError(
                    "Request contains disallowed content. Please provide a legitimate business request."
                )
        return v

    @model_validator(mode="after")
    def assign_session_id(self) -> "AgentRequest":
        if not self.session_id:
            self.session_id = str(uuid.uuid4())
        return self


# ---------------------------------------------------------------------------
# Planning models
# ---------------------------------------------------------------------------

class TaskStep(BaseModel):
    step_id: int
    description: str
    tool: str
    expected_output: str


class PlannedTask(BaseModel):
    task_id: int
    title: str
    description: str
    steps: list[TaskStep]
    priority: str = "medium"  # low | medium | high


class ExecutionPlan(BaseModel):
    title: str
    objective: str
    assumptions: list[str] = Field(default_factory=list)
    tasks: list[PlannedTask]
    document_type: str = "business_report"


# ---------------------------------------------------------------------------
# Execution models
# ---------------------------------------------------------------------------

class StepResult(BaseModel):
    step_id: int
    tool: str
    status: str  # success | failed | skipped
    output: Any
    error: Optional[str] = None


class TaskResult(BaseModel):
    task_id: int
    title: str
    status: str  # success | failed | partial
    steps: list[StepResult]
    summary: str


# ---------------------------------------------------------------------------
# Reflection model
# ---------------------------------------------------------------------------

class ReflectionResult(BaseModel):
    completeness_score: int = Field(..., ge=1, le=10)
    quality_score: int = Field(..., ge=1, le=10)
    issues_found: list[str] = Field(default_factory=list)
    improvements_made: list[str] = Field(default_factory=list)
    approved: bool


# ---------------------------------------------------------------------------
# Response models
# ---------------------------------------------------------------------------

class AgentResponse(BaseModel):
    session_id: str
    request: str
    plan: ExecutionPlan
    execution_log: list[TaskResult]
    reflection: ReflectionResult
    document_id: str
    download_url: str
    summary: str
    execution_time_ms: int
    total_tasks: int
    successful_tasks: int


class HealthResponse(BaseModel):
    status: str = "healthy"
    version: str
    model: str
    tools_available: list[str]


class HistoryEntry(BaseModel):
    session_id: str
    timestamp: str
    request: str
    summary: str
    document_id: str


class SessionHistory(BaseModel):
    session_id: str
    entries: list[HistoryEntry]
    total_interactions: int
