import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CalendarClock, MessageSquareText, Plus, ShieldCheck, UserRound, X } from "lucide-react";
import { FormEvent, useState } from "react";
import { Link } from "react-router-dom";
import { ApiError, api, type CandidateSummary, type CriteriaConfiguration, type InterviewDetail, type InterviewSummary, type Job } from "../lib/api";

function statusLabel(status: InterviewSummary["status"]) {
  return status.replaceAll("_", " ");
}

export function InterviewsPage() {
  const queryClient = useQueryClient();
  const [creating, setCreating] = useState(false);
  const [jobId, setJobId] = useState("");
  const [candidateId, setCandidateId] = useState("");
  const [stage, setStage] = useState("Technical screen");
  const [interviewType, setInterviewType] = useState("technical");
  const [difficulty, setDifficulty] = useState("standard");
  const [competencyIds, setCompetencyIds] = useState<string[]>([]);
  const [maxFollowUps, setMaxFollowUps] = useState("3");
  const [scheduledAt, setScheduledAt] = useState("");
  const [duration, setDuration] = useState("45");
  const [success, setSuccess] = useState("");
  const interviews = useQuery({ queryKey: ["interviews"], queryFn: () => api<InterviewSummary[]>("/interviews") });
  const jobs = useQuery({ queryKey: ["jobs"], queryFn: () => api<Job[]>("/jobs") });
  const candidates = useQuery({ queryKey: ["candidates"], queryFn: () => api<CandidateSummary[]>("/candidates") });
  const criteria = useQuery({ queryKey: ["criteria", jobId], queryFn: () => api<CriteriaConfiguration | null>(`/jobs/${jobId}/criteria`), enabled: Boolean(jobId) });
  const create = useMutation({
    mutationFn: () => api<InterviewDetail>("/interviews", {
      method: "POST",
      body: JSON.stringify({
        job_id: jobId,
        candidate_id: candidateId,
        stage,
        interview_type: interviewType,
        difficulty,
        competency_ids: competencyIds,
        max_follow_up_questions: Number(maxFollowUps),
        scheduled_at: scheduledAt ? new Date(scheduledAt).toISOString() : null,
        timezone: Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC",
        duration_minutes: Number(duration),
        notes: "Interview preparation created in HireFlow.",
        interviewer_ids: [],
      }),
    }),
    onSuccess: async (session) => {
      await queryClient.invalidateQueries({ queryKey: ["interviews"] });
      setCreating(false);
      setSuccess(`Created ${session.stage} for ${session.candidate_name}.`);
      setJobId(""); setCandidateId(""); setScheduledAt(""); setCompetencyIds([]);
    },
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    create.mutate();
  }

  return <div className="page interviews-page">
    <div className="page-heading"><div><p className="eyebrow">Interview Intelligence</p><h1>Interview preparation</h1><p>Plan job-relevant interviews from criteria, resume evidence, and verified skill gaps.</p></div><button className="primary-button compact" onClick={() => { setSuccess(""); setCreating(true); }}><Plus size={16} />Create session</button></div>
    <div className="responsible-note"><ShieldCheck size={18} /><p><strong>Human-led interviews.</strong> Questions support recruiter preparation and never produce automatic rejection or personality assessments.</p></div>
    {success && <div className="panel success-message" role="status">{success}</div>}
    {interviews.isError ? <div className="form-error" role="alert"><span>{interviews.error instanceof ApiError ? interviews.error.message : "Unable to load interviews."}</span><button className="secondary-button" onClick={() => void interviews.refetch()}>Retry</button></div> : interviews.isLoading ? <div className="skeleton-list large" aria-busy="true" /> : interviews.data?.length ? <div className="interview-cards">{interviews.data.map((session) => <Link to={`/interviews/${session.id}`} key={session.id} className="panel interview-card"><header><div className="candidate-avatar small"><MessageSquareText size={18} /></div><span className={`status interview-${session.status}`}>{statusLabel(session.status)}</span></header><h2>{session.candidate_name}</h2><p>{session.job_title}</p><div className="interview-meta"><span><UserRound size={13} />{session.stage}</span><span><CalendarClock size={13} />{session.scheduled_at ? new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(new Date(session.scheduled_at)) : "Not scheduled"}</span></div><footer><span>Criteria v{session.configuration_version} · Resume v{session.resume_version_number}</span><strong>{session.approved_question_count}/{session.question_count} approved</strong></footer></Link>)}</div> : <div className="panel empty-state large"><MessageSquareText size={34} /><h2>No interview sessions yet</h2><p>Create a session to prepare deterministic, evidence-linked questions for a candidate and job.</p><button onClick={() => setCreating(true)}>Create your first session</button></div>}
    {creating && <div className="dialog-backdrop" role="presentation"><form className="dialog" role="dialog" aria-modal="true" aria-labelledby="create-interview-title" onSubmit={submit}><button type="button" className="dialog-close" aria-label="Close" onClick={() => setCreating(false)}><X size={19} /></button><p className="eyebrow">New interview</p><h2 id="create-interview-title">Create preparation session</h2><p>The current criteria and resume versions will be preserved as immutable preparation inputs.</p><label>Job<select required aria-label="Job" value={jobId} onChange={(e) => { setJobId(e.target.value); setCompetencyIds([]); }}><option value="">Select job</option>{jobs.data?.map((job) => <option key={job.id} value={job.id}>{job.title}</option>)}</select></label><label>Candidate<select required aria-label="Candidate" value={candidateId} onChange={(e) => setCandidateId(e.target.value)}><option value="">Select candidate</option>{candidates.data?.filter((candidate) => candidate.status === "completed").map((candidate) => <option key={candidate.id} value={candidate.id}>{candidate.display_name}</option>)}</select></label><label>Interview stage<input required minLength={2} value={stage} onChange={(e) => setStage(e.target.value)} /></label><label>Interview type<select aria-label="Interview type" value={interviewType} onChange={(e) => setInterviewType(e.target.value)}><option value="technical">Technical</option><option value="behavioral">Behavioral</option><option value="competency">Competency-based</option><option value="mixed">Mixed</option></select></label><label>Difficulty<select aria-label="Difficulty" value={difficulty} onChange={(e) => setDifficulty(e.target.value)}><option value="foundational">Foundational</option><option value="standard">Standard</option><option value="advanced">Advanced</option></select></label>{jobId && <fieldset className="competency-selector"><legend>Competencies</legend><p>Select none to include every job criterion.</p>{criteria.isLoading ? <span>Loading criteria…</span> : criteria.data?.criteria.map((criterion) => <label key={criterion.id}><input type="checkbox" checked={competencyIds.includes(criterion.id)} onChange={() => setCompetencyIds((current) => current.includes(criterion.id) ? current.filter((id) => id !== criterion.id) : [...current, criterion.id])} />{criterion.name}</label>)}</fieldset>}<label>Maximum follow-up questions<input aria-label="Maximum follow-up questions" type="number" min="0" max="10" value={maxFollowUps} onChange={(e) => setMaxFollowUps(e.target.value)} /></label><label>Scheduled date and time<input type="datetime-local" value={scheduledAt} onChange={(e) => setScheduledAt(e.target.value)} /></label><label>Duration in minutes<input type="number" min="5" max="480" value={duration} onChange={(e) => setDuration(e.target.value)} /></label>{create.isError && <div className="form-error" role="alert">{create.error.message}</div>}<div className="dialog-actions"><button type="button" className="secondary-button" onClick={() => setCreating(false)}>Cancel</button><button className="primary-button" disabled={create.isPending || !jobId || !candidateId}>{create.isPending ? "Creating…" : "Create session"}</button></div></form></div>}
  </div>;
}
