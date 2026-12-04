// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { beforeEach, expect, test, vi } from "vitest";
import { ExecutionAuditPage } from "./ExecutionAuditPage";

beforeEach(() => vi.restoreAllMocks());
function renderPage() { render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><ExecutionAuditPage /></QueryClientProvider>); }

test("renders empty execution history without fabricating records", async () => {
  vi.stubGlobal("fetch", vi.fn(async (url: string) => new Response(JSON.stringify(url.includes("summary") ? { total: 0, queued: 0, running: 0, succeeded: 0, failed: 0, retrying: 0, cancelled: 0 } : { items: [], total: 0, limit: 25, offset: 0 }), { status: 200, headers: { "Content-Type": "application/json" } })));
  renderPage(); expect(await screen.findByText("No observed executions")).toBeInTheDocument(); expect(screen.getByText(/only after an instrumented workflow actually runs/i)).toBeInTheDocument();
});

test("renders a sanitized failure and timeline", async () => {
  const item = { id: "exec-1", workflow_type: "evaluation_experiment", workflow_name: "Evaluation Lab benchmark", status: "failed", actor_type: "user", actor_id: "user-1", related_entities: { run_id: "run-1" }, correlation_id: "req-1", parent_execution_id: null, retry_count: 0, provider_name: "bge", model_name: null, failure_category: "model_execution", error_summary: "Model dependency unavailable", started_at: new Date().toISOString(), completed_at: new Date().toISOString(), duration_ms: 12, created_at: new Date().toISOString(), events: [{ id: "event-1", event_type: "failed", actor_type: "user", actor_id: "user-1", attempt: 0, safe_details: {}, created_at: new Date().toISOString() }] };
  vi.stubGlobal("fetch", vi.fn(async (url: string) => new Response(JSON.stringify(url.includes("summary") ? { total: 1, queued: 0, running: 0, succeeded: 0, failed: 1, retrying: 0, cancelled: 0 } : { items: [item], total: 1, limit: 25, offset: 0 }), { status: 200, headers: { "Content-Type": "application/json" } })));
  renderPage(); const button = await screen.findByRole("button", { name: /Evaluation Lab benchmark/ }); button.click(); expect(await screen.findByText("Model dependency unavailable")).toBeInTheDocument(); expect(screen.getByText("Recorded timeline")).toBeInTheDocument();
});
