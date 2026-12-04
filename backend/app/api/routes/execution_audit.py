from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import selectinload

from backend.app.api.deps import DbSession, Principal, require_roles
from backend.app.db.models import ExecutionStatus, Role, WorkflowExecution
from backend.app.schemas.execution_audit import (
    ExecutionEventResponse,
    ExecutionPage,
    ExecutionResponse,
    ExecutionSummary,
)

router = APIRouter(prefix="/execution-audit", tags=["execution audit"])
Viewer = Annotated[
    Principal, Depends(require_roles(Role.owner, Role.admin, Role.recruiter, Role.reviewer))
]


def response(item):
    return ExecutionResponse(
        id=item.id,
        workflow_type=item.workflow_type,
        workflow_name=item.workflow_name,
        status=item.status.value,
        actor_type=item.actor_type,
        actor_id=item.actor_id,
        related_entities=item.related_entities,
        correlation_id=item.correlation_id,
        parent_execution_id=item.parent_execution_id,
        retry_count=item.retry_count,
        provider_name=item.provider_name,
        model_name=item.model_name,
        failure_category=item.failure_category,
        error_summary=item.error_summary,
        started_at=item.started_at,
        completed_at=item.completed_at,
        duration_ms=item.duration_ms,
        created_at=item.created_at,
        events=[
            ExecutionEventResponse.model_validate(event, from_attributes=True)
            for event in item.events
        ],
    )


@router.get("", response_model=ExecutionPage)
def list_executions(
    principal: Viewer,
    db: DbSession,
    workflow_type: str | None = None,
    status: ExecutionStatus | None = None,
    search: Annotated[str | None, Query(max_length=100)] = None,
    since: datetime | None = None,
    until: datetime | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    offset: Annotated[int, Query(ge=0, le=10000)] = 0,
):
    if since and until and since > until:
        raise HTTPException(422, "Invalid date range")
    if since and datetime.now(UTC) - (
        since if since.tzinfo else since.replace(tzinfo=UTC)
    ) > timedelta(days=366):
        raise HTTPException(422, "Date range exceeds 366 days")
    filters = [WorkflowExecution.organization_id == principal.organization_id]
    if workflow_type:
        filters.append(WorkflowExecution.workflow_type == workflow_type)
    if status:
        filters.append(WorkflowExecution.status == status)
    if since:
        filters.append(WorkflowExecution.created_at >= since)
    if until:
        filters.append(WorkflowExecution.created_at <= until)
    if search:
        filters.append(
            or_(WorkflowExecution.id == search, WorkflowExecution.correlation_id == search)
        )
    total = db.scalar(select(func.count()).select_from(WorkflowExecution).where(*filters)) or 0
    items = db.scalars(
        select(WorkflowExecution)
        .options(selectinload(WorkflowExecution.events))
        .where(*filters)
        .order_by(WorkflowExecution.created_at.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return ExecutionPage(
        items=[response(item) for item in items], total=total, limit=limit, offset=offset
    )


@router.get("/summary", response_model=ExecutionSummary)
def summary(principal: Viewer, db: DbSession):
    rows = dict(
        db.execute(
            select(WorkflowExecution.status, func.count())
            .where(WorkflowExecution.organization_id == principal.organization_id)
            .group_by(WorkflowExecution.status)
        ).all()
    )
    return ExecutionSummary(
        total=sum(rows.values()), **{state.value: rows.get(state, 0) for state in ExecutionStatus}
    )


@router.get("/{execution_id}", response_model=ExecutionResponse)
def detail(execution_id: str, principal: Viewer, db: DbSession):
    item = db.scalar(
        select(WorkflowExecution)
        .options(selectinload(WorkflowExecution.events))
        .where(
            WorkflowExecution.id == execution_id,
            WorkflowExecution.organization_id == principal.organization_id,
        )
    )
    if item is None:
        raise HTTPException(404, "Execution not found")
    return response(item)
