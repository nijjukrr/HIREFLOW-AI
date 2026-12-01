import { describe, expect, it } from "vitest";
import { evidenceLabel, evidenceStates } from "./evidence";

describe("evidence states", () => {
  it("preserves the four responsible evaluation states", () => {
    expect(evidenceStates).toHaveLength(4);
    expect(evidenceStates).toContain("requires_human_verification");
  });

  it("formats a state for recruiter-facing UI", () => {
    expect(evidenceLabel("not_evidenced")).toBe("Not Evidenced");
  });
});

