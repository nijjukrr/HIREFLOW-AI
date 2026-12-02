import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { GitCompareArrows, Play, ShieldCheck } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, type CandidateSummary, type Comparison, type Evaluation, type EvaluationSummary, type Job } from "../lib/api";
import { EvidenceStateBadge } from "../components/EvidenceStateBadge";

export function EvaluationsPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [jobId, setJobId] = useState("");
  const [candidateId, setCandidateId] = useState("");
  const [selected, setSelected] = useState<string[]>([]);
  const [comparison, setComparison] = useState<Comparison | null>(null);
  const jobs = useQuery({ queryKey: ["jobs"], queryFn: () => api<Job[]>("/jobs") });
  const candidates = useQuery({ queryKey: ["candidates"], queryFn: () => api<CandidateSummary[]>("/candidates") });
  const evaluations = useQuery({ queryKey: ["evaluations"], queryFn: () => api<EvaluationSummary[]>("/evaluations") });
  const run = useMutation({
    mutationFn: () => api<Evaluation>("/evaluations", { method: "POST", body: JSON.stringify({ job_id: jobId, candidate_id: candidateId }) }),
    onSuccess: async (result) => {
      await queryClient.invalidateQueries({ queryKey: ["evaluations"] });
      navigate(`/evaluations/${result.id}`);
    },
  });
  const compare = useMutation({
    mutationFn: () => api<Comparison>("/evaluations/compare", { method: "POST", body: JSON.stringify({ job_id: jobId, candidate_ids: selected }) }),
    onSuccess: setComparison,
  });
  const jobCandidates = Array.from(
    new Map(
      (evaluations.data?.filter((item) => item.job_id === jobId) ?? []).map((item) => [
        item.candidate_id,
        item,
      ]),
    ).values(),
  );
  function toggle(candidate: string) { setSelected((current) => current.includes(candidate) ? current.filter((id) => id !== candidate) : [...current, candidate]); }

  return <div className="page evaluations-page">
    <div className="page-heading"><div><p className="eyebrow">Evidence evaluation</p><h1>Candidate evidence workspace</h1><p>Evaluate explicit resume evidence against versioned job criteria. Results support review; they do not make hiring decisions.</p></div></div>
    <section className="panel evaluation-runner"><div><ShieldCheck size={23} /><div><h2>Run an evaluation</h2><p>Choose a job and a processed candidate profile.</p></div></div><select aria-label="Job" value={jobId} onChange={(e) => { setJobId(e.target.value); setSelected([]); setComparison(null); }}><option value="">Select job</option>{jobs.data?.map((job) => <option key={job.id} value={job.id}>{job.title}</option>)}</select><select aria-label="Candidate" value={candidateId} onChange={(e) => setCandidateId(e.target.value)}><option value="">Select candidate</option>{candidates.data?.filter((candidate) => candidate.status === "completed").map((candidate) => <option key={candidate.id} value={candidate.id}>{candidate.display_name}</option>)}</select><button className="primary-button compact" disabled={!jobId || !candidateId || run.isPending} onClick={() => run.mutate()}><Play size={15} />Evaluate</button>{run.isError && <div className="form-error" role="alert">{run.error.message}</div>}</section>
    <div className="evaluation-layout"><section className="panel"><div className="panel-heading"><div><p className="eyebrow">History</p><h2>Completed evaluations</h2></div></div><div className="evaluation-list">{evaluations.data?.map((item) => <Link key={item.id} to={`/evaluations/${item.id}`}><div><strong>{item.candidate_name}</strong><span>Criteria v{item.criteria_version} · {Math.round(item.evidence_coverage * 100)}% evidence coverage</span></div><strong>{item.total_score == null ? "No scored evidence" : `${item.total_score}%`}</strong></Link>)}{!evaluations.isLoading && !evaluations.data?.length && <p className="muted-copy">No evaluations have been run.</p>}</div></section>
      <section className="panel compare-panel"><p className="eyebrow">Side-by-side</p><h2>Compare evidence</h2><p>Select one job above, then choose two or more evaluated candidates. Comparison never produces a rank.</p><div className="compare-options">{jobCandidates.map((item) => <label key={item.candidate_id}><input type="checkbox" checked={selected.includes(item.candidate_id)} onChange={() => toggle(item.candidate_id)} />{item.candidate_name}</label>)}</div>{compare.isError && <div className="form-error" role="alert">{compare.error.message}</div>}<button className="secondary-button" disabled={selected.length < 2 || compare.isPending} onClick={() => compare.mutate()}><GitCompareArrows size={16} />Compare selected</button></section></div>
    {comparison && <section className="panel comparison-results"><h2>{comparison.job_title}: evidence comparison</h2><p className="comparison-disclaimer">{comparison.disclaimer}</p><div className="comparison-table">{comparison.criteria.map((row) => <article key={row.criterion_id}><h3>{row.criterion_name}<span>{row.weight}% weight</span></h3>{row.candidates.map((candidate) => <div key={candidate.candidate_id}><strong>{candidate.candidate_name}</strong><EvidenceStateBadge state={candidate.state} /><p>{candidate.explanation}</p></div>)}</article>)}</div></section>}
  </div>;
}
