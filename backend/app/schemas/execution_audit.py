from datetime import datetime

from pydantic import BaseModel, Field


class ExecutionEventResponse(BaseModel):
    id: str
    event_type: str
    actor_type: str
    actor_id: str | None
    attempt: int
    safe_details: dict
    created_at: datetime


class ExecutionResponse(BaseModel):
    id: str
    workflow_type: str
    workflow_name: str
    status: str
    actor_type: str
    actor_id: str | None
    related_entities: dict
    correlation_id: str | None
    parent_execution_id: str | None
    retry_count: int
    provider_name: str | None
    model_name: str | None
    failure_category: str | None
    error_summary: str | None
    started_at: datetime | None
    completed_at: datetime | None
    duration_ms: int | None
    created_at: datetime
    events: list[ExecutionEventResponse] = Field(default_factory=list)


class ExecutionPage(BaseModel):
    items: list[ExecutionResponse]
    total: int
    limit: int
    offset: int


class ExecutionSummary(BaseModel):
    total: int
    queued: int
    running: int
    succeeded: int
    failed: int
    retrying: int
    cancelled: int
