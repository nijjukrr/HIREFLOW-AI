// @vitest-environment jsdom

import "@testing-library/jest-dom/vitest";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AuthProvider, useAuth } from "./auth";

afterEach(() => {
  cleanup();
  localStorage.clear();
  vi.restoreAllMocks();
});

function Probe() {
  const auth = useAuth();
  return (
    <div>
      <span>{auth.authenticated ? auth.user?.full_name : "signed out"}</span>
      <button onClick={() => auth.setToken("test-token")}>Set token</button>
    </div>
  );
}

describe("AuthProvider", () => {
  it("reacts immediately when a login token is saved", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            id: "user-1",
            email: "recruiter@example.com",
            full_name: "M2 Recruiter",
            organization_id: "org-1",
            organization_name: "Synthetic Lab",
            role: "owner",
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        ),
      ),
    );
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={queryClient}>
        <AuthProvider><Probe /></AuthProvider>
      </QueryClientProvider>,
    );
    fireEvent.click(screen.getByRole("button", { name: "Set token" }));
    expect(await screen.findByText("M2 Recruiter")).toBeInTheDocument();
  });
});

