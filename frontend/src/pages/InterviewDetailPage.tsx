import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertCircle,
  ArrowLeft,
  Check,
  Clock3,
  FileCheck2,
  History,
  Pencil,
  Play,
  ShieldCheck,
  UserRound,
  X,
} from "lucide-react";
import { FormEvent, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  ApiError,
  api,
  type InterviewDetail,
  type InterviewQuestion,
  type QuestionProviderAvailability,
} from "../lib/api";
import { EvidenceStateBadge } from "../components/EvidenceStateBadge";
import { InterviewAnswerEvidenceSection } from "../components/InterviewAnswerEvidenceSection";
import { InterviewSummarySection } from "../components/InterviewSummarySection";
import { InterviewTranscriptSection } from "../components/InterviewTranscriptSection";
import { InterviewInvitationSection } from "../components/InterviewInvitationSection";

export function InterviewDetailPage() {
  const { sessionId = "" } = useParams();
  const queryClient = useQueryClient();
  const [editing, setEditing] = useState<InterviewQuestion | null>(null);
  const [questionText, setQuestionText] = useState("");
  const [changeNote, setChangeNote] = useState("");
  const [consentOpen, setConsentOpen] = useState(false);
  const [noticeVersion, setNoticeVersion] = useState("phase-a-v1");
  const [confirmationMethod, setConfirmationMethod] = useState(
    "documented verbal consent",
  );
  const [provider, setProvider] = useState<"deterministic" | "gemini">(
    "deterministic",
  );
  const [focus, setFocus] = useState("");
  const [fallback, setFallback] = useState(false);
  const detail = useQuery({
    queryKey: ["interview", sessionId],
    queryFn: () => api<InterviewDetail>(`/interviews/${sessionId}`),
    enabled: Boolean(sessionId),
  });
  const providers = useQuery({
    queryKey: ["interview-providers"],
    queryFn: () => api<QuestionProviderAvailability>("/interviews/providers"),
  });
  const refresh = () =>
    queryClient.invalidateQueries({ queryKey: ["interview", sessionId] });
  const generate = useMutation({
    mutationFn: () =>
      api(`/interviews/${sessionId}/questions/generate`, {
        method: "POST",
        body: JSON.stringify({
          provider,
          focus: focus || null,
          fallback_to_deterministic: fallback,
        }),
      }),
    onSuccess: refresh,
  });
  const revise = useMutation({
    mutationFn: ({
      question,
      text,
      status,
    }: {
      question: InterviewQuestion;
      text?: string;
      status?: "approved";
    }) =>
      api(`/interviews/${sessionId}/questions/${question.id}`, {
        method: "PATCH",
        body: JSON.stringify({
          question_text: text,
          status,
          change_note:
            changeNote || (status ? "Recruiter approval" : "Recruiter edit"),
        }),
      }),
    onSuccess: async () => {
      await refresh();
      setEditing(null);
      setQuestionText("");
      setChangeNote("");
    },
  });
  const consent = useMutation({
    mutationFn: () =>
      api(`/interviews/${sessionId}/consents`, {
        method: "POST",
        body: JSON.stringify({
          notice_version: noticeVersion,
          confirmation_method: confirmationMethod,
        }),
      }),
    onSuccess: async () => {
      await refresh();
      setConsentOpen(false);
    },
  });
  const revoke = useMutation({
    mutationFn: (consentId: string) =>
      api(`/interviews/${sessionId}/consents/${consentId}/revoke`, {
        method: "POST",
        body: JSON.stringify({
          reason: "Consent revoked by recruiter after candidate request",
        }),
      }),
    onSuccess: refresh,
  });
  const markReady = useMutation({
    mutationFn: () =>
      api(`/interviews/${sessionId}`, {
        method: "PATCH",
        body: JSON.stringify({ status: "ready" }),
      }),
    onSuccess: refresh,
  });

  function openEditor(question: InterviewQuestion) {
    setEditing(question);
    setQuestionText(question.current_revision.question_text);
    setChangeNote("");
  }
  function submitEdit(event: FormEvent) {
    event.preventDefault();
    if (editing) revise.mutate({ question: editing, text: questionText });
  }

  if (detail.isLoading)
    return (
      <div className="page">
        <div className="skeleton-list large" aria-busy="true" />
      </div>
    );
  if (detail.isError || !detail.data)
    return (
      <div className="page">
        <div className="panel empty-state large">
          <AlertCircle size={30} />
          <h2>Interview unavailable</h2>
          <p>
            {detail.error instanceof ApiError
              ? detail.error.message
              : "The session could not be loaded."}
          </p>
          <button onClick={() => void detail.refetch()}>Retry</button>
        </div>
      </div>
    );
  const session = detail.data;
  const activeConsent = session.consents.find(
    (item) => item.decision === "accepted" && !item.revoked_at,
  );
  const allApproved =
    session.questions.length > 0 &&
    session.questions.every(
      (item) => item.current_revision.status === "approved",
    );

  return (
    <div className="page interview-detail-page">
      <div className="detail-nav">
        <Link to="/interviews">
          <ArrowLeft size={16} />
          All interviews
        </Link>
        <span className={`status interview-${session.status}`}>
          {session.status}
        </span>
      </div>
      <div className="page-heading">
        <div>
          <p className="eyebrow">{session.stage}</p>
          <h1>{session.candidate_name}</h1>
          <p>
            {session.job_title} · Criteria v{session.configuration_version} ·
            Resume v{session.resume_version_number}
          </p>
        </div>
        <button
          className="primary-button compact"
          disabled={
            !allApproved ||
            !activeConsent ||
            markReady.isPending ||
            session.status === "ready"
          }
          onClick={() => markReady.mutate()}
        >
          <Check size={16} />
          {session.status === "ready" ? "Ready" : "Mark ready"}
        </button>
      </div>
      <div className="responsible-note">
        <ShieldCheck size={18} />
        <p>
          <strong>Preparation support only.</strong> Missing resume evidence is
          a clarification target, never proof that the candidate lacks a
          capability.
        </p>
      </div>
      {(generate.isError || markReady.isError) && (
        <div className="form-error" role="alert">
          {(generate.error ?? markReady.error)?.message}
        </div>
      )}
      <section className="interview-overview-grid">
        <article className="panel">
          <div className="section-title">
            <Clock3 size={17} />
            <h2>Session</h2>
          </div>
          <dl>
            <div>
              <dt>Status</dt>
              <dd>{session.status}</dd>
            </div>
            <div>
              <dt>Schedule</dt>
              <dd>
                {session.scheduled_at
                  ? new Date(session.scheduled_at).toLocaleString()
                  : "Not scheduled"}
              </dd>
            </div>
            <div>
              <dt>Duration</dt>
              <dd>
                {session.duration_minutes
                  ? `${session.duration_minutes} minutes`
                  : "Not set"}
              </dd>
            </div>
            <div>
              <dt>Timezone</dt>
              <dd>{session.timezone}</dd>
            </div>
          </dl>
        </article>
        <article className="panel">
          <div className="section-title">
            <UserRound size={17} />
            <h2>Interviewers</h2>
          </div>
          {session.interviewers.map((item) => (
            <div className="interviewer-row" key={item.id}>
              <strong>{item.full_name}</strong>
              <span>{item.assignment_role}</span>
            </div>
          ))}
        </article>
        <article className="panel consent-card">
          <div className="section-title">
            <FileCheck2 size={17} />
            <h2>Candidate consent</h2>
          </div>
          {activeConsent ? (
            <>
              <div className="consent-active">
                <Check size={16} />
                <div>
                  <strong>Active consent recorded</strong>
                  <span>
                    Notice {activeConsent.notice_version} ·{" "}
                    {activeConsent.confirmation_method}
                  </span>
                </div>
              </div>
              <button
                className="secondary-button"
                disabled={revoke.isPending}
                onClick={() => {
                  if (
                    window.confirm(
                      "Revoke this consent record? The history will be preserved.",
                    )
                  )
                    revoke.mutate(activeConsent.id);
                }}
              >
                Revoke consent
              </button>
            </>
          ) : (
            <>
              <p className="muted-copy">
                Consent must be recorded before the session can be marked ready.
                History is preserved after revocation.
              </p>
              <button
                className="primary-button compact"
                onClick={() => setConsentOpen(true)}
              >
                Record consent
              </button>
            </>
          )}
          {revoke.isError && (
            <div className="form-error" role="alert">
              {revoke.error.message}
            </div>
          )}
        </article>
      </section>
      <InterviewInvitationSection sessionId={sessionId} />
      <section className="panel question-workspace">
        <div className="panel-heading">
          <div>
            <p className="eyebrow">Human-reviewed preparation</p>
            <h2>Interview questions</h2>
            <p>
              Questions are grounded in immutable criteria and resume evidence
              snapshots.
            </p>
          </div>
          <button
            className="primary-button compact"
            disabled={generate.isPending}
            onClick={() => generate.mutate()}
          >
            <Play size={15} />
            {generate.isPending
              ? "Generating…"
              : session.questions.length
                ? "Generate another set"
                : "Generate questions"}
          </button>
        </div>
        <div className="generation-controls">
          <label>
            Generation provider
            <select
              aria-label="Generation provider"
              value={provider}
              onChange={(event) =>
                setProvider(event.target.value as "deterministic" | "gemini")
              }
            >
              <option value="deterministic">Deterministic</option>
              <option
                value="gemini"
                disabled={
                  !providers.data?.gemini_enabled ||
                  !providers.data?.gemini_configured
                }
              >
                Gemini
                {providers.data?.gemini_model
                  ? ` · ${providers.data.gemini_model}`
                  : ""}
              </option>
            </select>
          </label>
          <label>
            Optional focus
            <input
              value={focus}
              maxLength={500}
              onChange={(event) => setFocus(event.target.value)}
              placeholder="e.g. system design trade-offs"
            />
          </label>
          {provider === "gemini" && (
            <label className="checkbox-label">
              <input
                type="checkbox"
                checked={fallback}
                onChange={(event) => setFallback(event.target.checked)}
              />
              Use recorded deterministic fallback on provider failure
            </label>
          )}
        </div>
        {providers.data &&
          (!providers.data.gemini_enabled ||
            !providers.data.gemini_configured) && (
            <p className="provider-unavailable" role="status">
              Gemini is unavailable in this environment. Deterministic
              generation remains available.
            </p>
          )}
        {session.assessment_runs.at(-1)?.fallback_reason && (
          <div className="responsible-note">
            <AlertCircle size={17} />
            <p>
              <strong>Deterministic fallback used.</strong>{" "}
              {session.assessment_runs.at(-1)?.fallback_reason}
            </p>
          </div>
        )}
        {!session.questions.length ? (
          <div className="empty-state">
            <h3>No questions generated</h3>
            <p>
              Generate one job-relevant question for each configured criterion.
            </p>
          </div>
        ) : (
          <div className="question-list">
            {session.questions.map((question) => (
              <article key={question.id}>
                <header>
                  <div>
                    <span className="criterion-category">
                      {question.question_type.replaceAll("_", " ")}
                    </span>
                    <h3>{question.criterion_name}</h3>
                  </div>
                  <EvidenceStateBadge state={question.source_gap_state} />
                </header>
                <p className="question-copy">
                  {question.current_revision.question_text}
                </p>
                <p className="question-rationale">
                  <strong>Purpose:</strong> {question.purpose}
                </p>
                <details>
                  <summary>Generation rationale</summary>
                  <p>{question.rationale}</p>
                </details>
                <div className="assessment-meta">
                  <span>
                    {session.assessment_runs.find(
                      (run) => run.id === question.assessment_run_id,
                    )?.provider_name ?? "deterministic"}
                  </span>
                  <span>Revision {question.current_revision_number}</span>
                  <span>{question.current_revision.status}</span>
                  <span>{question.expected_evidence_type}</span>
                </div>
                {question.supporting_evidence_ids.length > 0 && (
                  <details>
                    <summary>
                      Supporting evidence ({question.supporting_evidence_ids.length})
                    </summary>
                    <ul className="evidence-id-list">
                      {question.supporting_evidence_ids.map((id) => (
                        <li key={id}>
                          <code>{id}</code>
                        </li>
                      ))}
                    </ul>
                  </details>
                )}
                {question.current_revision.question_text !==
                  question.original_text && (
                  <details>
                    <summary>Original generated question</summary>
                    <p>{question.original_text}</p>
                  </details>
                )}
                <details>
                  <summary>
                    <History size={13} />
                    Revision history ({question.revisions.length})
                  </summary>
                  <div className="revision-history">
                    {question.revisions.map((revision) => (
                      <div key={revision.id}>
                        <strong>
                          v{revision.revision_number} · {revision.status}
                        </strong>
                        <p>{revision.question_text}</p>
                        <small>{revision.change_note}</small>
                      </div>
                    ))}
                  </div>
                </details>
                <div className="question-actions">
                  <button
                    className="secondary-button"
                    onClick={() => openEditor(question)}
                  >
                    <Pencil size={14} />
                    Edit
                  </button>
                  {question.current_revision.status !== "approved" && (
                    <button
                      className="primary-button compact"
                      disabled={revise.isPending}
                      onClick={() =>
                        revise.mutate({ question, status: "approved" })
                      }
                    >
                      <Check size={14} />
                      Approve
                    </button>
                  )}
                </div>
              </article>
            ))}
          </div>
        )}
      </section>
      {consentOpen && (
        <div className="dialog-backdrop" role="presentation">
          <form
            className="dialog"
            role="dialog"
            aria-modal="true"
            aria-labelledby="consent-title"
            onSubmit={(event) => {
              event.preventDefault();
              consent.mutate();
            }}
          >
            <button
              type="button"
              className="dialog-close"
              aria-label="Close"
              onClick={() => setConsentOpen(false)}
            >
              <X size={19} />
            </button>
            <p className="eyebrow">Consent record</p>
            <h2 id="consent-title">Record candidate consent</h2>
            <p>
              Record only consent that was actually obtained. This does not
              capture audio or start transcription.
            </p>
            <label>
              Notice version
              <input
                required
                value={noticeVersion}
                onChange={(e) => setNoticeVersion(e.target.value)}
              />
            </label>
            <label>
              Confirmation method
              <input
                required
                value={confirmationMethod}
                onChange={(e) => setConfirmationMethod(e.target.value)}
              />
            </label>
            {consent.isError && (
              <div className="form-error" role="alert">
                {consent.error.message}
              </div>
            )}
            <div className="dialog-actions">
              <button
                type="button"
                className="secondary-button"
                onClick={() => setConsentOpen(false)}
              >
                Cancel
              </button>
              <button className="primary-button" disabled={consent.isPending}>
                Record consent
              </button>
            </div>
          </form>
        </div>
      )}
      {editing && (
        <div className="dialog-backdrop" role="presentation">
          <form
            className="dialog"
            role="dialog"
            aria-modal="true"
            aria-labelledby="question-edit-title"
            onSubmit={submitEdit}
          >
            <button
              type="button"
              className="dialog-close"
              aria-label="Close"
              onClick={() => setEditing(null)}
            >
              <X size={19} />
            </button>
            <p className="eyebrow">Question revision</p>
            <h2 id="question-edit-title">Edit {editing.criterion_name}</h2>
            <p>
              The generated original remains preserved. The edit creates a new
              proposed revision that must be approved.
            </p>
            <label>
              Question
              <textarea
                required
                minLength={10}
                rows={6}
                value={questionText}
                onChange={(e) => setQuestionText(e.target.value)}
              />
            </label>
            <label>
              Change note
              <input
                value={changeNote}
                onChange={(e) => setChangeNote(e.target.value)}
                placeholder="Why was this question changed?"
              />
            </label>
            {revise.isError && (
              <div className="form-error" role="alert">
                {revise.error.message}
              </div>
            )}
            <div className="dialog-actions">
              <button
                type="button"
                className="secondary-button"
                onClick={() => setEditing(null)}
              >
                Cancel
              </button>
              <button className="primary-button" disabled={revise.isPending}>
                Save revision
              </button>
            </div>
          </form>
        </div>
      )}
      <InterviewTranscriptSection
        sessionId={session.id}
        hasActiveConsent={session.active_consent}
        questions={session.questions}
      />
      <InterviewAnswerEvidenceSection
        sessionId={session.id}
        hasActiveConsent={session.active_consent}
        geminiAvailable={Boolean(providers.data?.gemini_enabled && providers.data?.gemini_configured)}
      />
      <InterviewSummarySection
        sessionId={session.id}
        hasActiveConsent={session.active_consent}
        geminiAvailable={Boolean(providers.data?.gemini_enabled && providers.data?.gemini_configured)}
      />
    </div>
  );
}
