// @vitest-environment jsdom

import "@testing-library/jest-dom/vitest";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "../lib/auth";
import { AuthPage } from "./AuthPage";
import { EvaluationDetailPage } from "./EvaluationDetailPage";
import { EvaluationsPage } from "./EvaluationsPage";
import { JobsPage } from "./JobsPage";

afterEach(() => {
  cleanup();
  localStorage.clear();
  vi.restoreAllMocks();
});

function renderWithProviders(ui: React.ReactNode, initialEntries = ["/"]) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={initialEntries}>
        <AuthProvider>{ui}</AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("Milestone 1 frontend reliability", () => {
  it("renders AuthPage validation messages and backend login errors", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ detail: "Invalid email or password" }), {
          status: 401,
          headers: { "Content-Type": "application/json" },
        }),
      ),
    );

    renderWithProviders(<AuthPage mode="register" />, ["/register"]);
    fireEvent.click(screen.getByRole("button", { name: /Create workspace/i }));
    expect(await screen.findByText("Enter your name")).toBeInTheDocument();
    expect(screen.getByText("Enter your organization")).toBeInTheDocument();

    cleanup();
    renderWithProviders(<AuthPage mode="login" />, ["/login"]);
    fireEvent.change(screen.getByPlaceholderText("you@company.com"), {
      target: { value: "user@example.com" },
    });
    fireEvent.change(screen.getByPlaceholderText("Your password"), {
      target: { value: "wrong-password" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Sign in/i }));
    expect(await screen.findByText("Invalid email or password")).toBeInTheDocument();
  });

  it("clears expired JWT on 401 without redirect loop when already on /login", async () => {
    localStorage.setItem("hireflow_token", "expired-token");
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ detail: "Token expired" }), {
          status: 401,
          headers: { "Content-Type": "application/json" },
        }),
      ),
    );

    renderWithProviders(
      <Routes>
        <Route path="/login" element={<AuthPage mode="login" />} />
      </Routes>,
      ["/login"],
    );

    await waitFor(() => {
      expect(localStorage.getItem("hireflow_token")).toBeNull();
    });
  });

  it("renders JobsPage validation errors and success feedback", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation(async (_url: string, init?: RequestInit) => {
        if (init?.method === "POST") {
          return new Response(
            JSON.stringify({
              id: "job-1",
              title: "Staff Backend Engineer",
              location: "Remote",
              description: "Build reliable Python and FastAPI services for HireFlow.",
              status: "open",
              created_at: "2026-12-01T00:00:00Z",
              updated_at: "2026-12-01T00:00:00Z",
            }),
            { status: 201, headers: { "Content-Type": "application/json" } },
          );
        }
        return new Response(JSON.stringify([]), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }),
    );

    renderWithProviders(<JobsPage />, ["/jobs?new=true"]);
    const dialog = screen.getByRole("dialog");
    fireEvent.click(within(dialog).getByRole("button", { name: "Create job" }));
    expect(await screen.findByText("Job title must be at least 2 characters")).toBeInTheDocument();
    expect(screen.getByText("Description must be at least 20 characters")).toBeInTheDocument();

    fireEvent.change(screen.getByPlaceholderText("Senior Platform Engineer"), {
      target: { value: "Staff Backend Engineer" },
    });
    fireEvent.change(screen.getByPlaceholderText(/Describe the role/i), {
      target: { value: "Build reliable Python and FastAPI services for HireFlow." },
    });
    fireEvent.click(within(dialog).getByRole("button", { name: "Create job" }));
    expect(await screen.findByRole("status")).toHaveTextContent('Created job "Staff Backend Engineer".');
  });

  it("navigates via React Router, deduplicates compare candidates, and handles compare.isError", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation(async (url: string, init?: RequestInit) => {
        if (url.endsWith("/jobs")) {
          return new Response(JSON.stringify([{ id: "job-1", title: "Backend Engineer" }]), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          });
        }
        if (url.endsWith("/candidates")) {
          return new Response(
            JSON.stringify([
              { id: "cand-1", display_name: "Ada Lovelace", status: "completed", resume_version: 1, updated_at: "2026-12-01T00:00:00Z" },
              { id: "cand-2", display_name: "Grace Hopper", status: "completed", resume_version: 1, updated_at: "2026-12-01T00:00:00Z" },
            ]),
            { status: 200, headers: { "Content-Type": "application/json" } },
          );
        }
        if (url.endsWith("/evaluations") && (!init?.method || init.method === "GET")) {
          return new Response(
            JSON.stringify([
              { id: "eval-1", job_id: "job-1", candidate_id: "cand-1", candidate_name: "Ada Lovelace", total_score: 90, evidence_coverage: 1, criteria_version: 1, created_at: "2026-12-01T00:00:00Z" },
              { id: "eval-2", job_id: "job-1", candidate_id: "cand-1", candidate_name: "Ada Lovelace", total_score: 92, evidence_coverage: 1, criteria_version: 2, created_at: "2026-12-01T01:00:00Z" },
              { id: "eval-3", job_id: "job-1", candidate_id: "cand-2", candidate_name: "Grace Hopper", total_score: 88, evidence_coverage: 1, criteria_version: 2, created_at: "2026-12-01T01:00:00Z" },
            ]),
            { status: 200, headers: { "Content-Type": "application/json" } },
          );
        }
        if (url.endsWith("/evaluations") && init?.method === "POST") {
          return new Response(JSON.stringify({ id: "eval-new" }), {
            status: 201,
            headers: { "Content-Type": "application/json" },
          });
        }
        if (url.endsWith("/evaluations/compare")) {
          return new Response(JSON.stringify({ detail: "Comparison failed" }), {
            status: 400,
            headers: { "Content-Type": "application/json" },
          });
        }
        return new Response(JSON.stringify({}), { status: 404 });
      }),
    );

    renderWithProviders(
      <Routes>
        <Route path="/evaluations" element={<EvaluationsPage />} />
        <Route path="/evaluations/:evaluationId" element={<div>Evaluation Detail Route</div>} />
      </Routes>,
      ["/evaluations"],
    );

    const jobSelect = await screen.findByLabelText("Job");
    await waitFor(() => expect(screen.getByRole("option", { name: "Backend Engineer" })).toBeInTheDocument());
    fireEvent.change(jobSelect, { target: { value: "job-1" } });

    const checkboxes = await screen.findAllByRole("checkbox");
    expect(checkboxes).toHaveLength(2);

    fireEvent.click(checkboxes[0]);
    fireEvent.click(checkboxes[1]);
    fireEvent.click(screen.getByRole("button", { name: /Compare selected/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Comparison failed");

    fireEvent.change(screen.getByLabelText("Candidate"), { target: { value: "cand-1" } });
    fireEvent.click(screen.getByRole("button", { name: /Evaluate/i }));
    expect(await screen.findByText("Evaluation Detail Route")).toBeInTheDocument();
  });

  it("resets review modal state, supports Escape, and renders corrected_state and reviewer_id", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            id: "eval-1",
            job_id: "job-1",
            job_title: "Backend Engineer",
            candidate_id: "cand-1",
            candidate_name: "Ada Lovelace",
            criteria_version: 1,
            criteria_checksum: "abc",
            engine_version: "evidence-evaluator-v1",
            embedding_model: "BAAI/bge-small-en-v1.5",
            total_score: 85,
            evidence_coverage: 1,
            latency_ms: 12,
            quality_metrics: {},
            created_at: "2026-12-01T00:00:00Z",
            assessments: [
              {
                id: "assess-1",
                criterion_id: "crit-1",
                criterion_name: "Python",
                criterion_description: "Python experience",
                category: "skill",
                weight: 50,
                normalized_weight: 50,
                is_required: true,
                original_state: "demonstrated",
                original_score: 100,
                effective_state: "partially_demonstrated",
                effective_score: 50,
                uncertainty: 0.1,
                explanation: "Matched Python.",
                match_method: "exact",
                semantic_similarity: 0.9,
                evidence: [],
                reviews: [
                  {
                    id: "rev-1",
                    reviewer_id: "user-99",
                    corrected_state: "partially_demonstrated",
                    corrected_score: 50,
                    marked_for_verification: false,
                    comment: "Needs deeper systems check",
                    created_at: "2026-12-01T00:00:00Z",
                  },
                ],
              },
              {
                id: "assess-2",
                criterion_id: "crit-2",
                criterion_name: "FastAPI",
                criterion_description: "FastAPI experience",
                category: "skill",
                weight: 50,
                normalized_weight: 50,
                is_required: false,
                original_state: "not_evidenced",
                original_score: null,
                effective_state: "not_evidenced",
                effective_score: null,
                uncertainty: 1,
                explanation: "Not found.",
                match_method: "none",
                semantic_similarity: null,
                evidence: [],
                reviews: [],
              },
            ],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        ),
      ),
    );

    renderWithProviders(
      <Routes>
        <Route path="/evaluations/:evaluationId" element={<EvaluationDetailPage />} />
      </Routes>,
      ["/evaluations/eval-1"],
    );

    expect(await screen.findByText(/\[partially demonstrated\] Needs deeper systems check/i)).toBeInTheDocument();
    expect(screen.getByText(/Reviewer user-99/i)).toBeInTheDocument();

    const reviewButtons = screen.getAllByRole("button", { name: /Review or correct/i });
    fireEvent.click(reviewButtons[0]);
    const dialog = screen.getByRole("dialog");
    expect(dialog).toHaveAttribute("aria-modal", "true");

    fireEvent.change(screen.getByLabelText("Review comment"), {
      target: { value: "Stale comment" },
    });
    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();

    fireEvent.click(reviewButtons[1]);
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(screen.getByLabelText("Review comment")).toHaveValue("");
  });
});
