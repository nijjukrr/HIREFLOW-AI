// @vitest-environment jsdom

import "@testing-library/jest-dom/vitest";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "../lib/auth";
import { InterviewDetailPage } from "./InterviewDetailPage";
import { InterviewsPage } from "./InterviewsPage";

afterEach(() => {
  cleanup();
  localStorage.clear();
  vi.restoreAllMocks();
});

function renderRoute(path: string) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[path]}>
        <AuthProvider>
          <Routes>
            <Route path="/interviews" element={<InterviewsPage />} />
            <Route path="/interviews/:sessionId" element={<InterviewDetailPage />} />
          </Routes>
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

const session = {
  id: "session-1",
  organization_id: "org-1",
  job_id: "job-1",
  job_title: "Backend Engineer",
  candidate_id: "candidate-1",
  candidate_name: "Synthetic Candidate",
  evaluation_configuration_id: "config-1",
  configuration_version: 2,
  candidate_profile_version_id: "profile-1",
  resume_version_number: 3,
  stage: "Technical screen",
  interview_type: "technical",
  difficulty: "standard",
  competency_ids: [],
  max_follow_up_questions: 3,
  status: "prepared",
  scheduled_at: null,
  timezone: "UTC",
  duration_minutes: 45,
  notes: null,
  created_by_id: "user-1",
  created_at: "2026-12-02T00:00:00Z",
  updated_at: "2026-12-02T00:00:00Z",
  completed_at: null,
  question_count: 0,
  approved_question_count: 0,
  has_active_consent: false,
};

