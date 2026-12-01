// @vitest-environment jsdom

import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import type { CandidateProfile } from "../lib/api";
import { CandidateProfileView } from "./CandidateProfileView";

afterEach(cleanup);

const evidence = {
  page_number: 2,
  source_kind: "pdf_page" as const,
  snippet: "Python, FastAPI",
  start_offset: 12,
  end_offset: 27,
};

const profile: CandidateProfile = {
  schema_version: "1.0",
  full_name: null,
  email: null,
  phone: null,
  skills: [{ name: "Python", uncertainty: 0.1, evidence }],
  experience: [],
  education: [],
  projects: [],
  safety_flags: [],
};

describe("CandidateProfileView", () => {
  it("renders extracted skills with traceable page evidence", () => {
    render(<CandidateProfileView profile={profile} />);
    expect(screen.getByText("Python")).toBeInTheDocument();
    expect(screen.getByText(/Evidence · page 2/)).toBeInTheDocument();
    expect(screen.getByText("Python, FastAPI")).toBeInTheDocument();
  });

  it("explains that absent sections are not proof of absence", () => {
    render(<CandidateProfileView profile={profile} />);
    expect(screen.getByText(/No structured experience entry was evidenced/)).toBeInTheDocument();
  });

  it("surfaces untrusted instruction-like content", () => {
    render(
      <CandidateProfileView
        profile={{ ...profile, safety_flags: ["instruction_like_content_detected"] }}
      />,
    );
    expect(screen.getByText("Untrusted instruction-like text detected")).toBeInTheDocument();
  });
});

