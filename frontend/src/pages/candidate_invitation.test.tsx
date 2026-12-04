// @vitest-environment jsdom

import "@testing-library/jest-dom/vitest";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { InterviewInvitationSection } from "../components/InterviewInvitationSection";
import { candidateApi } from "../lib/api";
import { CandidateJoinPage } from "./CandidateJoinPage";

const interview = {
  organization_name: "Synthetic Hiring",
  candidate_display_name: "Synthetic Candidate",
  destination_email_masked: "s*******@example.com",
  job_title: "Platform Engineer",
  stage: "Technical screen",
  interview_type: "technical",
  scheduled_at: null,
  timezone: "Asia/Kolkata",
  duration_minutes: 45,
  invitation_status: "redeemed",
  consent_status: "not_recorded",
};
const notice = {
  version: "interview-processing-v1",
  title: "Interview processing consent",
  body: "Recording and AI-assisted processing require your consent.",
  purposes: ["Audio recording", "Transcription"],
  content_checksum: "a".repeat(64),
};
const liveRun = {
  id: "live-run-1",
  status: "in_progress",
  current_position: 1,
  approved_question_count: 2,
  interview_type: "technical",
  difficulty: "standard",
  max_follow_up_questions: 2,
  started_at: new Date().toISOString(),
  completed_at: null,
  version: 1,
  questions: [
    { id: "progress-1", position: 1, question_text: "Describe a resilient API you built.", state: "active", attempt_count: 0, has_recording: false, recovery_reason: null },
    { id: "progress-2", position: 2, question_text: null, state: "pending", attempt_count: 0, has_recording: false, recovery_reason: null },
  ],
  current_question: { id: "progress-1", position: 1, question_text: "Describe a resilient API you built.", state: "active", attempt_count: 0, has_recording: false, recovery_reason: null },
};

