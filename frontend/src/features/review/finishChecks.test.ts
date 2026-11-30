import { describe, expect, it } from "vitest";
import { finishChecks } from "./FinishReviewDialog";
import type { ReviewIssueFull } from "./types";
const issue = (patch: Partial<ReviewIssueFull>): ReviewIssueFull => ({ id: "i", session_id: "s", project_id: "p", title: "问题", description: "说明", issue_type: "other", severity: "minor", status: "open", version: 1, created_at: "2026-01-01", updated_at: "2026-01-01", ...patch });
describe("finishChecks", () => {
  it("requires blockers resolved, majors assigned, and no pending recheck", () => {
    expect(finishChecks([issue({ severity: "blocker" }), issue({ severity: "major" }), issue({ status: "pending_recheck" })]).every((check) => !check.valid)).toBe(true);
  });
  it("accepts resolved blockers and assigned major issues", () => {
    expect(finishChecks([issue({ severity: "blocker", status: "resolved" }), issue({ severity: "major", assignee_id: "u" })]).every((check) => check.valid)).toBe(true);
  });
});
