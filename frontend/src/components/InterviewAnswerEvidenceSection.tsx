import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertCircle, CheckCircle2, ExternalLink, Flag, Play, ShieldAlert } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent, type MouseEvent } from "react";
import {
  ApiError,
  api,
  type AnswerFinding,
  type AnswerFindingState,
  type AnswerReviewDecision,
  type InterviewAnswerEvidence,
} from "../lib/api";

const STATE_LABELS: Record<AnswerFindingState, string> = {
  direct_evidence: "Direct evidence",
  related_evidence: "Related evidence",
  requires_human_verification: "Requires human verification",
  not_evidenced: "Not evidenced",
};

export function InterviewAnswerEvidenceSection({
  sessionId,
  hasActiveConsent,
  geminiAvailable,
}: {
  sessionId: string;
  hasActiveConsent: boolean;
  geminiAvailable: boolean;
}) {
  const queryClient = useQueryClient();
  const [provider, setProvider] = useState<"deterministic" | "gemini">("deterministic");
  const [reviewing, setReviewing] = useState<AnswerFinding | null>(null);
  const [decision, setDecision] = useState<AnswerReviewDecision>("accepted");
  const [correctedState, setCorrectedState] = useState<AnswerFindingState | "">("");
  const [comment, setComment] = useState("");
  const reviewDialogRef = useRef<HTMLFormElement>(null);
  const decisionRef = useRef<HTMLSelectElement>(null);
  const reviewTriggerRef = useRef<HTMLButtonElement | null>(null);

  const evidenceQuery = useQuery({
    queryKey: ["answer-evidence", sessionId],
    queryFn: () => api<InterviewAnswerEvidence>(`/interviews/${sessionId}/answer-evidence`),
  });

  const analyze = useMutation({
    mutationFn: () =>
      api(`/interviews/${sessionId}/answer-evidence/analyze`, {
        method: "POST",
        body: JSON.stringify({ provider, fallback_to_deterministic: true }),
      }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["answer-evidence", sessionId] });
    },
  });

  const submitReview = useMutation({
    mutationFn: () =>
      api(`/interviews/${sessionId}/answer-evidence/findings/${reviewing?.id}/reviews`, {
        method: "POST",
        body: JSON.stringify({
          decision,
          corrected_state: decision === "corrected" && correctedState ? correctedState : null,
          comment,
        }),
      }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["answer-evidence", sessionId] });
      await queryClient.invalidateQueries({ queryKey: ["interview-summary", sessionId] });
      closeReview();
    },
  });

  function openReview(finding: AnswerFinding, trigger: HTMLButtonElement) {
    reviewTriggerRef.current = trigger;
    setDecision("accepted");
    setCorrectedState("");
    setComment("");
    submitReview.reset();
    setReviewing(finding);
  }

  function closeReview() {
    setReviewing(null);
    setDecision("accepted");
    setCorrectedState("");
    setComment("");
    submitReview.reset();
    requestAnimationFrame(() => reviewTriggerRef.current?.focus());
  }

  useEffect(() => {
    if (!reviewing) return;
    requestAnimationFrame(() => decisionRef.current?.focus());
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        event.preventDefault();
        closeReview();
        return;
      }
      if (event.key !== "Tab") return;
      const dialog = reviewDialogRef.current;
      if (!dialog) return;
      const focusable = Array.from(
        dialog.querySelectorAll<HTMLElement>(
          'button:not([disabled]), select:not([disabled]), textarea:not([disabled]), input:not([disabled]), [tabindex]:not([tabindex="-1"])',
        ),
      );
      if (!focusable.length) return;
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [reviewing]);

  function onSubmitReview(event: FormEvent) {
    event.preventDefault();
    submitReview.mutate();
  }

  const data = evidenceQuery.data;
  const consentActive = data ? data.has_active_consent : hasActiveConsent;

  return (
    <section className="panel" aria-label="Interview answer evidence intelligence">
      <div className="panel-heading">
        <div>
          <p className="eyebrow">Question-linked transcript evidence</p>
          <h2>Answer Evidence Intelligence</h2>
        </div>
        <div className="dialog-actions evidence-actions">
          <select
            aria-label="Answer evidence provider"
            value={provider}
            onChange={(e) => setProvider(e.target.value as "deterministic" | "gemini")}
          >
            <option value="deterministic">Deterministic</option>
            <option value="gemini" disabled={!geminiAvailable}>
              Gemini (Answer evidence)
            </option>
          </select>
          <button
            type="button"
            className="primary-button compact"
            disabled={!consentActive || analyze.isPending}
            onClick={() => analyze.mutate()}
          >
            <Play size={15} />
            {analyze.isPending ? "Analyzing…" : "Analyze answer evidence"}
          </button>
        </div>
      </div>

      {!consentActive && (
        <div className="responsible-note" role="status">
          <ShieldAlert size={17} />
          <p>Active interview consent is required to analyze answer evidence.</p>
        </div>
      )}

      {analyze.isError && (
        <div className="form-error" role="alert">
          <AlertCircle size={16} />
          {analyze.error instanceof ApiError ? analyze.error.message : "Answer evidence analysis failed."}
        </div>
      )}

      {data?.disclaimer && (
        <div className="responsible-note">
          <Flag size={17} />
          <p>{data.disclaimer}</p>
        </div>
      )}

      {data?.run && (
        <p className="muted-copy">
          Run {data.run.engine_version} · provider {data.run.provider_name}
          {data.run.model_name ? ` (${data.run.model_name})` : ""}
          {data.run.latency_ms != null ? ` · ${data.run.latency_ms}ms` : ""}
        </p>
      )}

      {evidenceQuery.isLoading ? (
        <div className="skeleton-list" aria-busy="true" />
      ) : evidenceQuery.isError ? (
        <div className="form-error" role="alert">
          Unable to load answer evidence findings.
        </div>
      ) : !data?.findings?.length ? (
        <div className="empty-state">
          <h3>No answer evidence analyzed yet</h3>
          <p>Approve interview questions, link approved transcript segments, and run analysis.</p>
        </div>
      ) : (
        <div className="question-list">
          {data.findings.map((finding) => {
            const isRedacted = finding.redacted_at !== null;
            return (
              <article key={finding.id} className="panel">
                <header>
                  <div>
                    <span className="criterion-category">{finding.criterion_name}</span>
                    <h3>{finding.question_text}</h3>
                  </div>
                  <span className={`status ${finding.effective_state}`}>
                    {STATE_LABELS[finding.effective_state]}
                  </span>
                </header>
                <p>{finding.summary}</p>
                {!isRedacted && (
                  <div className="term-list">
                    {finding.matched_terms.map((t) => (
                      <span key={`m-${t}`}>Matched: {t}</span>
                    ))}
                    {finding.matched_related_terms.map((t) => (
                      <span key={`r-${t}`}>Related: {t}</span>
                    ))}
                    {finding.missing_terms.map((t) => (
                      <span key={`x-${t}`}>Not evidenced: {t}</span>
                    ))}
                  </div>
                )}
                {finding.segments.length > 0 && (
                  <div className="evidence-stack">
                    {finding.segments.map((seg) => (
                      <blockquote key={seg.segment_id}>
                        <p>“{seg.text}”</p>
                        <footer>
                          [{seg.start_seconds.toFixed(1)}s – {seg.end_seconds.toFixed(1)}s]
                        </footer>
                      </blockquote>
                    ))}
                  </div>
                )}
                {finding.reviews.length > 0 && (
                  <div className="review-history">
                    <strong>Reviewer decisions</strong>
                    {finding.reviews.map((rev) => (
                      <p key={rev.id}>
                        <CheckCircle2 size={14} /> [{rev.decision}
                        {rev.corrected_state ? ` → ${STATE_LABELS[rev.corrected_state]}` : ""}]{" "}
                        {rev.comment} <span>Reviewer {rev.reviewer_id}</span>
                      </p>
                    ))}
                  </div>
                )}
                {!isRedacted && (
                  <button
                    type="button"
                    className="review-button"
                    onClick={(event: MouseEvent<HTMLButtonElement>) =>
                      openReview(finding, event.currentTarget)
                    }
                  >
                    <ExternalLink size={14} /> Review finding
                  </button>
                )}
              </article>
            );
          })}
        </div>
      )}

      {reviewing && (
        <div className="dialog-backdrop" role="presentation">
          <form
            ref={reviewDialogRef}
            className="dialog"
            role="dialog"
            aria-modal="true"
            aria-labelledby="ae-review-title"
            onSubmit={onSubmitReview}
          >
            <p className="eyebrow">Append-only answer evidence review</p>
            <h2 id="ae-review-title">Review {reviewing.criterion_name}</h2>
            <label>
              Decision
              <select
                ref={decisionRef}
                value={decision}
                onChange={(e) => setDecision(e.target.value as AnswerReviewDecision)}
              >
                <option value="accepted">Accept</option>
                <option value="rejected">Reject</option>
                <option value="corrected">Correct</option>
              </select>
            </label>
            {decision === "corrected" && (
              <label>
                Corrected state
                <select
                  value={correctedState}
                  onChange={(e) => setCorrectedState(e.target.value as AnswerFindingState | "")}
                >
                  <option value="">Select state</option>
                  <option value="direct_evidence">Direct evidence</option>
                  <option value="related_evidence">Related evidence</option>
                  <option value="requires_human_verification">Requires human verification</option>
                  <option value="not_evidenced">Not evidenced</option>
                </select>
              </label>
            )}
            <label>
              Review comment
              <textarea
                required
                minLength={2}
                rows={4}
                value={comment}
                onChange={(e) => setComment(e.target.value)}
              />
            </label>
            {submitReview.isError && (
              <div className="form-error" role="alert">
                {submitReview.error instanceof ApiError
                  ? submitReview.error.message
                  : "Unable to record review."}
              </div>
            )}
            <div className="dialog-actions">
              <button type="button" className="secondary-button" onClick={closeReview}>
                Cancel
              </button>
              <button className="primary-button" disabled={submitReview.isPending}>
                Record decision
              </button>
            </div>
          </form>
        </div>
      )}
    </section>
  );
}
