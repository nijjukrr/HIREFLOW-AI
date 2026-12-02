import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, CheckCircle2, FileText, History, RefreshCw, ShieldAlert } from "lucide-react";
import { useState, type FormEvent } from "react";
import {
  ApiError,
  api,
  type AnswerFindingState,
  type InterviewSummaryWrapper,
} from "../lib/api";

const STATE_LABELS: Record<AnswerFindingState, string> = {
  direct_evidence: "Direct evidence",
  related_evidence: "Related evidence",
  requires_human_verification: "Requires human verification",
  not_evidenced: "Not evidenced",
};

export function InterviewSummarySection({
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
  const [editing, setEditing] = useState(false);
  const [draftText, setDraftText] = useState("");
  const [changeNote, setChangeNote] = useState("");
  const [showHistory, setShowHistory] = useState(false);

  const summaryQuery = useQuery({
    queryKey: ["interview-summary", sessionId],
    queryFn: () => api<InterviewSummaryWrapper>(`/interviews/${sessionId}/summary`),
  });

  const generate = useMutation({
    mutationFn: () =>
      api<InterviewSummaryWrapper>(`/interviews/${sessionId}/summary/generate`, {
        method: "POST",
        body: JSON.stringify({ provider, fallback_to_deterministic: true }),
      }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["interview-summary", sessionId] });
      setEditing(false);
    },
  });

  const revise = useMutation({
    mutationFn: (payload: {
      summary_text?: string;
      status?: "proposed" | "approved";
      change_note?: string;
    }) =>
      api<InterviewSummaryWrapper>(`/interviews/${sessionId}/summary`, {
        method: "PATCH",
        body: JSON.stringify(payload),
      }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["interview-summary", sessionId] });
      setEditing(false);
      setChangeNote("");
    },
  });

  const data = summaryQuery.data;
  const summary = data?.summary ?? null;
  const rev = summary?.current_revision ?? null;
  const isRedacted = summary?.redacted_at !== null && summary?.redacted_at !== undefined;
  const payload = rev?.structured_payload;

  function startEdit() {
    if (!rev) return;
    setDraftText(rev.summary_text);
    setChangeNote("");
    revise.reset();
    setEditing(true);
  }

  function submitEdit(e: FormEvent) {
    e.preventDefault();
    revise.mutate({
      summary_text: draftText.trim(),
      change_note: changeNote.trim() || undefined,
    });
  }

  return (
    <section
      aria-label="Interview summary"
      className="rounded-lg border border-slate-200 bg-white p-5 space-y-4"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
            <FileText className="h-4 w-4 text-slate-600" />
            Interview Summary
          </h2>
          <p className="mt-1 text-xs text-slate-600">
            {data?.disclaimer ??
              "Structured interview summary for human review only. Does not rank, score, or reject candidates."}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <label className="sr-only" htmlFor="summary-provider-select">
            Summary provider
          </label>
          <select
            id="summary-provider-select"
            aria-label="Summary provider"
            value={provider}
            onChange={(e) => setProvider(e.target.value as "deterministic" | "gemini")}
            className="rounded border border-slate-300 px-2.5 py-1.5 text-xs text-slate-800"
          >
            <option value="deterministic">Deterministic (Summary)</option>
            <option value="gemini" disabled={!geminiAvailable}>
              Gemini (Summary){geminiAvailable ? "" : " (disabled)"}
            </option>
          </select>
          <button
            type="button"
            disabled={!hasActiveConsent || generate.isPending}
            onClick={() => generate.mutate()}
            className="inline-flex items-center gap-1.5 rounded bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            {generate.isPending
              ? "Generating..."
              : summary
                ? "Regenerate summary"
                : "Generate summary"}
          </button>
        </div>
      </div>

      {!hasActiveConsent && (
        <div className="flex items-start gap-2 rounded border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
          <span>
            Active interview consent is required to generate or edit an interview summary.
          </span>
        </div>
      )}

      {generate.error && (
        <div className="rounded border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800">
          {generate.error instanceof ApiError
            ? generate.error.message
            : "Failed to generate interview summary."}
        </div>
      )}

      {revise.error && (
        <div className="rounded border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800">
          {revise.error instanceof ApiError
            ? revise.error.message
            : "Failed to update interview summary."}
        </div>
      )}

      {summaryQuery.isLoading && (
        <p className="text-xs text-slate-500">Loading interview summary...</p>
      )}

      {summaryQuery.isError && (
        <div className="rounded border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800" role="alert">
          {summaryQuery.error instanceof ApiError
            ? summaryQuery.error.message
            : "Failed to load interview summary."}
        </div>
      )}

      {!summaryQuery.isLoading && !summaryQuery.isError && !summary && (
        <p className="text-xs text-slate-600">
          No interview summary generated yet. Run answer evidence analysis first, then generate a
          summary.
        </p>
      )}

      {summary && rev && (
        <div className="space-y-4">
          {summary.is_stale && !isRedacted && (
            <div className="flex flex-wrap items-center justify-between gap-2 rounded border border-amber-300 bg-amber-50 p-3 text-xs text-amber-950">
              <div className="flex items-center gap-2">
                <AlertTriangle className="h-4 w-4 shrink-0 text-amber-700" />
                <span>
                  Summary may be out of date because underlying answer evidence or review
                  decisions changed. Regenerate to refresh.
                </span>
              </div>
              <button
                type="button"
                disabled={!hasActiveConsent || generate.isPending}
                onClick={() => generate.mutate()}
                className="rounded border border-amber-700 bg-white px-2.5 py-1 text-xs font-medium text-amber-900 hover:bg-amber-100 disabled:opacity-50"
              >
                Refresh summary
              </button>
            </div>
          )}

          {isRedacted ? (
            <div className="rounded border border-slate-300 bg-slate-50 p-3 text-xs text-slate-700">
              <p className="font-medium text-slate-900">Summary redacted</p>
              <p className="mt-1">
                {rev.summary_text}
                {summary.redaction_reason ? ` — ${summary.redaction_reason}` : ""}
              </p>
            </div>
          ) : (
            <>
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3 text-xs text-slate-600">
                <div className="flex flex-wrap items-center gap-2">
                  <span
                    className={`rounded-full px-2 py-0.5 font-medium ${
                      rev.status === "approved"
                        ? "bg-emerald-100 text-emerald-800"
                        : "bg-slate-100 text-slate-800"
                    }`}
                  >
                    {rev.status === "approved" ? "Approved" : "Proposed"}
                  </span>
                  <span>Revision #{summary.current_revision_number}</span>
                  <span>•</span>
                  <span>
                    {summary.provider_name} ({summary.model_name})
                  </span>
                  {summary.fallback_reason && (
                    <span className="text-amber-700">• {summary.fallback_reason}</span>
                  )}
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setShowHistory((v) => !v)}
                    aria-expanded={showHistory}
                    className="inline-flex items-center gap-1 rounded border border-slate-300 px-2.5 py-1 text-xs text-slate-700 hover:bg-slate-50"
                  >
                    <History className="h-3.5 w-3.5" />
                    History ({summary.revisions.length})
                  </button>
                  {hasActiveConsent && !editing && (
                    <>
                      <button
                        type="button"
                        onClick={startEdit}
                        className="rounded border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-800 hover:bg-slate-50"
                      >
                        Edit summary
                      </button>
                      {rev.status !== "approved" && (
                        <button
                          type="button"
                          disabled={revise.isPending}
                          onClick={() =>
                            revise.mutate({
                              status: "approved",
                              change_note: "Approved in UI",
                            })
                          }
                          className="inline-flex items-center gap-1 rounded bg-emerald-700 px-2.5 py-1 text-xs font-medium text-white hover:bg-emerald-800 disabled:opacity-50"
                        >
                          <CheckCircle2 className="h-3.5 w-3.5" />
                          Approve summary
                        </button>
                      )}
                    </>
                  )}
                </div>
              </div>

              {editing ? (
                <form onSubmit={submitEdit} className="space-y-3 rounded bg-slate-50 p-3">
                  <div>
                    <label
                      htmlFor="summary-edit-text"
                      className="block text-xs font-medium text-slate-700"
                    >
                      Summary narrative
                    </label>
                    <textarea
                      id="summary-edit-text"
                      rows={3}
                      required
                      minLength={10}
                      value={draftText}
                      onChange={(e) => setDraftText(e.target.value)}
                      className="mt-1 w-full rounded border border-slate-300 bg-white p-2 text-xs text-slate-900"
                    />
                  </div>
                  <div>
                    <label
                      htmlFor="summary-change-note"
                      className="block text-xs font-medium text-slate-700"
                    >
                      Change note (optional)
                    </label>
                    <input
                      id="summary-change-note"
                      type="text"
                      value={changeNote}
                      onChange={(e) => setChangeNote(e.target.value)}
                      placeholder="Reason for edit"
                      className="mt-1 w-full rounded border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-900"
                    />
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      type="submit"
                      disabled={revise.isPending}
                      className="rounded bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-50"
                    >
                      {revise.isPending ? "Saving..." : "Save revision"}
                    </button>
                    <button
                      type="button"
                      onClick={() => setEditing(false)}
                      className="rounded border border-slate-300 px-3 py-1.5 text-xs text-slate-700 hover:bg-white"
                    >
                      Cancel
                    </button>
                  </div>
                </form>
              ) : (
                <p className="text-sm text-slate-800">{rev.summary_text}</p>
              )}

              {payload?.overview && (
                <div className="grid grid-cols-2 gap-2 sm:grid-cols-5">
                  <div className="rounded border border-slate-200 p-2 text-xs">
                    <div className="text-slate-500">Questions</div>
                    <div className="mt-0.5 font-semibold text-slate-900">
                      {payload.overview.total_questions}
                    </div>
                  </div>
                  <div className="rounded border border-slate-200 p-2 text-xs">
                    <div className="text-slate-500">Direct</div>
                    <div className="mt-0.5 font-semibold text-emerald-700">
                      {payload.overview.direct_evidence}
                    </div>
                  </div>
                  <div className="rounded border border-slate-200 p-2 text-xs">
                    <div className="text-slate-500">Related</div>
                    <div className="mt-0.5 font-semibold text-sky-700">
                      {payload.overview.related_evidence}
                    </div>
                  </div>
                  <div className="rounded border border-slate-200 p-2 text-xs">
                    <div className="text-slate-500">Verify</div>
                    <div className="mt-0.5 font-semibold text-amber-700">
                      {payload.overview.requires_human_verification}
                    </div>
                  </div>
                  <div className="rounded border border-slate-200 p-2 text-xs">
                    <div className="text-slate-500">Not evidenced</div>
                    <div className="mt-0.5 font-semibold text-slate-700">
                      {payload.overview.not_evidenced}
                    </div>
                  </div>
                </div>
              )}

              {payload?.question_summaries && payload.question_summaries.length > 0 && (
                <div className="space-y-2">
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                    Question-by-Question Evidence
                  </h3>
                  <div className="space-y-2">
                    {payload.question_summaries.map((item) => (
                      <div
                        key={item.finding_id}
                        className="summary-question-card rounded border border-slate-200 p-3 text-xs space-y-1.5"
                      >
                        <div className="summary-question-header flex flex-wrap items-center justify-between gap-2">
                          <span className="font-medium text-slate-900">
                            {item.criterion_name}: {item.question_text}
                          </span>
                          <span className="summary-state-badge rounded bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-700">
                            {STATE_LABELS[item.effective_state]}
                          </span>
                        </div>
                        <p className="text-slate-700">{item.summary}</p>
                        {item.segments.length > 0 && (
                          <ul className="space-y-1 border-l-2 border-slate-200 pl-2.5 text-slate-600">
                            {item.segments.map((seg) => (
                              <li key={seg.segment_id}>
                                [{seg.start_seconds.toFixed(1)}s–{seg.end_seconds.toFixed(1)}s]{" "}
                                &ldquo;{seg.text}&rdquo;
                              </li>
                            ))}
                          </ul>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              )}

              <div className="space-y-2">
                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                    Criterion-wise Evidence Coverage
                  </h3>
                  <p className="mt-1 text-xs text-slate-600">
                    Evidence states summarize the reviewed interview record. Not evidenced does not
                    mean the candidate lacks a capability.
                  </p>
                </div>
                {payload?.criterion_coverage && payload.criterion_coverage.length > 0 ? (
                  <div className="summary-criterion-grid grid gap-2 sm:grid-cols-2">
                    {payload.criterion_coverage.map((criterion) => {
                      const findings = (payload.question_summaries ?? []).filter(
                        (item) => item.criterion_id === criterion.criterion_id,
                      );
                      const segments = findings.flatMap((item) => item.segments);
                      const relatedTerms = Array.from(
                        new Set(findings.flatMap((item) => item.matched_related_terms)),
                      );
                      return (
                        <article
                          key={criterion.criterion_id}
                          className="summary-criterion-card min-w-0 rounded border border-slate-200 p-3 text-xs"
                        >
                          <div className="flex min-w-0 flex-wrap items-start justify-between gap-2">
                            <h4 className="min-w-0 font-semibold text-slate-900">
                              {criterion.criterion_name}
                            </h4>
                            <div className="flex max-w-full flex-wrap justify-end gap-1">
                              {Array.from(new Set(criterion.states)).map((state) => (
                                <span
                                  key={state}
                                  className={`summary-state-badge rounded-full px-2 py-0.5 font-medium state-${state}`}
                                >
                                  {STATE_LABELS[state]}
                                </span>
                              ))}
                            </div>
                          </div>
                          {relatedTerms.length > 0 && (
                            <p className="mt-2 text-sky-800">
                              Related evidence: {relatedTerms.join(", ")}
                            </p>
                          )}
                          {segments.length > 0 ? (
                            <ul className="mt-2 space-y-1 border-l-2 border-slate-200 pl-2.5 text-slate-600">
                              {segments.map((segment) => (
                                <li key={`${criterion.criterion_id}-${segment.segment_id}`}>
                                  <code className="break-all text-[10px]">{segment.segment_id}</code>{" "}
                                  [{segment.start_seconds.toFixed(1)}s–
                                  {segment.end_seconds.toFixed(1)}s] &ldquo;{segment.text}&rdquo;
                                </li>
                              ))}
                            </ul>
                          ) : (
                            <p className="mt-2 text-slate-500">
                              No supporting transcript reference is recorded for this criterion.
                            </p>
                          )}
                        </article>
                      );
                    })}
                  </div>
                ) : (
                  <div className="rounded border border-dashed border-slate-300 p-3 text-xs text-slate-600">
                    No criterion coverage is available for this summary. Review the question-level
                    evidence or regenerate after answer evidence analysis.
                  </div>
                )}
              </div>

              {payload?.unresolved_and_followups &&
                payload.unresolved_and_followups.length > 0 && (
                  <div className="space-y-1.5 rounded border border-amber-200 bg-amber-50/60 p-3 text-xs">
                    <h3 className="font-semibold text-amber-950">
                      Unresolved &amp; Suggested Follow-ups
                    </h3>
                    <ul className="list-disc space-y-1 pl-4 text-amber-900">
                      {payload.unresolved_and_followups.map((u) => (
                        <li key={u.finding_id}>{u.follow_up_prompt}</li>
                      ))}
                    </ul>
                  </div>
                )}

              {showHistory && (
                <div className="space-y-2 rounded border border-slate-200 bg-slate-50 p-3 text-xs">
                  <h3 className="font-semibold text-slate-800">Revision History</h3>
                  <ul className="space-y-1.5">
                    {summary.revisions.map((r) => (
                      <li
                        key={r.id}
                        className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-1 last:border-b-0"
                      >
                        <div>
                          <span className="font-medium text-slate-900">
                            v{r.revision_number} ({r.status})
                          </span>
                          {r.change_note && (
                            <span className="ml-2 text-slate-600">— {r.change_note}</span>
                          )}
                        </div>
                        <span className="text-[11px] text-slate-500">
                          {new Date(r.created_at).toLocaleString()}
                        </span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </>
          )}
        </div>
      )}
    </section>
  );
}
