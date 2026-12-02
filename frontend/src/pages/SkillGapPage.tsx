import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, ExternalLink, Flag, Play, RefreshCw, ShieldCheck } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { useSearchParams } from "react-router-dom";
import { EvidenceStateBadge } from "../components/EvidenceStateBadge";
import {
  ApiError,
  api,
  type CandidateSummary,
  type Evaluation,
  type EvidenceState,
  type Job,
  type SkillGapItem,
  type SkillGapReport,
} from "../lib/api";

const GROUP_LABELS: Array<{ key: keyof SkillGapReport["groups"]; title: string; subtitle: string }> = [
  { key: "not_evidenced", title: "Not evidenced", subtitle: "No supporting resume evidence found (does not prove absence)." },
  { key: "requires_human_verification", title: "Requires human verification", subtitle: "Ambiguous, conflicting, or semantic-only evidence." },
  { key: "partially_demonstrated", title: "Partially demonstrated", subtitle: "Related or incomplete evidence found." },
  { key: "demonstrated", title: "Demonstrated", subtitle: "Sufficient explicit supporting evidence found." },
];

export function SkillGapPage() {
  const [params, setParams] = useSearchParams();
  const queryClient = useQueryClient();
  const jobId = params.get("jobId") ?? "";
  const candidateId = params.get("candidateId") ?? "";
  const [reviewing, setReviewing] = useState<SkillGapItem | null>(null);
  const [comment, setComment] = useState("");
  const [state, setState] = useState<EvidenceState | "">("");

  const jobs = useQuery({ queryKey: ["jobs"], queryFn: () => api<Job[]>("/jobs") });
  const candidates = useQuery({ queryKey: ["candidates"], queryFn: () => api<CandidateSummary[]>("/candidates") });
  const reportQuery = useQuery({
    queryKey: ["skill-gaps", jobId, candidateId],
    queryFn: () => api<SkillGapReport>(`/skill-gaps?job_id=${encodeURIComponent(jobId)}&candidate_id=${encodeURIComponent(candidateId)}`),
    enabled: Boolean(jobId && candidateId),
    retry: false,
  });

  const runAnalysis = useMutation({
    mutationFn: () =>
      api<Evaluation>("/evaluations", {
        method: "POST",
        body: JSON.stringify({ job_id: jobId, candidate_id: candidateId }),
      }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["skill-gaps", jobId, candidateId] });
      await queryClient.invalidateQueries({ queryKey: ["evaluations"] });
    },
  });

  const review = useMutation({
    mutationFn: () =>
      api(`/evaluations/${reportQuery.data?.evaluation_id}/assessments/${reviewing?.assessment_id}/reviews`, {
        method: "POST",
        body: JSON.stringify({
          corrected_state: state || null,
          marked_for_verification: state === "requires_human_verification",
          comment,
        }),
      }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["skill-gaps", jobId, candidateId] });
      closeReview();
    },
  });

  function openReview(item: SkillGapItem) {
    setComment("");
    setState("");
    review.reset();
    setReviewing(item);
  }

  function closeReview() {
    setReviewing(null);
    setComment("");
    setState("");
    review.reset();
  }

  useEffect(() => {
    if (!reviewing) return;
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") closeReview();
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [reviewing]);

  function updateSelection(nextJobId: string, nextCandidateId: string) {
    const next: Record<string, string> = {};
    if (nextJobId) next.jobId = nextJobId;
    if (nextCandidateId) next.candidateId = nextCandidateId;
    setParams(next);
  }

  function submitReview(event: FormEvent) {
    event.preventDefault();
    review.mutate();
  }

  const report = reportQuery.data;
  const notEvaluated = reportQuery.isError && reportQuery.error instanceof ApiError && reportQuery.error.status === 404;

  return (
    <div className="page skill-gap-page">
      <div className="page-heading">
        <div>
          <p className="eyebrow">Skill gap intelligence</p>
          <h1>Requirement &amp; evidence gap analysis</h1>
          <p>Compare extracted resume evidence against versioned job requirements.</p>
        </div>
      </div>

      <section className="panel evaluation-runner">
        <div>
          <ShieldCheck size={23} />
          <div>
            <h2>Select job &amp; candidate</h2>
            <p>Choose a role and a processed candidate profile.</p>
          </div>
        </div>
        <select aria-label="Job" value={jobId} onChange={(e) => updateSelection(e.target.value, candidateId)}>
          <option value="">Select job</option>
          {jobs.data?.map((job) => (
            <option key={job.id} value={job.id}>{job.title}</option>
          ))}
        </select>
        <select aria-label="Candidate" value={candidateId} onChange={(e) => updateSelection(jobId, e.target.value)}>
          <option value="">Select candidate</option>
          {candidates.data
            ?.filter((c) => c.status === "completed")
            .map((c) => (
              <option key={c.id} value={c.id}>{c.display_name}</option>
            ))}
        </select>
        <button
          type="button"
          className="primary-button compact"
          disabled={!jobId || !candidateId || runAnalysis.isPending}
          onClick={() => runAnalysis.mutate()}
        >
          <Play size={15} />
          {runAnalysis.isPending ? "Analyzing…" : "Run analysis"}
        </button>
      </section>

      {runAnalysis.isError && (
        <div className="form-error" role="alert">
          {runAnalysis.error instanceof ApiError ? runAnalysis.error.message : "Unable to run skill gap analysis."}
        </div>
      )}

      {!jobId || !candidateId ? (
        <div className="panel empty-state">
          <h2>Select a job and candidate</h2>
          <p>Pick a job and a completed candidate above to inspect requirement-by-requirement evidence gaps.</p>
        </div>
      ) : reportQuery.isLoading ? (
        <div className="skeleton-list large" aria-busy="true" />
      ) : notEvaluated ? (
        <div className="panel empty-state">
          <h2>No evaluation yet</h2>
          <p>Run an evidence evaluation to generate the skill gap report for this job and candidate.</p>
          <button type="button" className="primary-button" disabled={runAnalysis.isPending} onClick={() => runAnalysis.mutate()}>
            {runAnalysis.isPending ? "Analyzing…" : "Run skill gap analysis"}
          </button>
        </div>
      ) : reportQuery.isError || !report ? (
        <div className="panel form-error" role="alert">
          <span>{reportQuery.error instanceof ApiError ? reportQuery.error.message : "Unable to load skill gap report."}</span>
          <button type="button" className="secondary-button" onClick={() => void reportQuery.refetch()}>Retry</button>
        </div>
      ) : (
        <>
          {report.is_stale && (
            <div className="panel processing-error" role="status">
              <AlertTriangle size={19} />
              <div>
                <strong>Evaluation is stale</strong>
                <p>{report.stale_reason ?? "Criteria or resume version changed since this evaluation."}</p>
              </div>
              <button type="button" className="secondary-button" disabled={runAnalysis.isPending} onClick={() => runAnalysis.mutate()}>
                <RefreshCw size={14} /> Refresh analysis
              </button>
            </div>
          )}

          <div className="responsible-note">
            <Flag size={18} />
            <p><strong>Decision support only.</strong> {report.disclaimer}</p>
          </div>

          <section className="metric-grid" aria-label="Skill gap summary">
            <article><span>Demonstrated</span><strong>{report.summary.demonstrated}</strong><small>of {report.summary.total_requirements}</small></article>
            <article><span>Partially demonstrated</span><strong>{report.summary.partially_demonstrated}</strong><small>related / partial</small></article>
            <article><span>Requires verification</span><strong>{report.summary.requires_human_verification}</strong><small>human review needed</small></article>
            <article><span>Not evidenced</span><strong>{report.summary.not_evidenced}</strong><small>{report.summary.required_gaps_count} required gaps</small></article>
          </section>

          {GROUP_LABELS.map(({ key, title, subtitle }) => {
            const items = report.groups[key];
            if (!items.length) return null;
            return (
              <section key={key} className="panel" aria-label={title}>
                <div className="panel-heading">
                  <div>
                    <h2>{title} ({items.length})</h2>
                    <p>{subtitle}</p>
                  </div>
                </div>
                <div className="assessment-list">
                  {items.map((item) => (
                    <article className="panel" key={item.assessment_id}>
                      <header>
                        <div>
                          <span className="criterion-category">{item.category}</span>
                          {item.is_required && <span className="required-chip">Required</span>}
                          <h3>{item.criterion_name}</h3>
                        </div>
                        <EvidenceStateBadge state={item.effective_state} />
                      </header>
                      <p>{item.explanation}</p>
                      <div className="term-list">
                        {item.matched_terms.map((t) => <span key={`m-${t}`}>Matched: {t}</span>)}
                        {item.matched_related_terms.map((t) => <span key={`r-${t}`}>Related: {t}</span>)}
                        {item.missing_terms.map((t) => <span key={`x-${t}`}>Not evidenced: {t}</span>)}
                      </div>
                      <details>
                        <summary>Evidence ({item.evidence.length})</summary>
                        <div className="evidence-stack">
                          {item.evidence.map((ev) => (
                            <blockquote key={ev.id}>
                              <p>“{ev.snippet}”</p>
                              <footer>Page {ev.page_number} · {ev.field_path} · offsets {ev.start_offset}–{ev.end_offset}</footer>
                            </blockquote>
                          ))}
                          {!item.evidence.length && <div className="not-evidenced">No supporting resume span was retrieved.</div>}
                        </div>
                      </details>
                      {item.reviews.length > 0 && (
                        <div className="review-history">
                          <strong>Recruiter review history</strong>
                          {item.reviews.map((entry) => (
                            <p key={entry.id}>
                              {entry.corrected_state ? `[${entry.corrected_state.replaceAll("_", " ")}] ` : ""}
                              {entry.comment} <span>Reviewer {entry.reviewer_id}</span>
                            </p>
                          ))}
                        </div>
                      )}
                      <button type="button" className="review-button" onClick={() => openReview(item)}>
                        <ExternalLink size={14} />Review or correct
                      </button>
                    </article>
                  ))}
                </div>
              </section>
            );
          })}
        </>
      )}

      {reviewing && (
        <div className="dialog-backdrop" role="presentation">
          <form className="dialog" role="dialog" aria-modal="true" aria-labelledby="sg-review-title" onSubmit={submitReview}>
            <p className="eyebrow">Append-only audit review</p>
            <h2 id="sg-review-title">Review {reviewing.criterion_name}</h2>
            <label>
              Corrected state
              <select value={state} onChange={(e) => setState(e.target.value as EvidenceState | "")}>
                <option value="">Keep current state</option>
                <option value="demonstrated">Demonstrated</option>
                <option value="partially_demonstrated">Partially demonstrated</option>
                <option value="not_evidenced">Not evidenced</option>
                <option value="requires_human_verification">Requires human verification</option>
              </select>
            </label>
            <label>
              Review comment
              <textarea required minLength={2} rows={4} value={comment} onChange={(e) => setComment(e.target.value)} />
            </label>
            {review.isError && <div className="form-error" role="alert">{review.error.message}</div>}
            <div className="dialog-actions">
              <button type="button" className="secondary-button" onClick={closeReview}>Cancel</button>
              <button className="primary-button" disabled={review.isPending}>Record review</button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
