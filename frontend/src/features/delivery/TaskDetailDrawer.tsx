"use client";

import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Drawer } from "@/components/ui/Drawer";
import { formatDateTime } from "@/lib/format";
import { severityLabel, statusLabel, typeLabel } from "@/lib/labels";
import type { TaskStatus } from "@/lib/types";
import type { ProjectTask } from "./types";

const taskStatusText: Record<TaskStatus, string> = { todo: "待办", in_progress: "进行中", in_review: "待复核", done: "完成", blocked: "阻塞" };
const taskPriorityText: Record<ProjectTask["priority"], string> = { low: "低", medium: "中", high: "高", urgent: "紧急" };

export function TaskDetailDrawer({ task, projectId, assigneeName, onClose }: { task?: ProjectTask; projectId: string; assigneeName?: string; onClose: () => void }) {
  return <Drawer open={!!task} onClose={onClose} title={task?.title ?? "任务详情"} description={task ? `任务 ${task.id} · 版本 ${task.version}` : undefined}>{task ? <><div className="row gap-2"><Badge tone={task.issue?.severity === "blocker" ? "danger" : "warning"}>{task.issue?.severity ? severityLabel(task.issue.severity) : taskPriorityText[task.priority]}</Badge><Badge tone="outline">{task.issue ? statusLabel(task.issue.status) : taskStatusText[task.status]}</Badge><Badge tone="outline">{task.issue?.source === "ai" ? "AI 建议" : "手动创建"}</Badge></div><section className="detail-section"><h3>问题说明</h3><p>{task.issue?.description ?? "当前任务接口未返回问题说明；可进入审稿室查看权威数据。"}</p><dl className="detail-list"><dt>负责人</dt><dd>{assigneeName ?? ((task.assignee_id ?? task.issue?.assignee_id) ? "未知成员" : "未分配")}</dd><dt>问题类型</dt><dd>{task.issue ? typeLabel(task.issue.issue_type) : "—"}</dd><dt>截止时间</dt><dd>{task.due_at ? formatDateTime(task.due_at) : "未设置"}</dd><dt>证据</dt><dd>{task.issue?.evidence_ids?.length ?? 0}</dd></dl></section>{task.issue?.resolution_criteria ? <section className="detail-section"><h3>关闭条件</h3><p>{task.issue.resolution_criteria}</p></section> : null}{task.issue?.resolution_summary ? <section className="detail-section"><h3>处理说明</h3><p>{task.issue.resolution_summary}</p></section> : null}<div className="row gap-2 mt-4"><a className="btn btn-primary btn-sm" href={`/review.html?project=${encodeURIComponent(projectId)}&session=${encodeURIComponent(task.issue?.session_id ?? "")}&issue=${encodeURIComponent(task.issue_id)}`}>进入审稿室</a><Button variant="secondary" size="sm" onClick={onClose}>关闭</Button></div></> : null}</Drawer>;
}
