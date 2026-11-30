import type { components } from "@/lib/api.generated";

export type ReviewSnapshotComment = components["schemas"]["ReviewSnapshot"]["comments"][number];
export type ReviewSnapshotIssue = components["schemas"]["ReviewSnapshot"]["issues"][number];
export type ReviewSnapshotData = components["schemas"]["ReviewSnapshot"];

export function mergeSnapshot(current: ReviewSnapshotData | undefined, incoming: ReviewSnapshotData): ReviewSnapshotData {
  if (!current) return incoming;
  const comments = new Map(current.comments.map((comment) => [comment.id, comment]));
  incoming.comments.forEach((comment) => comments.set(comment.id, comment));
  const issues = new Map(current.issues.map((issue) => [issue.id, issue]));
  incoming.issues.forEach((issue) => issues.set(issue.id, issue));
  return { ...current, ...incoming, comments: [...comments.values()], issues: [...issues.values()] };
}
export function transitionNoteRequired(from: string, to: string): boolean {
  return ["resolved", "dismissed", "evidence_added", "pending_recheck"].includes(to) || (from === "resolved" && to !== "resolved") || (from === "dismissed" && to !== "dismissed");
}
