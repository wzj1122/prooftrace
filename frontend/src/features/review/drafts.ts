import type { SourceAnchor } from "@/lib/types";

export interface CommentDraft { body: string; anchor?: SourceAnchor }
const key = (issueId: string) => `prooftrace.review-draft.${issueId}`;

export function loadDraft(issueId: string): CommentDraft {
  if (typeof window === "undefined") return { body: "" };
  try {
    const value = JSON.parse(window.localStorage.getItem(key(issueId)) ?? "null") as Partial<CommentDraft> | null;
    return { body: typeof value?.body === "string" ? value.body : "", anchor: value?.anchor && typeof value.anchor.paper_id === "string" && Number.isInteger(value.anchor.page_number) ? value.anchor : undefined };
  } catch { return { body: "" }; }
}

export function saveDraft(issueId: string, draft: CommentDraft): void {
  if (typeof window === "undefined") return;
  try {
    if (draft.body || draft.anchor) window.localStorage.setItem(key(issueId), JSON.stringify(draft));
    else window.localStorage.removeItem(key(issueId));
  } catch { /* Storage can be unavailable in private browsing; the in-memory draft remains usable. */ }
}

export function clearDraft(issueId: string): void {
  if (typeof window !== "undefined") window.localStorage.removeItem(key(issueId));
}
