"use client";

import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Select } from "@/components/ui/Select";
import { useAuth } from "@/features/auth/AuthProvider";
import { statusLabels, typeLabels } from "@/lib/labels";
import { formatDateTime } from "@/lib/format";
import type { IssueStatus, Paper, SourceAnchor } from "@/lib/types";
import { CommentThread } from "./CommentThread";
import type { ReviewIssueFull } from "./types";
import type { EvidenceSummary } from "./useProjectEvidence";

export function IssueDetail({ issue, papers, canEdit, typing, onTyping, anchorRequest, onCommentAnchor, onTransition, onAssign, onAnchor, assigneeLabel, evidenceById, authorLabel }: { issue?: ReviewIssueFull; papers: Paper[]; canEdit: boolean; typing?: string; onTyping?: () => void; anchorRequest?: NonNullable<ReviewIssueFull["anchor"]>; onCommentAnchor?: (anchor: SourceAnchor) => void; onTransition: (target: IssueStatus) => void; onAssign: (assigneeId: string) => void; onAnchor: (anchor: NonNullable<ReviewIssueFull["anchor"]>) => void; assigneeLabel?: (id?: string | null) => string; evidenceById?: Map<string, EvidenceSummary>; authorLabel?: (id: string) => string }) {
  const { session } = useAuth();
  if (!issue) return <aside className="issue-detail feature-panel" aria-label="问题详情"><p className="feature-empty">选择问题查看证据、评论与处理记录。</p></aside>;
  const actions: { target: IssueStatus; label: string; variant?: "primary" | "danger" }[] = issue.status === "open" ? [{ target: "triage", label: "开始分诊", variant: "primary" }, { target: "dismissed", label: "忽略" }] : issue.status === "triage" ? [{ target: "assigned", label: "分配给我并开始", variant: "primary" }, { target: "dismissed", label: "忽略" }] : issue.status === "assigned" || issue.status === "evidence_added" ? [{ target: "pending_recheck", label: "提交复核", variant: "primary" }, { target: "dismissed", label: "忽略" }] : issue.status === "pending_recheck" ? [{ target: "resolved", label: "通过并关闭", variant: "primary" }, { target: "dismissed", label: "忽略" }] : issue.status === "resolved" ? [{ target: "assigned", label: "重新打开并分配", variant: "primary" }] : [{ target: "open", label: "恢复问题", variant: "primary" }];
  return <aside className="issue-detail feature-panel" aria-label="问题详情"><header className="issue-detail-header"><div className="row gap-2"><Badge tone={issue.severity === "blocker" ? "danger" : issue.severity === "major" ? "warning" : "neutral"}>{issue.severity}</Badge><Badge tone={issue.status === "resolved" ? "success" : "warning"}>{statusLabels[issue.status]}</Badge><Badge tone="outline">{issue.source === "ai" ? "AI 建议" : "手动创建"}</Badge></div><h2>{issue.title}</h2><p className="text-xs t-secondary">{typeLabels[issue.issue_type] ?? issue.issue_type} · 版本 {issue.version}</p></header>
    <div className="issue-detail-scroll"><section className="detail-section"><h3>问题说明</h3><p>{issue.description}</p><dl className="detail-list"><dt>负责人</dt><dd>{assigneeLabel ? assigneeLabel(issue.assignee_id) : (issue.assignee_id ?? "未分配")}</dd><dt>截止时间</dt><dd>{issue.due_at ? formatDateTime(issue.due_at) : "未设置"}</dd><dt>关联论文</dt><dd>{issue.anchor ? papers.find((paper) => paper.id === issue.anchor?.paper_id)?.title ?? issue.anchor.paper_id : "未关联"}</dd><dt>原文</dt><dd>{issue.anchor ? `第 ${issue.anchor.page_number} 页` : "未关联"}</dd></dl>{canEdit ? <label className="field mt-3"><span>分配负责人</span><Select aria-label="分配负责人" value={issue.assignee_id ?? ""} onChange={(event) => onAssign(event.target.value)}><option value="">暂不分配</option>{session ? <option value={session.user.id}>{session.user.name}（当前成员）</option> : null}{issue.assignee_id && issue.assignee_id !== session?.user.id ? <option value={issue.assignee_id}>{assigneeLabel ? assigneeLabel(issue.assignee_id) : issue.assignee_id}</option> : null}</Select></label> : null}</section>
      {issue.source === "ai" ? <section className="detail-section"><h3>AI 判断依据</h3><p>{issue.suggested_action ?? "AI 未提供建议动作。"}</p><h4>关闭条件</h4><p>{issue.resolution_criteria}</p><p className="text-xs t-secondary">AI 不能关闭、解决或忽略问题。</p></section> : null}
      <section className="detail-section"><h3>证据</h3>{issue.evidence_ids?.length ? <ul>{issue.evidence_ids.map((id) => { const summary = evidenceById?.get(id); return <li key={id} className="text-xs">{summary ? `证据 · ${summary.paperShort} 第 ${summary.page} 页 · ${summary.quote}` : `证据 · ${id.slice(0, 8)}`}</li>; })}</ul> : <p className="t-secondary">补充证据后才能提交复核。</p>}{issue.anchor ? <blockquote className="selection-quote">第 {issue.anchor.page_number} 页 · {issue.anchor.quote ?? "无摘录"}</blockquote> : null}</section>
      {issue.resolution_summary ? <section className="detail-section"><h3>处理说明</h3><p>{issue.resolution_summary}</p></section> : null}
      <CommentThread key={`${issue.id}:${anchorRequest?.page_number ?? "draft"}:${anchorRequest?.quote ?? ""}`} issueId={issue.id} typing={typing} onTyping={onTyping} anchorRequest={anchorRequest} onAnchor={onCommentAnchor ?? onAnchor} authorLabel={authorLabel} />
    </div>
    {canEdit ? <footer className="issue-actions">{actions.map((action) => <Button key={action.target} variant={action.variant ?? "secondary"} size="sm" onClick={() => onTransition(action.target)}>{action.label}</Button>)}</footer> : null}
  </aside>;
}
