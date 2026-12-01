// @vitest-environment jsdom

import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { EvidenceStateBadge } from "./EvidenceStateBadge";

afterEach(cleanup);

describe("EvidenceStateBadge", () => {
  it("uses human-readable evidence semantics", () => {
    render(<EvidenceStateBadge state="requires_human_verification" />);
    expect(screen.getByText("Human verification")).toHaveClass("requires_human_verification");
  });
});
