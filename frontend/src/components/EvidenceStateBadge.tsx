import type { EvidenceState } from "../lib/api";

const labels: Record<EvidenceState, string> = {
  demonstrated: "Demonstrated",
  partially_demonstrated: "Partially demonstrated",
  not_evidenced: "Not evidenced",
  requires_human_verification: "Human verification",
};

export function EvidenceStateBadge({ state }: { state: EvidenceState }) {
  return <span className={`evidence-state ${state}`}>{labels[state]}</span>;
}
