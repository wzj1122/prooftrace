import type { IssueStatus, TaskStatus } from "@/lib/types";
import type { ProjectTask } from "./types";

export function anchorRate(valid: number, total: number): number | null {
  return total > 0 ? Math.round((valid / total) * 100) : null;
}
export function plannedTransition(task: ProjectTask, target: TaskStatus): { steps: IssueStatus[]; needsNote: boolean } | { error: string } {
  const current = task.issue?.status;
  if (!current) return { error: "任务缺少关联问题，无法更新。" };
  if (target === task.status) return { steps: [], needsNote: false };
  if (target === "in_progress") {
    if (current === "open") return { steps: ["triage", "assigned"], needsNote: false };
    if (current === "triage") return { steps: ["assigned"], needsNote: false };
    if (current === "assigned" || current === "evidence_added") return { steps: [], needsNote: false };
    return { error: "待复核或已完成问题不能直接退回进行中；请先在审稿室补充证据。" };
  }
  if (target === "in_review") return ["assigned", "evidence_added"].includes(current) ? { steps: ["pending_recheck"], needsNote: true } : { error: "只有已分配或已补证据的问题可以提交复核。" };
  if (target === "done") return current === "pending_recheck" ? { steps: ["resolved"], needsNote: true } : { error: "只有待复核问题可以完成；请先提交复核。" };
  if (target === "blocked") return ["open", "triage", "assigned", "evidence_added", "pending_recheck"].includes(current) ? { steps: ["dismissed"], needsNote: true } : { error: "当前问题不能移入阻塞列。" };
  if (current === "dismissed" && target === "todo") return { steps: ["open"], needsNote: true };
  return { error: "当前后端状态机没有退回待办的有效转换；请在审稿室重新打开已解决问题。" };
}
