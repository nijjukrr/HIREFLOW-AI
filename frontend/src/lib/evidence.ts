export const evidenceStates = [
  "demonstrated",
  "partially_demonstrated",
  "not_evidenced",
  "requires_human_verification",
] as const;

export type EvidenceState = (typeof evidenceStates)[number];

export function evidenceLabel(state: EvidenceState): string {
  return state
    .split("_")
    .map((word) => word[0].toUpperCase() + word.slice(1))
    .join(" ");
}

