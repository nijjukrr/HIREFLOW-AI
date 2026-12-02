import hashlib
import json
import time

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.db.models import (
    AnswerFindingState,
    InterviewAnswerEvidenceRun,
    InterviewSession,
    InterviewSummary,
    InterviewSummaryRevision,
    InterviewSummaryStatus,
)
from backend.app.interviews.answer_evidence import build_answer_evidence_response
from backend.app.interviews.transcription import REDACTED_PLACEHOLDER, active_consent_for_session
from backend.app.schemas.interviews import (
    InterviewSummaryDetailResponse,
    InterviewSummaryRevisionResponse,
    InterviewSummaryWrapperResponse,
)

SUMMARY_ENGINE_VERSION = "interview-summary-v1"
SUMMARY_PROMPT_VERSION = "interview-summary-v1"
SUMMARY_SCHEMA_VERSION = "interview-summary-v1"

SUMMARY_DISCLAIMER = (
    "Structured interview summary for human review only. Does not rank, score, or reject "
    "candidates. Related evidence is distinct from direct evidence, and not evidenced does not "
    "mean the candidate lacks the skill."
)


def _latest_m5d_run(
    db: Session, session: InterviewSession
) -> InterviewAnswerEvidenceRun | None:
    return db.scalar(
        select(InterviewAnswerEvidenceRun)
        .where(
            InterviewAnswerEvidenceRun.session_id == session.id,
            InterviewAnswerEvidenceRun.organization_id == session.organization_id,
        )
        .order_by(InterviewAnswerEvidenceRun.created_at.desc())
    )


