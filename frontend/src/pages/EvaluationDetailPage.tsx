import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, ExternalLink, Flag } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { EvidenceStateBadge } from "../components/EvidenceStateBadge";
import { api, type Assessment, type Evaluation, type EvidenceState } from "../lib/api";

export function EvaluationDetailPage() {
  const { evaluationId = "" } = useParams();
  const queryClient = useQueryClient();
  const [reviewing, setReviewing] = useState<Assessment | null>(null);
  const [comment, setComment] = useState("");
  const [state, setState] = useState<EvidenceState | "">("");
  const evaluation = useQuery({ queryKey: ["evaluation", evaluationId], queryFn: () => api<Evaluation>(`/evaluations/${evaluationId}`) });
  const review = useMutation({
    mutationFn: () => api(`/evaluations/${evaluationId}/assessments/${reviewing?.id}/reviews`, { method: "POST", body: JSON.stringify({ corrected_state: state || null, marked_for_verification: state === "requires_human_verification", comment }) }),
    onSuccess: async () => { await queryClient.invalidateQueries({ queryKey: ["evaluation", evaluationId] }); closeReview(); },
  });

  function openReview(item: Assessment) {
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
      if (event.key === "Escape") {
        closeReview();
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [reviewing]);

  function submit(event: FormEvent) { event.preventDefault(); review.mutate(); }
  if (evaluation.isLoading) return <div className="page"><div className="skeleton-list large" /></div>;
  if (!evaluation.data) return <div className="page"><div className="form-error">Evaluation unavailable.</div></div>;
  const data = evaluation.data;
  return <div className="page evaluation-detail">
    <div className="detail-nav"><Link to="/evaluations"><ArrowLeft size={16} />Back to evaluations</Link></div>
    <div className="page-heading"><div><p className="eyebrow">{data.job_title} · criteria v{data.criteria_version}</p><h1>{data.candidate_name}</h1><p>Engine {data.engine_version} · evidence snapshot is tied to the evaluated resume version.</p></div><div className="score-card"><strong>{data.total_score == null ? "—" : `${data.total_score}%`}</strong><span>score over evidenced criteria</span><small>{Math.round(data.evidence_coverage * 100)}% evidence coverage</small></div></div>
    <div className="responsible-note"><Flag size={18} /><p><strong>Decision support only.</strong> Not evidenced means the resume did not support the criterion; it does not prove the candidate lacks that capability.</p></div>
    <div className="assessment-list">{data.assessments.map((item) => <article className="panel" key={item.id}><header><div><span className="criterion-category">{item.category}</span>{item.is_required && <span className="required-chip">Required</span>}<h2>{item.criterion_name}</h2></div><EvidenceStateBadge state={item.effective_state} /></header><p>{item.explanation}</p><div className="assessment-meta"><span>{item.normalized_weight.toFixed(1)}% normalized weight</span><span>{Math.round((1 - item.uncertainty) * 100)}% evidence confidence</span><span>{item.match_method.replaceAll("_", " ")}</span></div><div className="evidence-stack">{item.evidence.map((evidence) => <blockquote key={evidence.id}><p>“{evidence.snippet}”</p><footer>Page {evidence.page_number} · {evidence.field_path} · offsets {evidence.start_offset}–{evidence.end_offset}{evidence.similarity != null && ` · ${(evidence.similarity * 100).toFixed(0)}% retrieval similarity`}</footer></blockquote>)}{!item.evidence.length && <div className="not-evidenced">No supporting resume span was retrieved for this criterion.</div>}</div>{item.reviews.length > 0 && <div className="review-history"><strong>Recruiter review history</strong>{item.reviews.map((entry) => <p key={entry.id}>{entry.corrected_state ? `[${entry.corrected_state.replaceAll("_", " ")}] ` : ""}{entry.comment} <span>Reviewer {entry.reviewer_id} · {new Date(entry.created_at).toLocaleString()}</span></p>)}</div>}<button className="review-button" onClick={() => openReview(item)}><ExternalLink size={14} />Review or correct</button></article>)}</div>
    {reviewing && <div className="dialog-backdrop" role="presentation"><form className="dialog" role="dialog" aria-modal="true" aria-labelledby="review-dialog-title" onSubmit={submit}><p className="eyebrow">Append-only audit review</p><h2 id="review-dialog-title">Review {reviewing.criterion_name}</h2><p>The original engine result remains preserved. Your correction becomes the effective state and is recorded with your identity and timestamp.</p><label>Corrected state<select value={state} onChange={(e) => setState(e.target.value as EvidenceState | "")}><option value="">Keep current state</option><option value="demonstrated">Demonstrated</option><option value="partially_demonstrated">Partially demonstrated</option><option value="not_evidenced">Not evidenced</option><option value="requires_human_verification">Requires human verification</option></select></label><label>Review comment<textarea required minLength={2} rows={4} value={comment} onChange={(e) => setComment(e.target.value)} /></label>{review.isError && <div className="form-error" role="alert">{review.error.message}</div>}<div className="dialog-actions"><button type="button" className="secondary-button" onClick={closeReview}>Cancel</button><button className="primary-button" disabled={review.isPending}>Record review</button></div></form></div>}
  </div>;
}
