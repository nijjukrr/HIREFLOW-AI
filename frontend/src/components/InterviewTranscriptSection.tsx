import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertCircle, Check, Link2, Mic, ShieldAlert, UploadCloud } from "lucide-react";
import { useRef, useState } from "react";
import {
  ApiError,
  api,
  type AudioAsset,
  type InterviewQuestion,
  type InterviewTranscript,
  type TranscriptSegment,
} from "../lib/api";

const MAX_AUDIO_BYTES = 25 * 1024 * 1024;

export function InterviewTranscriptSection({
  sessionId,
  hasActiveConsent,
  questions,
}: {
  sessionId: string;
  hasActiveConsent: boolean;
  questions: InterviewQuestion[];
}) {
  const queryClient = useQueryClient();
  const inputRef = useRef<HTMLInputElement>(null);
  const [fileError, setFileError] = useState<string | null>(null);
  const [editingSegment, setEditingSegment] = useState<TranscriptSegment | null>(null);
  const [editText, setEditText] = useState("");
  const [linkQuestionBySeg, setLinkQuestionBySeg] = useState<Record<string, string>>({});

  const transcriptQuery = useQuery({
    queryKey: ["interview-transcript", sessionId],
    queryFn: () => api<InterviewTranscript>(`/interviews/${sessionId}/transcript`),
    refetchInterval: (query) =>
      query.state.data?.audio_assets?.some((a) => ["queued", "processing"].includes(a.status))
        ? 2000
        : false,
  });

  const uploadAudio = useMutation({
    mutationFn: async (file: File) => {
      const body = new FormData();
      body.append("file", file);
      return api<AudioAsset>(`/interviews/${sessionId}/audio`, { method: "POST", body });
    },
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["interview-transcript", sessionId] });
    },
  });

  const reviseSegment = useMutation({
    mutationFn: ({
      segmentId,
      text,
      status,
    }: {
      segmentId: string;
      text?: string;
      status?: "proposed" | "approved" | "redacted";
    }) =>
      api<TranscriptSegment>(`/interviews/${sessionId}/transcript/segments/${segmentId}`, {
        method: "PATCH",
        body: JSON.stringify({ text, status }),
      }),
    onSuccess: async () => {
      setEditingSegment(null);
      setEditText("");
      await queryClient.invalidateQueries({ queryKey: ["interview-transcript", sessionId] });
    },
  });

  const linkSegment = useMutation({
    mutationFn: ({
      segmentId,
      questionId,
      criterionId,
    }: {
      segmentId: string;
      questionId: string;
      criterionId: string;
    }) =>
      api(`/interviews/${sessionId}/transcript/links`, {
        method: "POST",
        body: JSON.stringify({
          segment_id: segmentId,
          question_id: questionId,
          criterion_id: criterionId,
        }),
      }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["interview-transcript", sessionId] });
    },
  });

  function handleFileChange(file: File | null) {
    setFileError(null);
    uploadAudio.reset();
    if (!file) return;
    if (!file.name.toLowerCase().endsWith(".wav")) {
      setFileError("Only .wav audio files are supported in V1.");
      return;
    }
    if (file.size <= 0 || file.size > MAX_AUDIO_BYTES) {
      setFileError("WAV file must be between 1 byte and 25 MB.");
      return;
    }
    uploadAudio.mutate(file);
  }

  const data = transcriptQuery.data;
  const consentActive = data ? data.has_active_consent : hasActiveConsent;

  return (
    <section className="panel" aria-label="Interview audio and transcript">
      <div className="panel-heading">
        <div>
          <p className="eyebrow">Whisper Tiny speech-to-text</p>
          <h2>Audio &amp; Transcript</h2>
        </div>
        <button
          type="button"
          className="secondary-button"
          disabled={!consentActive || uploadAudio.isPending}
          onClick={() => inputRef.current?.click()}
        >
          <UploadCloud size={15} />
          {uploadAudio.isPending ? "Uploading…" : "Upload WAV audio"}
        </button>
        <input
          ref={inputRef}
          className="sr-only"
          type="file"
          accept=".wav,audio/wav"
          onChange={(e) => handleFileChange(e.target.files?.[0] ?? null)}
        />
      </div>

      {!consentActive && (
        <div className="responsible-note" role="status">
          <ShieldAlert size={17} />
          <p>Active interview consent is required before uploading or transcribing audio.</p>
        </div>
      )}

      {(fileError || uploadAudio.isError) && (
        <div className="form-error" role="alert">
          <AlertCircle size={16} />
          {fileError ?? (uploadAudio.error instanceof ApiError ? uploadAudio.error.message : "Audio upload failed.")}
        </div>
      )}

      {data?.disclaimer && (
        <div className="responsible-note">
          <Mic size={17} />
          <p>{data.disclaimer}</p>
        </div>
      )}

      {transcriptQuery.isLoading ? (
        <div className="skeleton-list" aria-busy="true" />
      ) : transcriptQuery.isError ? (
        <div className="form-error" role="alert">
          Unable to load interview transcript.
        </div>
      ) : (
        <>
          {data?.audio_assets?.length ? (
            <div className="event-list">
              {data.audio_assets.map((asset) => (
                <div key={asset.id}>
                  <strong>{asset.original_filename}</strong>{" "}
                  <span>
                    {asset.status} · {asset.model_name}
                    {asset.duration_seconds != null ? ` · ${asset.duration_seconds}s` : ""}
                    {asset.purge_reason ? ` · ${asset.purge_reason}` : ""}
                  </span>
                </div>
              ))}
            </div>
          ) : null}

          {!data?.segments?.length ? (
            <div className="empty-state">
              <h3>No transcript segments yet</h3>
              <p>Upload a consented WAV recording to generate timestamped speech-to-text segments.</p>
            </div>
          ) : (
            <div className="question-list">
              {data.segments.map((seg) => {
                const status = seg.current_revision.status;
                const isRedacted = status === "redacted" || seg.redacted_at !== null;
                const selectedQId = linkQuestionBySeg[seg.id] ?? questions[0]?.id ?? "";
                const selectedQ = questions.find((q) => q.id === selectedQId);

                return (
                  <article key={seg.id} className="panel">
                    <header>
                      <div>
                        <span className="criterion-category">
                          [{seg.start_seconds.toFixed(1)}s – {seg.end_seconds.toFixed(1)}s]
                        </span>
                        <span className={`status ${status}`}>{status}</span>
                      </div>
                      {seg.uncertainty != null && (
                        <span>ASR confidence {Math.round((1 - seg.uncertainty) * 100)}%</span>
                      )}
                    </header>

                    {editingSegment?.id === seg.id ? (
                      <div>
                        <textarea
                          rows={3}
                          value={editText}
                          onChange={(e) => setEditText(e.target.value)}
                          aria-label="Edit transcript segment"
                        />
                        <div className="dialog-actions">
                          <button
                            type="button"
                            className="secondary-button"
                            onClick={() => setEditingSegment(null)}
                          >
                            Cancel
                          </button>
                          <button
                            type="button"
                            className="primary-button"
                            disabled={reviseSegment.isPending}
                            onClick={() =>
                              reviseSegment.mutate({
                                segmentId: seg.id,
                                text: editText,
                                status: "proposed",
                              })
                            }
                          >
                            Save revision
                          </button>
                        </div>
                      </div>
                    ) : (
                      <p>{seg.current_revision.text}</p>
                    )}

                    {!isRedacted && (
                      <div className="dialog-actions">
                        <button
                          type="button"
                          className="secondary-button"
                          onClick={() => {
                            setEditingSegment(seg);
                            setEditText(seg.current_revision.text);
                          }}
                        >
                          Edit
                        </button>
                        {status !== "approved" && (
                          <button
                            type="button"
                            className="primary-button compact"
                            disabled={reviseSegment.isPending}
                            onClick={() =>
                              reviseSegment.mutate({ segmentId: seg.id, status: "approved" })
                            }
                          >
                            <Check size={14} /> Approve
                          </button>
                        )}
                        {status === "approved" && questions.length > 0 && (
                          <>
                            <select
                              aria-label={`Link segment ${seg.segment_index} to question`}
                              value={selectedQId}
                              onChange={(e) =>
                                setLinkQuestionBySeg((prev) => ({
                                  ...prev,
                                  [seg.id]: e.target.value,
                                }))
                              }
                            >
                              {questions.map((q) => (
                                <option key={q.id} value={q.id}>
                                  {q.criterion_name}
                                </option>
                              ))}
                            </select>
                            <button
                              type="button"
                              className="secondary-button"
                              disabled={!selectedQ || linkSegment.isPending}
                              onClick={() => {
                                if (!selectedQ) return;
                                linkSegment.mutate({
                                  segmentId: seg.id,
                                  questionId: selectedQ.id,
                                  criterionId: selectedQ.criterion_id,
                                });
                              }}
                            >
                              <Link2 size={14} /> Link
                            </button>
                          </>
                        )}
                      </div>
                    )}
                    {seg.links.length > 0 && (
                      <small>Linked to {seg.links.length} criterion/question(s)</small>
                    )}
                  </article>
                );
              })}
            </div>
          )}
        </>
      )}
    </section>
  );
}
