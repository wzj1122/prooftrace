"use client";

import { useState } from "react";
import { Badge } from "@/components/ui/Badge";
import { Select } from "@/components/ui/Select";
import { formatDateTime } from "@/lib/format";
import { severityLabel, typeLabel } from "@/lib/labels";
import type { IssueStatus, TaskStatus } from "@/lib/types";
import type { ProjectTask } from "./types";

export const taskStatusToIssue: Record<TaskStatus, IssueStatus> = { todo: "open", in_progress: "assigned", in_review: "pending_recheck", done: "resolved", blocked: "dismissed" };
const priorityLabels: Record<ProjectTask["priority"], string> = { low: "低", medium: "中", high: "高", urgent: "紧急" };
const columns: { status: TaskStatus; label: string }[] = [
  { status: "todo", label: "待办" }, { status: "in_progress", label: "进行中" }, { status: "in_review", label: "待复核" }, { status: "done", label: "完成" }, { status: "blocked", label: "阻塞" },
];
export function ReviewTaskBoard({ tasks, canEdit, onMove, onOpen }: { tasks: ProjectTask[]; canEdit: boolean; onMove: (task: ProjectTask, status: TaskStatus) => void; onOpen: (task: ProjectTask) => void }) {
  const [dragged, setDragged] = useState<string | null>(null);
  const [over, setOver] = useState<TaskStatus | null>(null);
  return <div className="task-board" aria-label="审稿任务看板">{columns.map((column) => {
    const items = tasks.filter((task) => task.status === column.status);
    return <section key={column.status} className="task-column" role="region" aria-label={`${column.label}，${items.length} 项`} onDragOver={(event) => { event.preventDefault(); setOver(column.status); }} onDragLeave={() => setOver(null)} onDrop={(event) => { event.preventDefault(); const task = tasks.find((item) => item.id === dragged); if (task && task.status !== column.status) onMove(task, column.status); setDragged(null); setOver(null); }} style={over === column.status ? { borderColor: "var(--primary-600)", background: "var(--primary-50)" } : undefined}>
      <header className="task-column-header"><h3>{column.label}</h3><Badge tone="outline">{items.length}</Badge></header>
      <div className="task-column-body">{items.map((task) => <article key={task.id} className={`task-card ${task.status === "done" ? "task-done" : ""}`} draggable={canEdit} onDragStart={(event) => { setDragged(task.id); event.dataTransfer.setData("text/task-id", task.id); event.dataTransfer.effectAllowed = "move"; }} onDragEnd={() => { setDragged(null); setOver(null); }} style={{ borderLeftColor: task.issue?.severity === "blocker" ? "var(--sev-blocker)" : task.issue?.severity === "major" ? "var(--sev-major)" : "var(--sev-minor)" }}>
        <button type="button" className="task-title" onClick={() => onOpen(task)}>{task.title}</button>
        <div className="row gap-2 mt-2"><Badge tone={task.issue?.severity === "blocker" ? "danger" : task.issue?.severity === "major" ? "warning" : "neutral"}>{task.issue?.severity ? severityLabel(task.issue.severity) : priorityLabels[task.priority]}</Badge><span className="text-xs t-secondary">{task.issue?.issue_type ? typeLabel(task.issue.issue_type) : "审稿问题"}</span></div>
        <div className="row gap-2 mt-2 text-xs t-secondary"><span>证据 {task.issue?.evidence_ids?.length ?? 0}</span>{task.due_at ? <time dateTime={task.due_at}>{formatDateTime(task.due_at)}</time> : null}{task.due_at && new Date(task.due_at) < new Date() && task.status !== "done" ? <Badge tone="danger">逾期</Badge> : null}</div>
        {canEdit ? <label className="task-move"><span className="sr-only">移动 {task.title}</span><Select aria-label={`移动 ${task.title}`} value={task.status} onChange={(event) => onMove(task, event.target.value as TaskStatus)}>{columns.map((item) => <option key={item.status} value={item.status}>{item.label}</option>)}</Select></label> : null}
      </article>)}{!items.length ? <p className="feature-empty compact">暂无任务</p> : null}</div>
    </section>;
  })}</div>;
}