function json(value: unknown, status = 200) {
  return new Response(JSON.stringify(value), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("candidate invitation and consent", () => {
  beforeEach(() => {
    sessionStorage.clear();
    localStorage.clear();
    window.history.replaceState({}, "", "/join#token=secure-fragment-token-value-1234567890");
  });
  afterEach(() => { cleanup(); vi.restoreAllMocks(); vi.unstubAllGlobals(); });

  it("removes the fragment and keeps invitation acceptance separate from consent", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.endsWith("/exchange")) return json({ csrf_token: "csrf-token", expires_at: new Date().toISOString() });
      if (url.endsWith("/consent-notice")) return json(notice);
      if (url.endsWith("/invitation-decision")) return json({ ...interview, invitation_status: "accepted" });
      if (url.endsWith("/consent-decision")) return json({ decision: "declined", notice_version: notice.version, candidate_attested_at: new Date().toISOString(), revoked_at: null });
      if (url.endsWith("/interview")) return json(interview);
      throw new Error(`Unexpected request ${url} ${init?.method}`);
    });
    render(<CandidateJoinPage />);
    expect(window.location.hash).toBe("");
    expect(await screen.findByText("Platform Engineer")).toBeInTheDocument();
    expect(screen.queryByText("Interview processing consent")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Accept invitation" }));
    expect(await screen.findByText("Interview processing consent")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Accept consent" })).toBeInTheDocument();
    expect(fetchMock.mock.calls.find(([url]) => String(url).endsWith("/invitation-decision"))?.[1]).toMatchObject({ credentials: "include" });
  });

  it("shows a safe unavailable state for an expired or replayed link", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(json({ detail: "Invitation is unavailable" }, 410));
    render(<CandidateJoinPage />);
    expect(await screen.findByRole("heading", { name: "Invitation unavailable" })).toBeInTheDocument();
    expect(screen.getByText("Invitation is unavailable")).toBeInTheDocument();
  });

  it("shows microphone recording only after invitation and consent acceptance", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/exchange")) return json({ csrf_token: "csrf-token", expires_at: new Date().toISOString() });
      if (url.endsWith("/consent-notice")) return json(notice);
      if (url.endsWith("/interview")) return json({ ...interview, invitation_status: "accepted", consent_status: "accepted" });
      if (url.endsWith("/live")) return json(liveRun);
      throw new Error(`Unexpected request ${url}`);
    });
    render(<CandidateJoinPage />);
    expect(await screen.findByRole("heading", { name: "Interview microphone" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Start recording" })).toBeInTheDocument();
    expect(screen.getByText("Question 1 of 2")).toBeInTheDocument();
    expect(screen.queryByText("progress-2")).not.toBeInTheDocument();
  });

  it("starts a ready interview and restores the server-authorized first question", async () => {
    let started = false;
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.endsWith("/exchange")) return json({ csrf_token: "csrf-token", expires_at: new Date().toISOString() });
      if (url.endsWith("/consent-notice")) return json(notice);
      if (url.endsWith("/interview")) return json({ ...interview, invitation_status: "accepted", consent_status: "accepted" });
      if (url.endsWith("/live/start") && init?.method === "POST") { started = true; return json(liveRun, 201); }
      if (url.endsWith("/live")) return started ? json(liveRun) : json({ detail: "The live interview has not started" }, 404);
      throw new Error(`Unexpected request ${url}`);
    });
    render(<CandidateJoinPage />);
    fireEvent.click(await screen.findByRole("button", { name: "Start interview" }));
    expect(await screen.findByRole("heading", { name: "Describe a resilient API you built." })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Start recording" })).toBeInTheDocument();
  });

  it("uploads candidate audio as multipart without overriding its content type", async () => {
    sessionStorage.setItem("hireflow_candidate_csrf", "csrf-token");
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue(json({ status: "queued" }));
    const form = new FormData();
    form.append("file", new Blob(["wav"], { type: "audio/wav" }), "candidate.wav");
    await candidateApi("/audio", { method: "POST", body: form });
    const init = fetchMock.mock.calls[0][1];
    expect(init?.credentials).toBe("include");
    expect(init?.headers).toMatchObject({ "X-CSRF-Token": "csrf-token" });
    expect(init?.headers).not.toHaveProperty("Content-Type");
  });

  it("routes microphone denial into persisted recovery controls", async () => {
    vi.stubGlobal("navigator", { ...navigator, mediaDevices: { getUserMedia: vi.fn().mockRejectedValue(new Error("Microphone permission denied")) } });
    const recovery = { ...liveRun, status: "recovery_required", current_question: { ...liveRun.current_question, state: "recovery_required", recovery_reason: "Microphone permission denied" }, questions: [{ ...liveRun.questions[0], state: "recovery_required", recovery_reason: "Microphone permission denied" }, liveRun.questions[1]] };
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/exchange")) return json({ csrf_token: "csrf-token", expires_at: new Date().toISOString() });
      if (url.endsWith("/consent-notice")) return json(notice);
      if (url.endsWith("/interview")) return json({ ...interview, invitation_status: "accepted", consent_status: "accepted" });
      if (url.endsWith("/live/transition")) return json(recovery);
      if (url.endsWith("/live")) return json(liveRun);
      throw new Error(`Unexpected request ${url}`);
    });
    render(<CandidateJoinPage />);
    fireEvent.click(await screen.findByRole("button", { name: "Start recording" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Microphone permission denied");
    expect(await screen.findByRole("button", { name: "Retry question" })).toBeInTheDocument();
  });
});

describe("recruiter invitation controls", () => {
  afterEach(() => { cleanup(); vi.restoreAllMocks(); });

  it("creates an invitation, exposes the link once, and renders sanitized history", async () => {
    const item = { id: "invite-1", status: "pending", destination_email_masked: "s***@example.com", consent_notice_version: notice.version, expires_at: new Date(Date.now() + 3600000).toISOString(), redeemed_at: null, invitation_accepted_at: null, invitation_declined_at: null, revoked_at: null, created_at: new Date().toISOString(), notification_status: "queued", invitation_url: null };
    vi.spyOn(globalThis, "fetch").mockImplementation(async (_input, init) => init?.method === "POST" ? json({ ...item, invitation_url: "http://localhost:5173/join#token=secret" }, 201) : json([item]));
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(<QueryClientProvider client={client}><InterviewInvitationSection sessionId="session-1" /></QueryClientProvider>);
    expect(await screen.findByText("s***@example.com")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Confirmed destination email"), { target: { value: "synthetic@example.com" } });
    fireEvent.click(screen.getByRole("button", { name: "Create invitation" }));
    expect(await screen.findByText(/Copy the link now/i)).toBeInTheDocument();
    expect(screen.getByText("http://localhost:5173/join#token=secret")).toBeInTheDocument();
    await waitFor(() => expect(screen.getByText(/notification queued/i)).toBeInTheDocument());
  });
});
