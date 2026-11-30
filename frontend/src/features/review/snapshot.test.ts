import { describe, expect, expectTypeOf, it } from "vitest";
import type { components } from "@/lib/api.generated";
import { mergeSnapshot, transitionNoteRequired, type ReviewSnapshotData } from "./snapshot";

const snapshot = {
  session: { id: "s", project_id: "p", status: "active" },
  issues: [{ id: "i1", title: "Check the sample", status: "open", severity: "major", assignee_id: null, version: 1 }],
  comments: [{ id: "c1", issue_id: "i1", author_id: "u", body: "one" }],
  evidence: [{ id: "e1", issue_id: "i1", claim_id: "claim1", relation: "supports", anchor_status: "valid" }],
  tasks: [{ id: "t1", issue_id: "i1", status: "todo", version: 1 }],
  presence: [{ user_id: "u1", name: "林岚" }],
  last_event_id: null,
};

describe("review snapshot reconciliation", () => {
  it("uses the generated live snapshot response type", () => {
    expectTypeOf<ReviewSnapshotData>().toEqualTypeOf<components["schemas"]["ReviewSnapshot"]>();
  });
  it("merges comments without duplicating realtime entries", () => {
    const realtime = { ...snapshot, comments: [...snapshot.comments, { id: "c2", issue_id: "i1", author_id: "v", body: "two" }], last_event_id: "event-2" };
    const merged = mergeSnapshot(snapshot, realtime);
    expect(merged.comments.map((comment) => comment.id)).toEqual(["c1", "c2"]);
    expect(merged.last_event_id).toBe("event-2");
  });
  it("keeps authoritative named presence and the live session envelope", () => {
    const next = { ...snapshot, presence: [{ user_id: "u2", name: "周予" }], session: { ...snapshot.session, status: "completed" } };
    const merged = mergeSnapshot(snapshot, next);
    expect(merged.presence).toEqual([{ user_id: "u2", name: "周予" }]);
    expect(merged.session).toEqual({ id: "s", project_id: "p", status: "completed" });
    expect(merged).not.toHaveProperty("session_id");
    expect(merged).not.toHaveProperty("sequence");
  });
  it("requires explanations for closure, dismissal, send-back and recheck", () => {
    expect(transitionNoteRequired("pending_recheck", "resolved")).toBe(true);
    expect(transitionNoteRequired("pending_recheck", "evidence_added")).toBe(true);
    expect(transitionNoteRequired("assigned", "dismissed")).toBe(true);
    expect(transitionNoteRequired("assigned", "pending_recheck")).toBe(true);
    expect(transitionNoteRequired("open", "triage")).toBe(false);
  });
});
