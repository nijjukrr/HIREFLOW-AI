// @vitest-environment jsdom

import "@testing-library/jest-dom/vitest";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { InterviewSummarySection } from "../components/InterviewSummarySection";

afterEach(() => {
  cleanup();
  localStorage.clear();
  vi.restoreAllMocks();
});

function renderSection(hasActiveConsent = true) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <InterviewSummarySection
        sessionId="session-1"
        hasActiveConsent={hasActiveConsent}
        geminiAvailable={false}
      />
    </QueryClientProvider>,
  );
}

const basePayload = {
  overview: {
    total_questions: 2,
    direct_evidence: 1,
    related_evidence: 0,
    requires_human_verification: 0,
    not_evidenced: 1,
  },
  question_summaries: [
    {
      finding_id: "f-1",
      question_id: "q-1",
      question_text: "Describe your Python API experience.",
      criterion_id: "c-1",
      criterion_name: "Python",
      effective_state: "direct_evidence",
      original_state: "direct_evidence",
      summary: "Direct evidence from candidate answer.",
      matched_terms: ["Python"],
      matched_related_terms: [],
      missing_terms: [],
      segments: [
        {
          segment_id: "seg-1",
          start_seconds: 1.0,
          end_seconds: 4.5,
          text: "I built production APIs with Python.",
        },
      ],
      review_ids: [],
    },
  ],
  criterion_coverage: [],
  unresolved_and_followups: [
    {
      finding_id: "f-2",
      question_id: "q-2",
      criterion_name: "Kubernetes",
      effective_state: "not_evidenced",
      follow_up_prompt: "Clarify 'Kubernetes' directly with the candidate.",
    },
  ],
};

function makeSummary(overrides: Record<string, unknown> = {}) {
  return {
    session_id: "session-1",
    has_active_consent: true,
    disclaimer:
      "Structured interview summary for human review only. Does not rank, score, or reject candidates.",
    summary: {
      id: "sum-1",
      answer_evidence_run_id: "run-1",
      engine_version: "interview-summary-v1",
      input_checksum: "in-1",
      output_checksum: "out-1",
      requested_provider: "deterministic",
      provider_name: "deterministic",
      model_name: "deterministic-summary-v1",
      prompt_template_version: "interview-summary-v1",
      output_schema_version: "interview-summary-v1",
      validation_status: "valid",
      latency_ms: 4,
      fallback_reason: null,
      is_stale: false,
      current_revision_number: 1,
      current_revision: {
        id: "rev-1",
        revision_number: 1,
        summary_text: "Interview summary across 2 question(s): 1 direct evidence, 1 not evidenced.",
        structured_payload: basePayload,
        status: "proposed",
        change_note: "Initial summary",
        edited_by: "user-1",
        created_at: "2026-12-02T12:00:00Z",
      },
      revisions: [
        {
          id: "rev-1",
          revision_number: 1,
          summary_text: "Interview summary across 2 question(s): 1 direct evidence, 1 not evidenced.",
          structured_payload: basePayload,
          status: "proposed",
          change_note: "Initial summary",
          edited_by: "user-1",
          created_at: "2026-12-02T12:00:00Z",
        },
      ],
      redacted_at: null,
      redaction_reason: null,
      created_at: "2026-12-02T12:00:00Z",
      ...overrides,
    },
  };
}

