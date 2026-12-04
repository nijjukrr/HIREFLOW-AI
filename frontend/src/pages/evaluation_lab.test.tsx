import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { vi, test, expect, beforeEach } from "vitest";
import { EvaluationLabPage } from "./EvaluationLabPage";

beforeEach(() => { vi.restoreAllMocks(); });

test("creates and displays a reproducible experiment", async () => {
  const experiment = { id: "exp-1", name: "Synthetic regression", description: "", objective: "Check safeguards", dataset_id: "evaluation-gold", dataset_version: "evaluation-gold-v1", providers: ["synthetic"], configuration: {}, created_at: new Date().toISOString(), runs: [] };
  let items: typeof experiment[] = [];
  vi.stubGlobal("fetch", vi.fn(async (_url: string, init?: RequestInit) => {
    if (init?.method === "POST") items = [experiment];
    return new Response(JSON.stringify(init?.method === "POST" ? experiment : items), { status: init?.method === "POST" ? 201 : 200, headers: { "Content-Type": "application/json" } });
  }));
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><EvaluationLabPage /></QueryClientProvider>);
  expect(await screen.findByText("No experiments yet")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Create experiment" }));
  fireEvent.change(screen.getByLabelText("Name"), { target: { value: "Synthetic regression" } });
  fireEvent.click(screen.getByRole("button", { name: "Create" }));
  await waitFor(() => expect(screen.getAllByText("Synthetic regression")).toHaveLength(2));
  expect(screen.getByText("evaluation-gold-v1")).toBeInTheDocument();
});
// @vitest-environment jsdom

import "@testing-library/jest-dom/vitest";
