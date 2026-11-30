import type { Evidence } from "@/lib/types";

export function staleEvidence(evidence: Evidence[]): Evidence[] {
  return evidence.filter((item) => item.anchor_status === "needs_recheck" || item.anchor_status === "stale");
}

export function displayEvidence(evidence: Evidence[]): Evidence[] {
  return evidence.filter((item) => item.anchor_status !== "needs_recheck" && item.anchor_status !== "stale");
}