describe("InterviewSummarySection", () => {
  it("generates, edits, approves, and shows revision history", async () => {
    let state: ReturnType<typeof makeSummary> | { session_id: string; has_active_consent: boolean; disclaimer: string; summary: null } = {
      session_id: "session-1",
      has_active_consent: true,
      disclaimer:
        "Structured interview summary for human review only. Does not rank, score, or reject candidates.",
      summary: null,
    };

    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const method = init?.method ?? "GET";
      if (url.endsWith("/summary") && method === "GET") {
        return new Response(JSON.stringify(state), { status: 200 });
      }
      if (url.endsWith("/summary/generate") && method === "POST") {
        state = makeSummary();
        return new Response(JSON.stringify(state), { status: 201 });
      }
      if (url.endsWith("/summary") && method === "PATCH") {
        const body = JSON.parse(String(init?.body ?? "{}")) as {
          summary_text?: string;
          status?: "proposed" | "approved";
          change_note?: string;
        };
        const prev = (state as ReturnType<typeof makeSummary>).summary;
        const nextNum = prev.current_revision_number + 1;
        const nextRev = {
          ...prev.current_revision,
          id: `rev-${nextNum}`,
          revision_number: nextNum,
          summary_text: body.summary_text ?? prev.current_revision.summary_text,
          status: body.status ?? prev.current_revision.status,
          change_note: body.change_note ?? null,
        };
        state = makeSummary({
          current_revision_number: nextNum,
          current_revision: nextRev,
          revisions: [...prev.revisions, nextRev],
        });
        return new Response(JSON.stringify(state), { status: 200 });
      }
      return new Response("Not found", { status: 404 });
    });
    vi.stubGlobal("fetch", fetchMock);

    renderSection(true);

    await screen.findByText(/No interview summary generated yet/i);
    fireEvent.click(screen.getByRole("button", { name: /Generate summary/i }));

    await screen.findByText(/Interview summary across 2 question/i);
    expect(screen.getByText(/I built production APIs with Python\./i)).toBeInTheDocument();
    expect(screen.getByText(/No criterion coverage is available/i)).toBeInTheDocument();

    // Edit summary
    fireEvent.click(screen.getByRole("button", { name: /Edit summary/i }));
    fireEvent.change(screen.getByLabelText(/Summary narrative/i), {
      target: { value: "Edited summary with verified Python quote." },
    });
    fireEvent.change(screen.getByLabelText(/Change note/i), {
      target: { value: "Panel clarification" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Save revision/i }));

    await screen.findByText("Edited summary with verified Python quote.");
    expect(screen.getByText("Revision #2")).toBeInTheDocument();

    // Approve summary
    fireEvent.click(screen.getByRole("button", { name: /Approve summary/i }));
    await screen.findByText("Approved");
    expect(screen.getByText("Revision #3")).toBeInTheDocument();

    // Toggle revision history
    fireEvent.click(screen.getByRole("button", { name: /History \(3\)/i }));
    expect(screen.getByText("Revision History")).toBeInTheDocument();
    expect(screen.getByText(/Panel clarification/i)).toBeInTheDocument();
  });

  it("shows stale warning and refreshes summary on click", async () => {
    let stale = true;
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const method = init?.method ?? "GET";
      if (url.endsWith("/summary") && method === "GET") {
        return new Response(JSON.stringify(makeSummary({ is_stale: stale })), { status: 200 });
      }
      if (url.endsWith("/summary/generate") && method === "POST") {
        stale = false;
        return new Response(JSON.stringify(makeSummary({ is_stale: false })), { status: 201 });
      }
      return new Response("Not found", { status: 404 });
    });
    vi.stubGlobal("fetch", fetchMock);

    renderSection(true);
    await screen.findByText(/Summary may be out of date/i);
    fireEvent.click(screen.getByRole("button", { name: /Refresh summary/i }));

    await waitFor(() => {
      expect(screen.queryByText(/Summary may be out of date/i)).not.toBeInTheDocument();
    });
  });

  it("renders redacted state when consent is revoked", async () => {
    const redacted = makeSummary({
      redacted_at: "2026-12-02T12:30:00Z",
      redaction_reason: "Consent revoked",
      current_revision: {
        id: "rev-1",
        revision_number: 1,
        summary_text: "[REDACTED]",
        structured_payload: {},
        status: "redacted",
        change_note: "Redacted",
        edited_by: "user-1",
        created_at: "2026-12-02T12:00:00Z",
      },
    });
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => new Response(JSON.stringify(redacted), { status: 200 })),
    );

    renderSection(false);
    await screen.findByText("Summary redacted");
    expect(screen.getByText(/\[REDACTED\] — Consent revoked/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Edit summary/i })).not.toBeInTheDocument();
  });

  it("shows summary load errors instead of an empty state", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        new Response(JSON.stringify({ detail: "Summary service unavailable" }), { status: 503 }),
      ),
    );

    renderSection(true);
    expect(await screen.findByRole("alert")).toHaveTextContent("Summary service unavailable");
    expect(screen.queryByText(/No interview summary generated yet/i)).not.toBeInTheDocument();
  });

  it("renders criterion coverage for every supported evidence state", async () => {
    const payload = {
      ...basePayload,
      question_summaries: [
        ...basePayload.question_summaries,
        {
          ...basePayload.question_summaries[0],
          finding_id: "f-2",
          criterion_id: "c-2",
          criterion_name: "Containers",
          effective_state: "related_evidence",
          matched_terms: [],
          matched_related_terms: ["Docker"],
          segments: [
            {
              segment_id: "seg-related",
              start_seconds: 5,
              end_seconds: 9,
              text: "I used Docker containers.",
            },
          ],
        },
      ],
      criterion_coverage: [
        { criterion_id: "c-1", criterion_name: "Python", states: ["direct_evidence"], segment_count: 1 },
        { criterion_id: "c-2", criterion_name: "Containers", states: ["related_evidence"], segment_count: 1 },
        { criterion_id: "c-3", criterion_name: "Architecture", states: ["requires_human_verification"], segment_count: 0 },
        { criterion_id: "c-4", criterion_name: "Terraform", states: ["not_evidenced"], segment_count: 0 },
      ],
    };
    const response = makeSummary({
      current_revision: {
        ...makeSummary().summary.current_revision,
        structured_payload: payload,
      },
    });
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => new Response(JSON.stringify(response), { status: 200 })),
    );

    renderSection(true);
    expect(await screen.findByText("Criterion-wise Evidence Coverage")).toBeInTheDocument();
    expect(screen.getAllByText("Direct evidence", { selector: ".summary-state-badge" })).not.toHaveLength(0);
    expect(screen.getAllByText("Related evidence", { selector: ".summary-state-badge" })).not.toHaveLength(0);
    expect(screen.getByText("Requires human verification", { selector: ".summary-state-badge" })).toBeInTheDocument();
    expect(screen.getByText("Not evidenced", { selector: ".summary-state-badge" })).toBeInTheDocument();
    expect(screen.getByText(/Related evidence: Docker/i)).toBeInTheDocument();
    expect(screen.getByText(/seg-related/)).toBeInTheDocument();
    expect(screen.getAllByText(/\[5\.0s–9\.0s\]/)).not.toHaveLength(0);
    expect(screen.getAllByText(/No supporting transcript reference/i)).toHaveLength(2);
  });

});
