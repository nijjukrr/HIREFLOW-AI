import re
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from backend.app.db.models import ExecutionStatus, WorkflowExecution, WorkflowExecutionEvent

SENSITIVE = re.compile(
    r"(?i)(token|secret|password|credential|authorization|resume|transcript|audio|prompt)"
)


def safe_details(value: dict | None) -> dict:
    result = {}
    for key, item in (value or {}).items():
        if SENSITIVE.search(str(key)):
            result[str(key)] = "[redacted]"
        elif isinstance(item, (str, int, float, bool)) or item is None:
            result[str(key)] = item
    return result


def safe_error(exc: Exception) -> str:
    text = str(exc).replace("\n", " ")[:500]
    return "Sensitive error details redacted" if SENSITIVE.search(text) else text


def start_execution(
    db: Session,
    *,
    organization_id: str,
    workflow_type: str,
    workflow_name: str,
    actor_type: str,
    actor_id: str | None,
    correlation_id: str | None,
    related_entities: dict,
    provider_name: str | None = None,
    model_name: str | None = None,
    retry_count: int = 0,
    parent_execution_id: str | None = None,
) -> WorkflowExecution:
    now = datetime.now(UTC)
    execution = WorkflowExecution(
        organization_id=organization_id,
        workflow_type=workflow_type,
        workflow_name=workflow_name,
        status=ExecutionStatus.running,
        actor_type=actor_type,
        actor_id=actor_id,
        correlation_id=correlation_id,
        related_entities=safe_details(related_entities),
        provider_name=provider_name,
        model_name=model_name,
        retry_count=retry_count,
        parent_execution_id=parent_execution_id,
        started_at=now,
    )
    db.add(execution)
    db.flush()
    db.add(
        WorkflowExecutionEvent(
            organization_id=organization_id,
            execution_id=execution.id,
            event_type="started",
            actor_type=actor_type,
            actor_id=actor_id,
            attempt=retry_count,
            safe_details={},
        )
    )
    return execution


def finish_execution(
    db: Session,
    execution: WorkflowExecution,
    *,
    succeeded: bool,
    failure_category: str | None = None,
    error: Exception | None = None,
    details: dict | None = None,
) -> None:
    now = datetime.now(UTC)
    execution.status = ExecutionStatus.succeeded if succeeded else ExecutionStatus.failed
    execution.completed_at = now
    if execution.started_at:
        start = (
            execution.started_at
            if execution.started_at.tzinfo
            else execution.started_at.replace(tzinfo=UTC)
        )
        execution.duration_ms = max(0, round((now - start).total_seconds() * 1000))
    execution.failure_category = failure_category
    execution.error_summary = safe_error(error) if error else None
    db.add(
        WorkflowExecutionEvent(
            organization_id=execution.organization_id,
            execution_id=execution.id,
            event_type=execution.status.value,
            actor_type=execution.actor_type,
            actor_id=execution.actor_id,
            attempt=execution.retry_count,
            safe_details=safe_details(details),
        )
    )
