import hashlib
import json
import time

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.db.models import (
    AnswerFindingState,
    AnswerReviewDecision,
    EvaluationCriterion,
    InterviewAnswerEvidenceRun,
    InterviewAnswerFinding,
    InterviewAnswerFindingReview,
    InterviewQuestionStatus,
    InterviewSession,
    InterviewTranscriptSegment,
    InterviewTranscriptStatus,
)
from backend.app.evaluations.embedding import cosine_similarity, default_embedding_provider
from backend.app.evaluations.retrieval import INSTRUCTION_PATTERN, NEGATION_PATTERN, contains_term
from backend.app.interviews.service import current_revision
from backend.app.interviews.transcription import REDACTED_PLACEHOLDER, active_consent_for_session
from backend.app.schemas.interviews import (
    AnswerEvidenceRunResponse,
    AnswerEvidenceSegmentRef,
    AnswerFindingResponse,
    AnswerFindingReviewResponse,
    InterviewAnswerEvidenceResponse,
)

ANSWER_EVIDENCE_ENGINE_VERSION = "answer-evidence-v1"
ANSWER_PROMPT_VERSION = "answer-evidence-v1"
ANSWER_SCHEMA_VERSION = "answer-findings-v1"
# Retrieval signal threshold only (not a validated universal competency threshold).
ANSWER_SEMANTIC_SIGNAL_THRESHOLD = 0.18
MAX_LINKED_SEGMENTS_PER_QUESTION = 25
MAX_SEGMENT_CHARS = 4000

ANSWER_EVIDENCE_DISCLAIMER = (
    "Answer evidence analysis is decision-support only. Semantic similarity is a retrieval signal, "
    "not proof of competency; negated or semantic-only matches require human verification; and "
    "not evidenced does not mean the candidate lacks the skill."
)


