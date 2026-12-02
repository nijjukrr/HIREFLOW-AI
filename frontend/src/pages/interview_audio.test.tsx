// @vitest-environment jsdom

import "@testing-library/jest-dom/vitest";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { InterviewTranscriptSection } from "../components/InterviewTranscriptSection";

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

const SAMPLE_QUESTION = {
  id: "q-1",
  assessment_run_id: "run-1",
  criterion_id: "crit-1",
  criterion_name: "Python",
  position: 1,
  question_type: "skill_verification",
  original_text: "Describe your Python experience.",
  purpose: "Verify Python depth",
  rationale: "Evidence check",
  source_gap_state: "demonstrated" as const,
  expected_evidence_type: "concrete_example",
  supporting_evidence_ids: [],
  current_revision_number: 1,
  current_revision: {
    id: "qr-1",
    revision_number: 1,
    question_text: "Describe your Python experience.",
    status: "approved" as const,
    change_note: null,
    edited_by: "user-1",
    created_at: "2026-12-02T00:00:00Z",
  },
  revisions: [],
  created_at: "2026-12-02T00:00:00Z",
};

describe("InterviewTranscriptSection", () => {
  it("disables upload without active consent and supports approve + link with consent", async () => {
    let segStatus: "proposed" | "approved" = "proposed";
    let linkedCount = 0;

    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation(async (url: string, init?: RequestInit) => {
        if (url.endsWith("/transcript")) {
          return new Response(
            JSON.stringify({
              session_id: "sess-1",
              disclaimer: "Speech-to-text transcription only (openai/whisper-tiny).",
              has_active_consent: true,
              audio_assets: [
                {
                  id: "aud-1",
                  session_id: "sess-1",
                  consent_id: "con-1",
                  original_filename: "screen.wav",
                  media_type: "audio/wav",
                  size_bytes: 4096,
                  duration_seconds: 12.5,
                  sample_rate: 16000,
                  channels: 1,
                  status: "completed",
                  model_name: "openai/whisper-tiny",
                  engine_version: "whisper-transcript-v1",
                  last_error: null,
                  purge_reason: null,
                  created_at: "2026-12-02T00:00:00Z",
                },
              ],
              segments: [
                {
                  id: "seg-1",
                  audio_asset_id: "aud-1",
                  segment_index: 0,
                  start_seconds: 0.0,
                  end_seconds: 12.5,
                  speaker_label: null,
                  uncertainty: 0.1,
                  current_revision_number: segStatus === "approved" ? 2 : 1,
                  current_revision: {
                    id: "rev-1",
                    revision_number: segStatus === "approved" ? 2 : 1,
                    text: "I built FastAPI APIs in Python.",
                    status: segStatus,
                    change_note: null,
                    edited_by: "user-1",
                    created_at: "2026-12-02T00:00:00Z",
                  },
                  redacted_at: null,
                  revisions: [],
                  links: linkedCount
                    ? [
                        {
                          id: "lk-1",
                          segment_id: "seg-1",
                          question_id: "q-1",
                          criterion_id: "crit-1",
                          linked_by: "user-1",
                          note: null,
                          created_at: "2026-12-02T00:00:00Z",
                        },
                      ]
                    : [],
                },
              ],
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          );
        }
        if (url.includes("/transcript/segments/seg-1") && init?.method === "PATCH") {
          segStatus = "approved";
          return new Response(JSON.stringify({ id: "seg-1" }), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          });
        }
        if (url.includes("/transcript/links") && init?.method === "POST") {
          linkedCount = 1;
          return new Response(JSON.stringify({ id: "lk-1" }), {
            status: 201,
            headers: { "Content-Type": "application/json" },
          });
        }
        return new Response(JSON.stringify({}), { status: 404 });
      }),
    );

    const queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
    });
    render(
      <QueryClientProvider client={queryClient}>
        <InterviewTranscriptSection
          sessionId="sess-1"
          hasActiveConsent={true}
          questions={[SAMPLE_QUESTION]}
        />
      </QueryClientProvider>,
    );

    expect(await screen.findByText(/I built FastAPI APIs in Python/i)).toBeInTheDocument();
    expect(screen.getByText(/Speech-to-text transcription only/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Approve/i }));
    await waitFor(() => expect(screen.getByRole("button", { name: /Link/i })).toBeInTheDocument());

    fireEvent.click(screen.getByRole("button", { name: /Link/i }));
    expect(await screen.findByText(/Linked to 1 criterion\/question/i)).toBeInTheDocument();
  });

  it("disables upload button when active consent is missing", () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            session_id: "sess-2",
            disclaimer: "Speech-to-text only.",
            has_active_consent: false,
            audio_assets: [],
            segments: [],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        ),
      ),
    );
    const queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    render(
      <QueryClientProvider client={queryClient}>
        <InterviewTranscriptSection sessionId="sess-2" hasActiveConsent={false} questions={[]} />
      </QueryClientProvider>,
    );
    expect(screen.getByRole("button", { name: /Upload WAV audio/i })).toBeDisabled();
    expect(screen.getByText(/Active interview consent is required/i)).toBeInTheDocument();
  });
});
