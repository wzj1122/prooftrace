import { describe, expect, it } from "vitest";
import { anchorRate, plannedTransition } from "./logic";
import type { ProjectTask } from "./types";

const task = (status: NonNullable<ProjectTask["issue"]>["status"], taskStatus: ProjectTask["status"] = "todo"): ProjectTask => ({ id: "t", issue_id: "i", project_id: "p", title: "核对证据", status: taskStatus, priority: "high", version: 1, issue: { id: "i", title: "核对证据", severity: "major", status: status, issue_type: "other" } });
describe("delivery logic", () => {
  it("plans valid workflow steps instead of issuing invalid direct jumps", () => {
    expect(plannedTransition(task("open"), "in_progress")).toEqual({ steps: ["triage", "assigned"], needsNote: false });
    expect(plannedTransition(task("assigned"), "in_review")).toEqual({ steps: ["pending_recheck"], needsNote: true });
    expect(plannedTransition(task("pending_recheck"), "done")).toEqual({ steps: ["resolved"], needsNote: true });
  });
  it("rejects transitions unsupported by the issue state machine", () => {
    expect(plannedTransition(task("pending_recheck"), "in_progress")).toHaveProperty("error");
    expect(plannedTransition(task("resolved"), "blocked")).toHaveProperty("error");
    expect(plannedTransition(task("assigned"), "done")).toHaveProperty("error");
  });
  it("maps the blocked column to a reasoned dismissal and supports reopening", () => {
    expect(plannedTransition(task("open"), "blocked")).toEqual({ steps: ["dismissed"], needsNote: true });
    expect(plannedTransition(task("dismissed", "blocked"), "todo")).toEqual({ steps: ["open"], needsNote: true });
  });
  it("calculates anchor coverage without dividing by zero", () => {
    expect(anchorRate(0, 0)).toBeNull();
    expect(anchorRate(8, 10)).toBe(80);
  });
});
