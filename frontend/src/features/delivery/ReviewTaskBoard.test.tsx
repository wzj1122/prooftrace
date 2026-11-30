import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { ProjectTask } from "./types";
import { ReviewTaskBoard, taskStatusToIssue } from "./ReviewTaskBoard";
import { plannedTransition } from "./logic";

const tasks: ProjectTask[] = [
  { id: "t1", issue_id: "i1", project_id: "p", title: "核对结论", status: "todo", priority: "urgent", version: 1, issue: { id: "i1", title: "核对结论", severity: "blocker", status: "open", issue_type: "conflicting_evidence" } },
  { id: "t2", issue_id: "i2", project_id: "p", title: "完成复核", status: "in_review", priority: "high", version: 2, issue: { id: "i2", title: "完成复核", severity: "major", status: "pending_recheck", issue_type: "other" } },
];
describe("ReviewTaskBoard", () => {
  it("projects five columns and routes Done through the resolution callback", () => {
    const move = vi.fn();
    render(<ReviewTaskBoard tasks={tasks} canEdit onMove={move} onOpen={vi.fn()} />);
    expect(screen.getAllByRole("region", { name: /待办|进行中|待复核|完成|阻塞/ })).toHaveLength(5);
    fireEvent.change(screen.getByRole("combobox", { name: "移动 核对结论" }), { target: { value: "done" } });
    expect(move).toHaveBeenCalledWith(tasks[0], "done");
  });
  it("maps board states to real issue states", () => {
    expect(taskStatusToIssue.todo).toBe("open");
    expect(taskStatusToIssue.in_progress).toBe("assigned");
    expect(taskStatusToIssue.in_review).toBe("pending_recheck");
    expect(taskStatusToIssue.blocked).toBe("dismissed");
  });
  it("moves issues into and out of Blocked through the issue state machine", () => {
    expect(plannedTransition(tasks[0], "blocked")).toEqual({ steps: ["dismissed"], needsNote: true });
    const blocked = { ...tasks[0], status: "blocked" as const, issue: { ...tasks[0].issue!, status: "dismissed" as const } };
    expect(plannedTransition(blocked, "todo")).toEqual({ steps: ["open"], needsNote: true });
  });
});