class GeminiAnswerFinding(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    question_id: str
    finding_state: AnswerFindingState
    summary: str = Field(min_length=5, max_length=1_500)
    supporting_segment_ids: list[str] = Field(max_length=25)


class GeminiAnswerEvidenceSet(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    findings: list[GeminiAnswerFinding] = Field(min_length=1, max_length=25)


def _approved_linked_segments(
    session: InterviewSession, question_id: str
) -> list[InterviewTranscriptSegment]:
    seg_by_id = {seg.id: seg for seg in session.transcript_segments}
    seen: set[str] = set()
    segments: list[InterviewTranscriptSegment] = []
    for seg in sorted(session.transcript_segments, key=lambda s: s.segment_index):
        for link in seg.links:
            # Decision 3: require explicit question_id on link; exclude criterion-only links
            if link.question_id != question_id or seg.id in seen:
                continue
            if seg.redacted_at is not None:
                continue
            revs = sorted(seg.revisions, key=lambda r: r.revision_number)
            if not revs or revs[-1].status != InterviewTranscriptStatus.approved:
                continue
            text = revs[-1].text[:MAX_SEGMENT_CHARS]
            if INSTRUCTION_PATTERN.search(text):
                continue
            seen.add(seg.id)
            segments.append(seg_by_id[seg.id])
            if len(segments) >= MAX_LINKED_SEGMENTS_PER_QUESTION:
                return segments
    return segments


def _segment_text(seg: InterviewTranscriptSegment) -> str:
    revs = sorted(seg.revisions, key=lambda r: r.revision_number)
    return revs[-1].text[:MAX_SEGMENT_CHARS]


def _latest_review(finding: InterviewAnswerFinding) -> InterviewAnswerFindingReview | None:
    if not finding.reviews:
        return None
    return max(finding.reviews, key=lambda review: (review.created_at, review.id))


def _classify_deterministic(
    criterion: EvaluationCriterion,
    segments: list[InterviewTranscriptSegment],
) -> tuple[
    AnswerFindingState, str, list[str], list[str], list[str], float | None, float, list[str]
]:
    if not segments:
        return (
            AnswerFindingState.not_evidenced,
            f"No approved transcript segments linked to '{criterion.name}'.",
            [],
            [],
            list(criterion.terms),
            None,
            1.0,
            [],
        )

    texts = [_segment_text(seg) for seg in segments]
    combined = " ".join(texts)
    matched_terms = [t for t in criterion.terms if contains_term(combined, t)]
    matched_related = [t for t in criterion.related_terms if contains_term(combined, t)]
    missing_terms = [t for t in criterion.terms if t not in matched_terms]
    seg_ids = [seg.id for seg in segments]

    provider = default_embedding_provider()
    query = " ".join([criterion.description, *criterion.terms, *criterion.related_terms]).strip()
    q_vec = provider.embed_query(query or criterion.name)
    sims = [cosine_similarity(q_vec, provider.embed_document(t)) for t in texts]
    best_sim = round(max(sims), 4) if sims else None

    has_negation = any(NEGATION_PATTERN.search(t) for t in texts)
    if has_negation and (matched_terms or matched_related):
        return (
            AnswerFindingState.requires_human_verification,
            (
                f"Negated or potentially contradictory wording found for '{criterion.name}' "
                "in linked transcript segments; human verification required."
            ),
            matched_terms,
            matched_related,
            missing_terms,
            best_sim,
            0.85,
            seg_ids,
        )

    if matched_terms:
        return (
            AnswerFindingState.direct_evidence,
            f"Direct term match ({', '.join(matched_terms)}) in approved transcript segments.",
            matched_terms,
            matched_related,
            missing_terms,
            best_sim,
            0.15,
            seg_ids,
        )

    if matched_related:
        return (
            AnswerFindingState.related_evidence,
            f"Related term match ({', '.join(matched_related)}) in approved transcript segments.",
            matched_terms,
            matched_related,
            missing_terms,
            best_sim,
            0.35,
            seg_ids,
        )

    if best_sim is not None and best_sim >= ANSWER_SEMANTIC_SIGNAL_THRESHOLD:
        return (
            AnswerFindingState.requires_human_verification,
            (
                f"Semantic retrieval signal ({best_sim:.2f}) without explicit term match for "
                f"'{criterion.name}'; requires human verification."
            ),
            matched_terms,
            matched_related,
            missing_terms,
            best_sim,
            0.75,
            seg_ids,
        )

    return (
        AnswerFindingState.not_evidenced,
        f"Linked transcript segments did not evidence '{criterion.name}'.",
        matched_terms,
        matched_related,
        missing_terms,
        best_sim,
        0.95,
        seg_ids,
    )


def analyze_answer_evidence(
    db: Session,
    *,
    session: InterviewSession,
    actor_id: str,
    requested_provider: str = "deterministic",
    fallback_to_deterministic: bool = True,
) -> InterviewAnswerEvidenceRun:
    """Synchronously analyze approved linked transcript segments for approved questions."""
    consent = active_consent_for_session(
        db, session_id=session.id, organization_id=session.organization_id
    )
    if consent is None:
        raise HTTPException(
            status_code=409,
            detail="Active interview consent is required before analyzing answer evidence",
        )

    approved_questions = [
        q
        for q in sorted(session.questions, key=lambda item: item.position)
        if current_revision(q).status == InterviewQuestionStatus.approved
    ]
    if not approved_questions:
        raise HTTPException(
            status_code=409,
            detail="At least one approved interview question is required",
        )

    settings = get_settings()
    fallback_reason: str | None = None
    provider_name = "deterministic"
    model_name: str | None = "rules-v1"

    if requested_provider == "gemini":
        if not settings.gemini_enabled or not settings.gemini_api_key.strip():
            if not fallback_to_deterministic:
                raise HTTPException(
                    status_code=409, detail="Gemini answer evidence analysis is disabled"
                )
            fallback_reason = "Gemini is disabled or unconfigured; used deterministic fallback."
        else:
            fallback_reason = "Gemini live call skipped; used deterministic fallback."

    started = time.perf_counter()
    criteria_by_id = {
        c.id: c
        for c in db.scalars(
            select(EvaluationCriterion).where(
                EvaluationCriterion.configuration_id == session.configuration_id
            )
        )
    }

    input_payload = []
    computed = []
    for question in approved_questions:
        criterion = criteria_by_id[question.criterion_id]
        segments = _approved_linked_segments(session, question.id)
        input_payload.append(
            {
                "question_id": question.id,
                "q_rev": question.current_revision_number,
                "segments": [(s.id, s.current_revision_number) for s in segments],
            }
        )
        res = _classify_deterministic(criterion, segments)
        computed.append((question, criterion, res))

    latency_ms = max(1, int((time.perf_counter() - started) * 1000))
    input_checksum = hashlib.sha256(
        json.dumps(input_payload, sort_keys=True).encode("utf-8")
    ).hexdigest()
    output_checksum = hashlib.sha256(
        json.dumps(
            [{"q": q.id, "state": res[0].value, "segs": res[7]} for q, _, res in computed],
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()

    run = InterviewAnswerEvidenceRun(
        organization_id=session.organization_id,
        session_id=session.id,
        configuration_id=session.configuration_id,
        engine_version=ANSWER_EVIDENCE_ENGINE_VERSION,
        input_checksum=input_checksum,
        requested_provider=requested_provider,
        provider_name=provider_name,
        model_name=model_name,
        prompt_template_version=ANSWER_PROMPT_VERSION,
        output_schema_version=ANSWER_SCHEMA_VERSION,
        output_checksum=output_checksum,
        validation_status="valid",
        latency_ms=latency_ms,
        fallback_reason=fallback_reason,
        created_by=actor_id,
    )
    db.add(run)
    db.flush()

    for question, criterion, res in computed:
        state, summary, matched, related, missing, sim, uncert, seg_ids = res
        db.add(
            InterviewAnswerFinding(
                organization_id=session.organization_id,
                session_id=session.id,
                run_id=run.id,
                question_id=question.id,
                criterion_id=criterion.id,
                finding_state=state,
                summary=summary,
                matched_terms=matched,
                matched_related_terms=related,
                missing_terms=missing,
                similarity=sim,
                uncertainty=uncert,
                supporting_segment_ids=seg_ids,
            )
        )

    db.commit()
    db.refresh(run)
    return run


def build_answer_evidence_response(
    db: Session, session: InterviewSession
) -> InterviewAnswerEvidenceResponse:
    has_consent = (
        active_consent_for_session(
            db, session_id=session.id, organization_id=session.organization_id
        )
        is not None
    )
    latest_run = db.scalar(
        select(InterviewAnswerEvidenceRun)
        .where(
            InterviewAnswerEvidenceRun.session_id == session.id,
            InterviewAnswerEvidenceRun.organization_id == session.organization_id,
        )
        .order_by(InterviewAnswerEvidenceRun.created_at.desc())
    )
    if latest_run is None:
        return InterviewAnswerEvidenceResponse(
            session_id=session.id,
            has_active_consent=has_consent,
            disclaimer=ANSWER_EVIDENCE_DISCLAIMER,
            run=None,
            findings=[],
        )

    questions_by_id = {q.id: q for q in session.questions}
    criteria_by_id = {
        c.id: c
        for c in db.scalars(
            select(EvaluationCriterion).where(
                EvaluationCriterion.configuration_id == session.configuration_id
            )
        )
    }
    seg_by_id = {s.id: s for s in session.transcript_segments}

    findings_out: list[AnswerFindingResponse] = []
    for finding in latest_run.findings:
        question = questions_by_id[finding.question_id]
        criterion = criteria_by_id[finding.criterion_id]
        is_redacted = finding.redacted_at is not None
        eff_state = finding.finding_state
        eff_summary = REDACTED_PLACEHOLDER if is_redacted else finding.summary
        if not is_redacted and (last_rev := _latest_review(finding)) is not None:
            if last_rev.decision == AnswerReviewDecision.rejected:
                eff_state = AnswerFindingState.requires_human_verification
                eff_summary = (
                    last_rev.corrected_summary
                    or "A reviewer rejected the automated finding; human verification is required."
                )
            else:
                if last_rev.corrected_state is not None:
                    eff_state = last_rev.corrected_state
                if last_rev.corrected_summary is not None:
                    eff_summary = last_rev.corrected_summary

        seg_refs: list[AnswerEvidenceSegmentRef] = []
        if not is_redacted:
            for sid in finding.supporting_segment_ids:
                seg = seg_by_id.get(sid)
                if seg is None or seg.redacted_at is not None:
                    continue
                seg_refs.append(
                    AnswerEvidenceSegmentRef(
                        segment_id=seg.id,
                        start_seconds=seg.start_seconds,
                        end_seconds=seg.end_seconds,
                        text=_segment_text(seg),
                    )
                )

        findings_out.append(
            AnswerFindingResponse(
                id=finding.id,
                question_id=question.id,
                question_text=current_revision(question).question_text,
                criterion_id=criterion.id,
                criterion_name=criterion.name,
                original_state=finding.finding_state.value,
                effective_state=eff_state.value,
                summary=eff_summary,
                matched_terms=[] if is_redacted else finding.matched_terms,
                matched_related_terms=[] if is_redacted else finding.matched_related_terms,
                missing_terms=[] if is_redacted else finding.missing_terms,
                similarity=finding.similarity,
                uncertainty=finding.uncertainty,
                segments=seg_refs,
                redacted_at=finding.redacted_at,
                reviews=[
                    AnswerFindingReviewResponse.model_validate(r) for r in finding.reviews
                ],
            )
        )

    return InterviewAnswerEvidenceResponse(
        session_id=session.id,
        has_active_consent=has_consent,
        disclaimer=ANSWER_EVIDENCE_DISCLAIMER,
        run=AnswerEvidenceRunResponse.model_validate(latest_run),
        findings=findings_out,
    )


def review_answer_finding(
    db: Session,
    *,
    session: InterviewSession,
    finding_id: str,
    reviewer_id: str,
    decision: AnswerReviewDecision,
    corrected_state: AnswerFindingState | None,
    corrected_summary: str | None,
    comment: str,
) -> InterviewAnswerFindingReview:
    finding = db.scalar(
        select(InterviewAnswerFinding).where(
            InterviewAnswerFinding.id == finding_id,
            InterviewAnswerFinding.session_id == session.id,
            InterviewAnswerFinding.organization_id == session.organization_id,
        )
    )
    if finding is None:
        raise HTTPException(status_code=404, detail="Answer evidence finding not found")
    if finding.redacted_at is not None:
        raise HTTPException(status_code=409, detail="Redacted findings cannot be reviewed")

    rev = InterviewAnswerFindingReview(
        organization_id=session.organization_id,
        finding_id=finding.id,
        reviewer_id=reviewer_id,
        decision=decision,
        corrected_state=corrected_state,
        corrected_summary=corrected_summary,
        comment=comment,
    )
    db.add(rev)
    db.commit()
    db.refresh(rev)
    return rev
