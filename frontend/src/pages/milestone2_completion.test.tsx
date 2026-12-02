// @vitest-environment jsdom

import "@testing-library/jest-dom/vitest";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "../lib/auth";
import { CandidatesPage } from "./CandidatesPage";
import { DashboardPage } from "./DashboardPage";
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

describe("Milestone 2 core product completion", () => {
  it("renders DashboardPage loading, error/retry, and empty states", async () => {
    let jobsAttempt = 0;
    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation(async (url: string) => {
        if (url.endsWith("/jobs")) {
          jobsAttempt += 1;
          if (jobsAttempt === 1) {
            return new Response(JSON.stringify({ detail: "Jobs service unavailable" }), {
              status: 503,
              headers: { "Content-Type": "application/json" },
            });
          }
          return new Response(JSON.stringify([]), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          });
        }
        return new Response(JSON.stringify([]), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }),
    );

    renderWithProviders(<DashboardPage />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Jobs service unavailable");

    fireEvent.click(screen.getAllByRole("button", { name: "Retry" })[0]);
    expect(await screen.findByText("Your hiring workspace is ready")).toBeInTheDocument();
  });

  it("supports job edit, status update, and delete confirmation", async () => {
    let jobsList = [
      {
        id: "job-1",
        title: "Backend Engineer",
        location: "Remote",
        description: "Build Python and FastAPI APIs with PostgreSQL.",
        status: "open",
        created_at: "2026-12-01T00:00:00Z",
        updated_at: "2026-12-01T00:00:00Z",
      },
    ];

    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation(async (url: string, init?: RequestInit) => {
        if (url.endsWith("/jobs") && (!init?.method || init.method === "GET")) {
          return new Response(JSON.stringify(jobsList), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          });
        }
        if (url.endsWith("/jobs/job-1") && init?.method === "PATCH") {
          const patch = JSON.parse(String(init.body));
          jobsList = [{ ...jobsList[0], ...patch }];
          return new Response(JSON.stringify(jobsList[0]), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          });
        }
        if (url.endsWith("/jobs/job-1") && init?.method === "DELETE") {
          jobsList = [];
          return new Response(null, { status: 204 });
        }
        return new Response(JSON.stringify({}), { status: 404 });
      }),
    );

    renderWithProviders(<JobsPage />, ["/jobs"]);
    expect(await screen.findByText("Backend Engineer")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Edit Backend Engineer" }));
    const editDialog = screen.getByRole("dialog");
    fireEvent.change(within(editDialog).getByLabelText("Status"), {
      target: { value: "paused" },
    });
    fireEvent.change(within(editDialog).getByLabelText("Job title"), {
      target: { value: "Senior Backend Engineer" },
    });
    fireEvent.click(within(editDialog).getByRole("button", { name: "Save changes" }));

    expect(await screen.findByRole("status")).toHaveTextContent('Updated job "Senior Backend Engineer".');

    fireEvent.click(screen.getByRole("button", { name: "Delete Senior Backend Engineer" }));
    const deleteDialog = screen.getByRole("dialog");
    expect(deleteDialog).toHaveTextContent("Delete Senior Backend Engineer?");
    fireEvent.click(within(deleteDialog).getByRole("button", { name: "Confirm delete" }));

    expect(await screen.findByRole("status")).toHaveTextContent('Deleted job "Senior Backend Engineer".');
    expect(screen.getByText("No jobs yet")).toBeInTheDocument();
  });

  it("supports candidate search, drag-and-drop upload, and invalid file rejection", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation(async (url: string, init?: RequestInit) => {
        if (url.endsWith("/candidates") && (!init?.method || init.method === "GET")) {
          return new Response(
            JSON.stringify([
              { id: "cand-1", display_name: "Ada Lovelace", status: "completed", resume_version: 1, updated_at: "2026-12-01T00:00:00Z" },
              { id: "cand-2", display_name: "Grace Hopper", status: "queued", resume_version: 1, updated_at: "2026-12-01T00:00:00Z" },
            ]),
            { status: 200, headers: { "Content-Type": "application/json" } },
          );
        }
        if (url.endsWith("/candidates/resumes") && init?.method === "POST") {
          return new Response(
            JSON.stringify({ candidate_id: "cand-3", resume_version_id: "rv-3", version_number: 1, status: "queued" }),
            { status: 202, headers: { "Content-Type": "application/json" } },
          );
        }
        return new Response(JSON.stringify({}), { status: 404 });
      }),
    );

    renderWithProviders(
      <Routes>
        <Route path="/candidates" element={<CandidatesPage />} />
        <Route path="/candidates/:candidateId" element={<div>Candidate Detail Route</div>} />
      </Routes>,
      ["/candidates"],
    );

    expect(await screen.findByText("Ada Lovelace")).toBeInTheDocument();
    expect(screen.getByText("Grace Hopper")).toBeInTheDocument();

    fireEvent.change(screen.getByPlaceholderText("Search candidates"), {
      target: { value: "Grace" },
    });
    expect(screen.queryByText("Ada Lovelace")).not.toBeInTheDocument();
    expect(screen.getByText("Grace Hopper")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Upload resume/i }));
    const dialog = screen.getByRole("dialog");
    const dropZone = within(dialog).getByRole("button", { name: /Choose or drop a resume/i });

    const invalidFile = new File(["hello"], "notes.txt", { type: "text/plain" });
    fireEvent.drop(dropZone, { dataTransfer: { files: [invalidFile] } });
    expect(await within(dialog).findByRole("alert")).toHaveTextContent("Only PDF or DOCX files are supported.");

    const validPdf = new File(["%PDF-1.4\n"], "resume.pdf", { type: "application/pdf" });
    fireEvent.drop(dropZone, { dataTransfer: { files: [validPdf] } });
    expect(within(dialog).getByText("resume.pdf")).toBeInTheDocument();

    fireEvent.click(within(dialog).getByRole("button", { name: "Upload and process" }));
    await waitFor(() => expect(screen.getByText("Candidate Detail Route")).toBeInTheDocument());
  });
});
