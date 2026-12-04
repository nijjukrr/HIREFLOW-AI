import { AlertCircle, Calendar, CheckCircle2, Clock3, ShieldCheck } from "lucide-react";
import { useEffect, useState } from "react";
import { CandidateLiveInterview } from "../components/CandidateLiveInterview";
import { CandidateScheduling } from "../components/CandidateScheduling";
import { ApiError, candidateApi, type CandidateInterview, type ConsentNotice } from "../lib/api";

type Step = "loading" | "ready" | "error";

export function CandidateJoinPage() {
  const [step, setStep] = useState<Step>("loading");
  const [interview, setInterview] = useState<CandidateInterview | null>(null);
  const [notice, setNotice] = useState<ConsentNotice | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function refresh() {
    const [details, consentNotice] = await Promise.all([
      candidateApi<CandidateInterview>("/interview"),
      candidateApi<ConsentNotice>("/consent-notice"),
    ]);
    setInterview(details);
    setNotice(consentNotice);
    setStep("ready");
  }

  useEffect(() => {
    let cancelled = false;
    async function start() {
      const token = new URLSearchParams(window.location.hash.slice(1)).get("token");
      if (token) {
        window.history.replaceState({}, document.title, "/join");
        try {
          const exchange = await candidateApi<{ csrf_token: string }>("/exchange", { method: "POST", body: JSON.stringify({ token }) });
          sessionStorage.setItem("hireflow_candidate_csrf", exchange.csrf_token);
        } catch (reason) {
          if (!cancelled) { setError(reason instanceof ApiError ? reason.message : "This invitation cannot be used."); setStep("error"); }
          return;
        }
      }
      try { await refresh(); } catch (reason) {
        if (!cancelled) { setError(reason instanceof ApiError ? reason.message : "Candidate access is unavailable."); setStep("error"); }
      }
    }
    void start();
    return () => { cancelled = true; };
  }, []);

  async function decideInvitation(decision: "accepted" | "declined") {
    setBusy(true); setError("");
    try { const next = await candidateApi<CandidateInterview>("/invitation-decision", { method: "POST", body: JSON.stringify({ decision }) }); setInterview(next); }
    catch (reason) { setError(reason instanceof Error ? reason.message : "Decision could not be saved."); }
    finally { setBusy(false); }
  }
  async function decideConsent(decision: "accepted" | "declined") {
    setBusy(true); setError("");
    try { await candidateApi("/consent-decision", { method: "POST", body: JSON.stringify({ decision }) }); await refresh(); }
    catch (reason) { setError(reason instanceof Error ? reason.message : "Consent decision could not be saved."); }
    finally { setBusy(false); }
  }
  async function revokeConsent() {
    if (!window.confirm("Revoke consent? Future recording and AI processing will stop, and existing outputs will be deleted or redacted under the product rules.")) return;
    setBusy(true); setError("");
    try { await candidateApi("/consent-revocation", { method: "POST", body: JSON.stringify({ reason: "Revoked by candidate" }) }); await refresh(); }
    catch (reason) { setError(reason instanceof Error ? reason.message : "Consent could not be revoked."); }
    finally { setBusy(false); }
  }

  if (step === "loading") return <main className="candidate-join"><div className="join-card" aria-busy="true"><div className="skeleton-list large" /><p>Opening your secure invitation…</p></div></main>;
  if (step === "error" || !interview || !notice) return <main className="candidate-join"><div className="join-card join-error"><AlertCircle size={32} /><h1>Invitation unavailable</h1><p>{error || "This link may be expired, revoked, or already used."}</p><p>Ask the recruiter for a new invitation. No candidate decision has been recorded.</p></div></main>;

  const accepted = interview.invitation_status === "accepted";
  const declined = interview.invitation_status === "declined";
  return <main className="candidate-join"><div className="join-card">
    <header className="join-header"><ShieldCheck size={28} /><div><p className="eyebrow">Secure candidate access</p><h1>{interview.organization_name}</h1><p>Welcome, {interview.candidate_display_name} ({interview.destination_email_masked})</p></div></header>
    <section className="join-details" aria-labelledby="interview-details"><h2 id="interview-details">{interview.job_title}</h2><div><span><Calendar size={16} />{interview.scheduled_at ? new Date(interview.scheduled_at).toLocaleString() : "Schedule to be confirmed"}</span><span><Clock3 size={16} />{interview.duration_minutes ? `${interview.duration_minutes} minutes` : "Duration to be confirmed"}</span></div><p>{interview.stage} · {interview.interview_type} · {interview.timezone}</p></section>
    <section className="join-decision"><h2>Interview invitation</h2><p>Accepting the invitation does not grant recording or AI-processing consent.</p>{!accepted && !declined ? <div className="join-actions"><button disabled={busy} className="primary-button" onClick={() => decideInvitation("accepted")}>Accept invitation</button><button disabled={busy} className="secondary-button" onClick={() => decideInvitation("declined")}>Decline invitation</button></div> : <p className="decision-status"><CheckCircle2 size={17} />Invitation {interview.invitation_status}</p>}</section>
    {accepted && <section className="consent-notice" aria-labelledby="consent-title"><p className="eyebrow">Notice {notice.version}</p><h2 id="consent-title">{notice.title}</h2><p>{notice.body}</p><ul>{notice.purposes.map((purpose) => <li key={purpose}>{purpose}</li>)}</ul><p><strong>Your choice:</strong> You may decline without declining the interview or affecting candidate scoring. Ask the recruiter about an alternative arrangement. You may later revoke consent; this stops future consent-dependent processing and applies existing deletion and redaction rules.</p>{interview.consent_status === "not_recorded" ? <div className="join-actions"><button disabled={busy} className="primary-button" onClick={() => decideConsent("accepted")}>Accept consent</button><button disabled={busy} className="secondary-button" onClick={() => decideConsent("declined")}>Decline consent</button></div> : <div className="consent-status"><p className="decision-status">Consent {interview.consent_status}</p>{interview.consent_status === "accepted" && <button disabled={busy} className="danger-button" onClick={revokeConsent}>Revoke consent</button>}</div>}</section>}
    {accepted && <CandidateScheduling />}
    {accepted && interview.consent_status === "accepted" && <CandidateLiveInterview />}
    {error && <p className="form-error" role="alert">{error}</p>}
    <footer>HireFlow AI supports human-led interview preparation. It does not make hiring decisions.</footer>
  </div></main>;
}
