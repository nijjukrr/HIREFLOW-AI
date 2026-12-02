// @vitest-environment jsdom

import "@testing-library/jest-dom/vitest";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { InterviewAnswerEvidenceSection } from "../components/InterviewAnswerEvidenceSection";

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe("InterviewAnswerEvidenceSection", () => {
  it("runs analysis, renders findings with timestamps, and records reviewer decisions", async () => {
    const user = userEvent.setup();
    let analyzed = false;
    let reviewed = false;

    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation(async (url: string, init?: RequestInit) => {
        if (url.endsWith("/answer-evidence/analyze") && init?.method === "POST") {
          analyzed = true;
          return new Response(JSON.stringify({ id: "run-1" }), {
            status: 201,
            headers: { "Content-Type": "application/json" },
          });
        }
        if (url.includes("/answer-evidence/findings/f-1/reviews") && init?.method === "POST") {
          reviewed = true;
          return new Response(JSON.stringify({ id: "rev-1" }), {
            status: 201,
            headers: { "Content-Type": "application/json" },
          });
        }
        if (url.endsWith("/answer-evidence")) {
          return new Response(
            JSON.stringify({
              session_id: "sess-1",
              has_active_consent: true,
              disclaimer: "Answer evidence analysis is decision-support only.",
              run: analyzed
                ? {
                    id: "run-1",
                    engine_version: "answer-evidence-v1",
                    input_checksum: "abc",
                    output_checksum: "def",
                    requested_provider: "deterministic",
                    provider_name: "deterministic",
                    model_name: "rules-v1",
                    prompt_template_version: "answer-evidence-v1",
                    output_schema_version: "answer-findings-v1",
                    validation_status: "valid",
                    latency_ms: 8,
                    fallback_reason: null,
                    created_at: "2026-12-02T00:00:00Z",
                  }
                : null,
              findings: analyzed
                ? [
                    {
                      id: "f-1",
                      question_id: "q-1",
                      question_text: "Describe your Python work.",
                      criterion_id: "c-1",
                      criterion_name: "Python",
                      original_state: "direct_evidence",
                      effective_state: reviewed ? "related_evidence" : "direct_evidence",
                      summary: "Direct term match (Python) in approved transcript segments.",
                      matched_terms: ["Python"],
                      matched_related_terms: [],
                      missing_terms: [],
                      similarity: 0.72,
                      uncertainty: 0.15,
                      segments: [
                        {
                          segment_id: "seg-1",
                          start_seconds: 1.5,
                          end_seconds: 6.0,
                          text: "I built FastAPI services in Python.",
                        },
                      ],
                      redacted_at: null,
                      reviews: reviewed
                        ? [
                            {
                              id: "rev-1",
                              reviewer_id: "user-2",
                              decision: "corrected",
                              corrected_state: "related_evidence",
                              corrected_summary: null,
                              comment: "Mostly scripting rather than systems",
                              created_at: "2026-12-02T00:00:00Z",
                            },
                          ]
                        : [],
                    },
                  ]
                : [],
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          );
        }
        return new Response(JSON.stringify({}), { status: 404 });
      }),
    );

    const queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
    });
    const invalidateSpy = vi.spyOn(queryClient, "invalidateQueries");
    render(
      <QueryClientProvider client={queryClient}>
        <InterviewAnswerEvidenceSection
          sessionId="sess-1"
          hasActiveConsent={true}
          geminiAvailable={false}
        />
      </QueryClientProvider>,
    );

    expect(await screen.findByText(/No answer evidence analyzed yet/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Analyze answer evidence/i }));
    expect(await screen.findByText(/I built FastAPI services in Python/i)).toBeInTheDocument();
    expect(screen.getByText(/\[1\.5s – 6\.0s\]/)).toBeInTheDocument();

    const reviewTrigger = screen.getByRole("button", { name: /Review finding/i });
    fireEvent.click(reviewTrigger);
    const dialog = screen.getByRole("dialog");
    expect(dialog).toHaveAttribute("aria-modal", "true");
    await waitFor(() => expect(screen.getByLabelText("Decision")).toHaveFocus());

    screen.getByRole("button", { name: /Record decision/i }).focus();
    await user.tab();
    expect(screen.getByLabelText("Decision")).toHaveFocus();
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    await waitFor(() => expect(reviewTrigger).toHaveFocus());

    fireEvent.click(reviewTrigger);
    await waitFor(() => expect(screen.getByLabelText("Decision")).toHaveFocus());

    fireEvent.change(screen.getByLabelText("Decision"), { target: { value: "corrected" } });
    fireEvent.change(screen.getByLabelText("Corrected state"), {
      target: { value: "related_evidence" },
    });
    fireEvent.change(screen.getByLabelText("Review comment"), {
      target: { value: "Mostly scripting rather than systems" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Record decision/i }));

    await waitFor(() =>
      expect(screen.getByText(/Mostly scripting rather than systems/i)).toBeInTheDocument(),
    );
    expect(invalidateSpy).toHaveBeenCalledWith({
      queryKey: ["interview-summary", "sess-1"],
    });
  });

  it("does not invalidate the summary when a review request fails", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        if (url.includes("/findings/f-1/reviews") && init?.method === "POST") {
          return new Response(JSON.stringify({ detail: "Review could not be recorded" }), {
            status: 503,
            headers: { "Content-Type": "application/json" },
          });
        }
        return new Response(
          JSON.stringify({
            session_id: "sess-1",
            has_active_consent: true,
            disclaimer: "Decision support only.",
            run: { id: "run-1", engine_version: "answer-evidence-v1" },
            findings: [
              {
                id: "f-1",
                question_id: "q-1",
                question_text: "Describe your Python work.",
                criterion_id: "c-1",
                criterion_name: "Python",
                original_state: "direct_evidence",
                effective_state: "direct_evidence",
                summary: "Direct evidence.",
                matched_terms: ["Python"],
                matched_related_terms: [],
                missing_terms: [],
                similarity: 0.8,
                uncertainty: 0.1,
                segments: [],
                redacted_at: null,
                reviews: [],
              },
            ],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }),
    );
    const queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
    });
    const invalidateSpy = vi.spyOn(queryClient, "invalidateQueries");
    render(
      <QueryClientProvider client={queryClient}>
        <InterviewAnswerEvidenceSection
          sessionId="sess-1"
          hasActiveConsent={true}
          geminiAvailable={false}
        />
      </QueryClientProvider>,
    );

    const trigger = await screen.findByRole("button", { name: /Review finding/i });
    fireEvent.click(trigger);
    fireEvent.change(screen.getByLabelText("Review comment"), {
      target: { value: "This request should fail" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Record decision/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Review could not be recorded");
    expect(invalidateSpy).not.toHaveBeenCalledWith({
      queryKey: ["interview-summary", "sess-1"],
    });
  });
});