describe("Interview Intelligence", () => {
  it("renders the empty dashboard and creates a session", async () => {
    let created = false;
    let submitted: Record<string, unknown> = {};
    vi.stubGlobal("fetch", vi.fn().mockImplementation(async (url: string, init?: RequestInit) => {
      if (url.endsWith("/interviews") && init?.method === "POST") {
        created = true;
        submitted = JSON.parse(String(init.body));
        return Response.json({ ...session, interviewers: [], consents: [], assessment_runs: [], questions: [] }, { status: 201 });
      }
      if (url.endsWith("/interviews")) return Response.json(created ? [session] : []);
      if (url.endsWith("/jobs/job-1/criteria")) return Response.json({ id: "config-1", job_id: "job-1", version: 1, checksum: "checksum", total_weight: 100, created_at: "2026-12-02T00:00:00Z", criteria: [{ id: "python-key", name: "Python", description: "Python delivery", category: "skill", weight: 100, normalized_weight: 100, is_required: true, terms: ["Python"], related_terms: [], minimum_years: null }] });
      if (url.endsWith("/jobs")) return Response.json([{ id: "job-1", title: "Backend Engineer" }]);
      if (url.endsWith("/candidates")) return Response.json([{ id: "candidate-1", display_name: "Synthetic Candidate", status: "completed", resume_version: 3, updated_at: "2026-12-02T00:00:00Z" }]);
      return Response.json({}, { status: 404 });
    }));

    renderRoute("/interviews");
    expect(await screen.findByText("No interview sessions yet")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Create your first session" }));
    fireEvent.change(await screen.findByLabelText("Job"), { target: { value: "job-1" } });
    fireEvent.change(screen.getByLabelText("Candidate"), { target: { value: "candidate-1" } });
    fireEvent.click(await screen.findByLabelText("Python"));
    fireEvent.change(screen.getByLabelText("Interview type"), { target: { value: "mixed" } });
    fireEvent.change(screen.getByLabelText("Difficulty"), { target: { value: "advanced" } });
    fireEvent.change(screen.getByLabelText("Maximum follow-up questions"), { target: { value: "2" } });
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Create session" }));
    expect(await screen.findByRole("status")).toHaveTextContent("Created Technical screen for Synthetic Candidate");
    expect(submitted).toMatchObject({
      interview_type: "mixed",
      difficulty: "advanced",
      competency_ids: ["python-key"],
      max_follow_up_questions: 2,
    });
  });

  it("generates, edits, approves questions and records consent", async () => {
    let hasConsent = false;
    let generated = false;
    let revision = 1;
    let approved = false;
    let submittedQuestion = "";
    const detail = () => ({
      ...session,
      question_count: generated ? 1 : 0,
      approved_question_count: approved ? 1 : 0,
      has_active_consent: hasConsent,
      interviewers: [{ id: "assignment-1", user_id: "user-1", full_name: "Recruiter One", email: "recruiter@example.test", assignment_role: "lead", assigned_at: "2026-12-02T00:00:00Z" }],
      consents: hasConsent ? [{ id: "consent-1", decision: "accepted", source: "recruiter_attested", notice_id: null, invitation_id: null, candidate_attested_at: null, notice_version: "phase-a-v1", confirmation_method: "documented verbal consent", consented_at: "2026-12-02T00:00:00Z", recorded_by: "user-1", revoked_at: null, revoked_by: null, revocation_reason: null }] : [],
      assessment_runs: [],
      questions: generated ? [{
        id: "question-1", assessment_run_id: "run-1", criterion_id: "criterion-1", criterion_name: "Python", question_type: "technical", source_gap_state: "demonstrated", supporting_evidence_ids: ["evidence-1"], purpose: "Verify Python experience", rationale: "Verify the resume evidence.", expected_evidence_type: "specific example", original_text: "Describe the Python work shown in your resume.", current_revision_number: revision,
        current_revision: { id: `revision-${revision}`, revision_number: revision, question_text: revision === 1 ? "Describe the Python work shown in your resume." : "Explain your Python contribution and its outcome.", status: approved ? "approved" : "proposed", change_note: revision === 1 ? "Deterministic generation" : "Make outcome explicit", edited_by_id: "user-1", created_at: "2026-12-02T00:00:00Z" },
        revisions: [{ id: "revision-1", revision_number: 1, question_text: "Describe the Python work shown in your resume.", status: "proposed", change_note: "Deterministic generation", edited_by_id: "user-1", created_at: "2026-12-02T00:00:00Z" }],
      }] : [],
    });
    vi.stubGlobal("fetch", vi.fn().mockImplementation(async (url: string, init?: RequestInit) => {
      if (url.endsWith("/questions/generate") && init?.method === "POST") generated = true;
      else if (url.endsWith("/consents") && init?.method === "POST") hasConsent = true;
      else if (url.includes("/questions/question-1") && init?.method === "PATCH") {
        const body = JSON.parse(String(init.body));
        if (body.status === "approved") approved = true;
        else { revision = 2; submittedQuestion = body.question_text; }
      }
      return Response.json(url.endsWith("/interviews/session-1") && !init?.method ? detail() : {});
    }));

    renderRoute("/interviews/session-1");
    expect(await screen.findByText(/Gemini is unavailable in this environment/i)).toBeInTheDocument();
    expect(screen.getByRole("option", { name: "Gemini" })).toBeDisabled();
    fireEvent.click(await screen.findByRole("button", { name: "Generate questions" }));
    expect((await screen.findAllByText("Describe the Python work shown in your resume.")).length).toBeGreaterThan(0);
    expect(screen.getByText("Supporting evidence (1)")).toBeInTheDocument();
    expect(screen.getByText("specific example")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Edit" }));
    fireEvent.change(screen.getByLabelText("Question"), { target: { value: "Explain your Python contribution and its outcome." } });
    fireEvent.click(screen.getByRole("button", { name: "Save revision" }));
    await waitFor(() => expect(submittedQuestion).toBe("Explain your Python contribution and its outcome."));
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    fireEvent.click(screen.getByRole("button", { name: "Approve" }));
    await waitFor(() => expect(screen.getByText("approved")).toBeInTheDocument());
    fireEvent.click(screen.getByRole("button", { name: "Record consent" }));
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Record consent" }));
    expect(await screen.findByText("Active consent recorded")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Mark ready" })).toBeEnabled();
  });
});