def _source_checksum(run: InterviewAnswerEvidenceRun) -> str:
    payload = {
        "run_id": run.id,
        "findings": [
            {
                "id": f.id,
                "state": f.finding_state.value,
                "redacted": f.redacted_at.isoformat() if f.redacted_at else None,
                "reviews": [
                    {
                        "id": r.id,
                        "decision": r.decision.value,
                        "corrected_state": r.corrected_state.value if r.corrected_state else None,
                        "corrected_summary": r.corrected_summary,
                    }
                    for r in sorted(f.reviews, key=lambda item: (item.created_at, item.id))
                ],
            }
            for f in sorted(run.findings, key=lambda item: item.id)
        ],
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


def generate_interview_summary(
    db: Session,
    *,
    session: InterviewSession,
    actor_id: str,
    requested_provider: str = "deterministic",
    fallback_to_deterministic: bool = True,
) -> InterviewSummary:
    consent = active_consent_for_session(
        db, session_id=session.id, organization_id=session.organization_id
    )
    if consent is None:
        raise HTTPException(
            status_code=409,
            detail="Active interview consent is required before generating an interview summary",
        )

    latest_run = _latest_m5d_run(db, session)
    if latest_run is None:
        raise HTTPException(
            status_code=409,
            detail="Run answer evidence analysis before generating an interview summary",
        )

    settings = get_settings()
    fallback_reason: str | None = None
    if requested_provider == "gemini":
        if not settings.gemini_enabled or not settings.gemini_api_key.strip():
            if not fallback_to_deterministic:
                raise HTTPException(
                    status_code=409, detail="Gemini interview summary generation is disabled"
                )
            fallback_reason = "Gemini is disabled or unconfigured; used deterministic fallback."
        else:
            fallback_reason = "Gemini live call skipped; used deterministic fallback."

    started = time.perf_counter()
    ae = build_answer_evidence_response(db, session)
    counts = {
        AnswerFindingState.direct_evidence.value: 0,
        AnswerFindingState.related_evidence.value: 0,
        AnswerFindingState.requires_human_verification.value: 0,
        AnswerFindingState.not_evidenced.value: 0,
    }
    question_summaries = []
    criterion_map: dict[str, dict] = {}
    unresolved = []

    for f in ae.findings:
        counts[f.effective_state] = counts.get(f.effective_state, 0) + 1
        segs = [s.model_dump() for s in f.segments]
        review_ids = [r.id for r in f.reviews]
        question_summaries.append(
            {
                "finding_id": f.id,
                "question_id": f.question_id,
                "question_text": f.question_text,
                "criterion_id": f.criterion_id,
                "criterion_name": f.criterion_name,
                "effective_state": f.effective_state,
                "original_state": f.original_state,
                "summary": f.summary,
                "matched_terms": f.matched_terms,
                "matched_related_terms": f.matched_related_terms,
                "missing_terms": f.missing_terms,
                "segments": segs,
                "review_ids": review_ids,
            }
        )
        crit_entry = criterion_map.setdefault(
            f.criterion_id,
            {
                "criterion_id": f.criterion_id,
                "criterion_name": f.criterion_name,
                "states": [],
                "segment_count": 0,
            },
        )
        crit_entry["states"].append(f.effective_state)
        crit_entry["segment_count"] += len(segs)

        if f.effective_state in {
            AnswerFindingState.requires_human_verification.value,
            AnswerFindingState.not_evidenced.value,
        }:
            unresolved.append(
                {
                    "finding_id": f.id,
                    "question_id": f.question_id,
                    "criterion_name": f.criterion_name,
                    "effective_state": f.effective_state,
                    "follow_up_prompt": (
                        f"Clarify '{f.criterion_name}' directly with the candidate"
                        + (
                            f" (terms not evidenced: {', '.join(f.missing_terms)})"
                            if f.missing_terms
                            else ""
                        )
                        + "."
                    ),
                }
            )

    structured_payload = {
        "overview": {
            "total_questions": len(ae.findings),
            **counts,
        },
        "question_summaries": question_summaries,
        "criterion_coverage": list(criterion_map.values()),
        "unresolved_and_followups": unresolved,
    }

    summary_text = (
        f"Interview summary across {len(ae.findings)} question(s): "
        f"{counts['direct_evidence']} direct evidence, "
        f"{counts['related_evidence']} related evidence, "
        f"{counts['requires_human_verification']} requiring human verification, "
        f"{counts['not_evidenced']} not evidenced."
    )

    latency_ms = max(1, int((time.perf_counter() - started) * 1000))
    input_checksum = _source_checksum(latest_run)
    output_payload = {
        "summary_text": summary_text,
        "structured_payload": structured_payload,
    }
    output_checksum = hashlib.sha256(
        json.dumps(output_payload, sort_keys=True).encode("utf-8")
    ).hexdigest()

    summary = InterviewSummary(
        organization_id=session.organization_id,
        session_id=session.id,
        answer_evidence_run_id=latest_run.id,
        engine_version=SUMMARY_ENGINE_VERSION,
        input_checksum=input_checksum,
        output_checksum=output_checksum,
        requested_provider=requested_provider,
        provider_name="deterministic",
        model_name="rules-v1",
        prompt_template_version=SUMMARY_PROMPT_VERSION,
        output_schema_version=SUMMARY_SCHEMA_VERSION,
        validation_status="valid",
        latency_ms=latency_ms,
        fallback_reason=fallback_reason,
        current_revision_number=1,
        created_by=actor_id,
    )
    db.add(summary)
    db.flush()
    db.add(
        InterviewSummaryRevision(
            organization_id=session.organization_id,
            summary_id=summary.id,
            revision_number=1,
            summary_text=summary_text,
            structured_payload=structured_payload,
            status=InterviewSummaryStatus.proposed,
            change_note="Initial deterministic interview summary",
            edited_by=actor_id,
        )
    )
    db.commit()
    db.refresh(summary)
    return summary


def _latest_summary(
    db: Session, session: InterviewSession, *, for_update: bool = False
) -> InterviewSummary | None:
    statement = (
        select(InterviewSummary)
        .where(
            InterviewSummary.session_id == session.id,
            InterviewSummary.organization_id == session.organization_id,
        )
        .order_by(InterviewSummary.created_at.desc())
    )
    if for_update:
        statement = statement.with_for_update()
    return db.scalar(statement)


def revise_interview_summary(
    db: Session,
    *,
    session: InterviewSession,
    actor_id: str,
    summary_text: str | None,
    status: str | None,
    change_note: str | None,
) -> InterviewSummary:
    consent = active_consent_for_session(
        db, session_id=session.id, organization_id=session.organization_id
    )
    if consent is None:
        raise HTTPException(
            status_code=409, detail="Active interview consent is required to edit summaries"
        )
    summary = _latest_summary(db, session, for_update=True)
    if summary is None:
        raise HTTPException(status_code=404, detail="Interview summary not found")
    if summary.redacted_at is not None:
        raise HTTPException(status_code=409, detail="Redacted summaries cannot be edited")

    revs = sorted(summary.revisions, key=lambda r: r.revision_number)
    previous = revs[-1]
    if (
        status == InterviewSummaryStatus.approved.value
        and previous.status == InterviewSummaryStatus.approved
    ):
        raise HTTPException(status_code=409, detail="Interview summary is already approved")
    next_rev = summary.current_revision_number + 1
    next_status = (
        InterviewSummaryStatus(status)
        if status
        else (InterviewSummaryStatus.proposed if summary_text else previous.status)
    )
    summary.current_revision_number = next_rev
    db.add(
        InterviewSummaryRevision(
            organization_id=session.organization_id,
            summary_id=summary.id,
            revision_number=next_rev,
            summary_text=summary_text or previous.summary_text,
            structured_payload=previous.structured_payload,
            status=next_status,
            change_note=change_note,
            edited_by=actor_id,
        )
    )
    db.commit()
    db.refresh(summary)
    return summary


def build_summary_wrapper_response(
    db: Session, session: InterviewSession
) -> InterviewSummaryWrapperResponse:
    has_consent = (
        active_consent_for_session(
            db, session_id=session.id, organization_id=session.organization_id
        )
        is not None
    )
    summary = _latest_summary(db, session)
    if summary is None:
        return InterviewSummaryWrapperResponse(
            session_id=session.id,
            has_active_consent=has_consent,
            disclaimer=SUMMARY_DISCLAIMER,
            summary=None,
        )

    latest_run = _latest_m5d_run(db, session)
    is_redacted = summary.redacted_at is not None
    is_stale = (
        not is_redacted
        and latest_run is not None
        and summary.input_checksum != _source_checksum(latest_run)
    )
    revs = sorted(summary.revisions, key=lambda r: r.revision_number)
    rev_models = [
        InterviewSummaryRevisionResponse(
            id=r.id,
            revision_number=r.revision_number,
            summary_text=REDACTED_PLACEHOLDER if is_redacted else r.summary_text,
            structured_payload={} if is_redacted else r.structured_payload,
            status=InterviewSummaryStatus.redacted.value if is_redacted else r.status.value,
            change_note=r.change_note,
            edited_by=r.edited_by,
            created_at=r.created_at,
        )
        for r in revs
    ]
    return InterviewSummaryWrapperResponse(
        session_id=session.id,
        has_active_consent=has_consent,
        disclaimer=SUMMARY_DISCLAIMER,
        summary=InterviewSummaryDetailResponse(
            id=summary.id,
            answer_evidence_run_id=summary.answer_evidence_run_id,
            engine_version=summary.engine_version,
            input_checksum=summary.input_checksum,
            output_checksum=summary.output_checksum,
            requested_provider=summary.requested_provider,
            provider_name=summary.provider_name,
            model_name=summary.model_name,
            prompt_template_version=summary.prompt_template_version,
            output_schema_version=summary.output_schema_version,
            validation_status=summary.validation_status,
            latency_ms=summary.latency_ms,
            fallback_reason=summary.fallback_reason,
            is_stale=is_stale,
            current_revision_number=summary.current_revision_number,
            current_revision=rev_models[-1],
            revisions=rev_models,
            redacted_at=summary.redacted_at,
            redaction_reason=summary.redaction_reason,
            created_at=summary.created_at,
        ),
    )
