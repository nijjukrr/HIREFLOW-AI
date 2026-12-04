import { AlertCircle, CheckCircle2, RotateCcw, SkipForward } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { ApiError, candidateApi, type LiveInterview, uploadCandidateAudio } from "../lib/api";
import { CandidateAudioRecorder } from "./CandidateAudioRecorder";

type ViewState = "loading" | "not_started" | "active" | "error";

export function CandidateLiveInterview() {
  const [view, setView] = useState<ViewState>("loading");
  const [run, setRun] = useState<LiveInterview | null>(null);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [pendingRecording, setPendingRecording] = useState<Blob | null>(null);

  const load = useCallback(async () => {
    try {
      const current = await candidateApi<LiveInterview>("/live");
      setRun(current); setView("active"); setMessage("");
    } catch (reason) {
      if (reason instanceof ApiError && reason.status === 404) { setView("not_started"); setRun(null); return; }
      setMessage(reason instanceof Error ? reason.message : "Interview progress is unavailable."); setView("error");
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  async function start() {
    setBusy(true); setMessage("");
    try { setRun(await candidateApi<LiveInterview>("/live/start", { method: "POST" })); setView("active"); }
    catch (reason) { setMessage(reason instanceof Error ? reason.message : "Interview could not be started."); }
    finally { setBusy(false); }
  }

  async function transition(action: "skip" | "recovery" | "retry", reason?: string) {
    const question = run?.current_question;
    if (!question) return;
    setBusy(true); setMessage("");
    try {
      const next = await candidateApi<LiveInterview>("/live/transition", { method: "POST", body: JSON.stringify({ progress_id: question.id, action, reason }) });
      if (action === "skip") setPendingRecording(null);
      setRun(next); setView("active");
    } catch (failure) {
      setMessage(failure instanceof Error ? failure.message : "Interview progress could not be updated.");
      await load();
    } finally { setBusy(false); }
  }

  async function retryUpload() {
    const question = run?.current_question;
    if (!question || !pendingRecording) return;
    setBusy(true); setMessage("");
    try {
      await candidateApi<LiveInterview>("/live/transition", { method: "POST", body: JSON.stringify({ progress_id: question.id, action: "retry" }) });
      await uploadCandidateAudio(question.id, pendingRecording);
      setPendingRecording(null); await load();
    } catch (failure) {
      const reason = failure instanceof Error ? failure.message : "The saved recording could not be uploaded.";
      setMessage(reason);
      try {
        await candidateApi<LiveInterview>("/live/transition", { method: "POST", body: JSON.stringify({ progress_id: question.id, action: "recovery", reason }) });
      } catch { /* The server may already have committed and advanced this question. */ }
      await load();
    } finally { setBusy(false); }
  }

  if (view === "loading") return <section className="candidate-live" aria-busy="true"><p>Restoring interview progress…</p></section>;
  if (view === "not_started") return <section className="candidate-live"><p className="eyebrow">Live interview</p><h2>Ready to begin?</h2><p>Your approved questions will be presented one at a time. Progress is saved after every confirmed response.</p><button className="primary-button" disabled={busy} onClick={() => void start()}>{busy ? "Starting…" : "Start interview"}</button>{message && <p className="form-error" role="alert">{message}</p>}</section>;
  if (view === "error" || !run) return <section className="candidate-live"><AlertCircle size={20} /><h2>Interview unavailable</h2><p className="form-error" role="alert">{message}</p><button className="secondary-button" onClick={() => void load()}>Try again</button></section>;
  if (run.status === "completed") return <section className="candidate-live live-complete"><CheckCircle2 size={30} /><h2>Interview completed</h2><p>Your responses were submitted. The recruiter will review them; HireFlow does not make the hiring decision.</p></section>;

  const current = run.current_question;
  return <section className="candidate-live" aria-labelledby="live-question-title">
    <div className="live-progress"><span>Question {run.current_position} of {run.approved_question_count}</span><progress value={run.current_position} max={run.approved_question_count} /></div>
    <p className="eyebrow">{run.interview_type} · {run.difficulty}</p>
    <h2 id="live-question-title">{current?.question_text ?? "Restoring current question…"}</h2>
    {current?.state === "recovery_required" ? <div className="recovery-panel" role="alert"><p>{current.recovery_reason ?? "Your previous attempt was not confirmed."} {pendingRecording ? "Your recording is retained in this tab for another upload attempt." : "Retry safely or skip this question."}</p><button className="primary-button" disabled={busy} onClick={() => void (pendingRecording ? retryUpload() : transition("retry"))}><RotateCcw size={15} />{pendingRecording ? "Retry saved upload" : "Retry question"}</button></div> : current && <CandidateAudioRecorder key={current.id} progressId={current.id} onSubmitted={load} onRecoverableFailure={(reason, recording) => { if (recording) setPendingRecording(recording); return transition("recovery", reason); }} />}
    {current && <button className="text-button live-skip" disabled={busy} onClick={() => void transition("skip")}><SkipForward size={15} />Skip current question</button>}
    {message && <p className="form-error" role="alert">{message}</p>}
  </section>;
}
