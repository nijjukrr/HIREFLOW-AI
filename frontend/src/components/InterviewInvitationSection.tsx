import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Clipboard, Mail, RefreshCw, ShieldX } from "lucide-react";
import { FormEvent, useState } from "react";
import { api, type InterviewInvitation } from "../lib/api";

export function InterviewInvitationSection({ sessionId }: { sessionId: string }) {
  const queryClient = useQueryClient();
  const [email, setEmail] = useState("");
  const [hours, setHours] = useState(72);
  const [oneTimeLink, setOneTimeLink] = useState<string | null>(null);
  const [message, setMessage] = useState("");
  const queryKey = ["interview-invitations", sessionId];
  const invitations = useQuery({
    queryKey,
    queryFn: () => api<InterviewInvitation[]>(`/interviews/${sessionId}/invitations`),
  });
  const refresh = () => queryClient.invalidateQueries({ queryKey });
  const create = useMutation({
    mutationFn: () => api<InterviewInvitation>(`/interviews/${sessionId}/invitations`, {
      method: "POST",
      body: JSON.stringify({ delivery_email: email, expires_in_hours: hours, consent_notice_version: "interview-processing-v1" }),
    }),
    onSuccess: async (item) => {
      setOneTimeLink(item.invitation_url);
      setMessage("Invitation created and queued. Copy the link now; it will not be shown again.");
      setEmail("");
      await refresh();
    },
  });
  const action = useMutation({
    mutationFn: ({ id, kind }: { id: string; kind: "revoke" | "reissue" }) =>
      api<InterviewInvitation>(`/interviews/${sessionId}/invitations/${id}/${kind}`, {
        method: "POST",
        body: kind === "revoke" ? JSON.stringify({ reason: "Revoked by recruiter" }) : undefined,
      }),
    onSuccess: async (item, variables) => {
      if (variables.kind === "reissue") setOneTimeLink(item.invitation_url);
      setMessage(variables.kind === "reissue" ? "Replacement created. Copy its one-time link now." : "Invitation revoked.");
      await refresh();
    },
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    create.mutate();
  }

  return <section className="panel invitation-panel" aria-labelledby="invitation-heading">
    <div className="panel-heading"><div><p className="eyebrow">Candidate access</p><h2 id="invitation-heading">Invitation</h2><p>Invitation acceptance and processing consent are separate decisions.</p></div></div>
    <form className="invitation-form" onSubmit={submit}>
      <label>Confirmed destination email<input aria-label="Confirmed destination email" type="email" required value={email} onChange={(event) => setEmail(event.target.value)} /></label>
      <label>Expires after<select aria-label="Invitation expiry" value={hours} onChange={(event) => setHours(Number(event.target.value))}><option value={24}>24 hours</option><option value={72}>72 hours</option><option value={168}>7 days</option></select></label>
      <label>Consent notice<input readOnly value="interview-processing-v1" /></label>
      <button className="primary-button compact" disabled={create.isPending}><Mail size={15} />{create.isPending ? "Creating…" : "Create invitation"}</button>
    </form>
    {(create.isError || action.isError) && <p className="form-error" role="alert">{(create.error ?? action.error)?.message}</p>}
    {message && <p className="success-message" role="status">{message}</p>}
    {oneTimeLink && <div className="one-time-link"><code>{oneTimeLink}</code><button className="secondary-button" onClick={() => void navigator.clipboard.writeText(oneTimeLink)}><Clipboard size={14} />Copy link</button></div>}
    {invitations.isLoading ? <div className="skeleton-list" aria-busy="true" /> : invitations.isError ? <div className="form-error" role="alert">Invitation history could not be loaded. <button onClick={() => void invitations.refetch()}>Retry</button></div> : !invitations.data?.length ? <div className="empty-state"><h3>No invitations yet</h3><p>Create one after confirming the candidate's destination email.</p></div> : <div className="invitation-history">{invitations.data.map((item) => <article key={item.id}><div><strong>{item.destination_email_masked}</strong><span>{item.status} · expires {new Date(item.expires_at).toLocaleString()}</span><small>Notice {item.consent_notice_version} · notification {item.notification_status}</small></div><div>{!(["revoked", "expired"] as string[]).includes(item.status) && <button className="secondary-button" onClick={() => { if (window.confirm("Revoke this invitation and its candidate sessions?")) action.mutate({ id: item.id, kind: "revoke" }); }}><ShieldX size={14} />Revoke</button>}<button className="secondary-button" onClick={() => { if (window.confirm("Reissue this invitation? The previous link will stop working.")) action.mutate({ id: item.id, kind: "reissue" }); }}><RefreshCw size={14} />Reissue</button></div></article>)}</div>}
  </section>;
}
