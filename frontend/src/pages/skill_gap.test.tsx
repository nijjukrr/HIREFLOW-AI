// @vitest-environment jsdom

import "@testing-library/jest-dom/vitest";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "../lib/auth";
import { SkillGapPage } from "./SkillGapPage";

afterEach(() => {
  cleanup();
  localStorage.clear();
  vi.restoreAllMocks();
});

function renderSkillGaps(initialEntry = "/skill-gaps?jobId=job-1&candidateId=cand-1") {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[initialEntry]}>
        <AuthProvider>
          <Routes>
            <Route path="/skill-gaps" element={<SkillGapPage />} />
          </Routes>
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("SkillGapPage", () => {
  it("renders grouped skill gaps, stale warning, evidence snippets, and recruiter review", async () => {
    let reviewPosted = false;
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
            JSON.stringify([{ id: "cand-1", display_name: "Ada Lovelace", status: "completed", resume_version: 1, updated_at: "2026-12-01T00:00:00Z" }]),
            { status: 200, headers: { "Content-Type": "application/json" } },
          );
        }
        if (url.includes("/skill-gaps?")) {
          return new Response(
            JSON.stringify({
              evaluation_id: "eval-1",
              job_id: "job-1",
              job_title: "Backend Engineer",
              candidate_id: "cand-1",
              candidate_name: "Ada Lovelace",
              criteria_version: 1,
              latest_criteria_version: 2,
              resume_version_id: "rv-1",
              engine_version: "evidence-evaluator-v1",
              embedding_model: "BAAI/bge-small-en-v1.5",
              is_stale: true,
              stale_reason: "Criteria updated from v1 to v2.",
              disclaimer: "Not evidenced does not prove absence.",
              summary: {
                demonstrated: 1,
                partially_demonstrated: 0,
                requires_human_verification: reviewPosted ? 1 : 0,
                not_evidenced: reviewPosted ? 0 : 1,
                required_gaps_count: 1,
                total_requirements: 2,
              },
              groups: {
                demonstrated: [
                  {
                    assessment_id: "a-1",
                    criterion_id: "c-1",
                    criterion_name: "Python",
                    criterion_description: "Python",
                    category: "skill",
                    weight: 50,
                    normalized_weight: 50,
                    is_required: true,
                    original_state: "demonstrated",
                    effective_state: "demonstrated",
                    uncertainty: 0.1,
                    semantic_similarity: 0.9,
                    match_method: "exact",
                    explanation: "Matched Python.",
                    matched_terms: ["Python"],
                    matched_related_terms: [],
                    missing_terms: [],
                    evidence: [
                      {
                        id: "ev-1",
                        resume_version_id: "rv-1",
                        field_path: "skills[0]",
                        page_number: 1,
                        snippet: "Python and FastAPI",
                        start_offset: 0,
                        end_offset: 18,
                        match_type: "exact",
                        similarity: 0.9,
                      },
                    ],
                    reviews: [],
                  },
                ],
                partially_demonstrated: [],
                requires_human_verification: reviewPosted
                  ? [
                      {
                        assessment_id: "a-2",
                        criterion_id: "c-2",
                        criterion_name: "Kubernetes",
                        criterion_description: "K8s",
                        category: "skill",
                        weight: 50,
                        normalized_weight: 50,
                        is_required: true,
                        original_state: "not_evidenced",
                        effective_state: "requires_human_verification",
                        uncertainty: 1,
                        semantic_similarity: null,
                        match_method: "none",
                        explanation: "Not found.",
                        matched_terms: [],
                        matched_related_terms: [],
                        missing_terms: ["Kubernetes"],
                        evidence: [],
                        reviews: [
                          {
                            id: "rev-1",
                            reviewer_id: "user-1",
                            corrected_state: "requires_human_verification",
                            corrected_score: null,
                            marked_for_verification: true,
                            comment: "Check in interview",
                            created_at: "2026-12-01T00:00:00Z",
                          },
                        ],
                      },
                    ]
                  : [],
                not_evidenced: reviewPosted
                  ? []
                  : [
                      {
                        assessment_id: "a-2",
                        criterion_id: "c-2",
                        criterion_name: "Kubernetes",
                        criterion_description: "K8s",
                        category: "skill",
                        weight: 50,
                        normalized_weight: 50,
                        is_required: true,
                        original_state: "not_evidenced",
                        effective_state: "not_evidenced",
                        uncertainty: 1,
                        semantic_similarity: null,
                        match_method: "none",
                        explanation: "Not found.",
                        matched_terms: [],
                        matched_related_terms: [],
                        missing_terms: ["Kubernetes"],
                        evidence: [],
                        reviews: [],
                      },
                    ],
              },
              created_at: "2026-12-01T00:00:00Z",
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          );
        }
        if (url.includes("/reviews") && init?.method === "POST") {
          reviewPosted = true;
          return new Response(JSON.stringify({ id: "rev-1" }), {
            status: 201,
            headers: { "Content-Type": "application/json" },
          });
        }
        return new Response(JSON.stringify({}), { status: 404 });
      }),
    );

    renderSkillGaps();

    expect(await screen.findByText("Evaluation is stale")).toBeInTheDocument();
    expect(screen.getByText("Matched: Python")).toBeInTheDocument();
    expect(screen.getByText("Not evidenced: Kubernetes")).toBeInTheDocument();
    expect(screen.getByText(/Python and FastAPI/i)).toBeInTheDocument();

    const reviewButtons = screen.getAllByRole("button", { name: /Review or correct/i });
    fireEvent.click(reviewButtons[0]);
    const dialog = screen.getByRole("dialog");
    expect(dialog).toHaveAttribute("aria-modal", "true");
    fireEvent.change(screen.getByLabelText("Corrected state"), {
      target: { value: "requires_human_verification" },
    });
    fireEvent.change(screen.getByLabelText("Review comment"), {
      target: { value: "Check in interview" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Record review" }));

    await waitFor(() => expect(screen.getByText(/Check in interview/i)).toBeInTheDocument());
  });
});
