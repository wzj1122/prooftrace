"use client";

import { useMemo, useState } from "react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import type { ReviewIssueFull } from "./types";

const severityOrder = { blocker: 0, major: 1, minor: 2, suggestion: 3 };
const statusLabels = { open: "待处理", triage: "分诊中", assigned: "处理中", evidence_added: "已补证据", pending_recheck: "待复核", resolved: "已解决", dismissed: "已忽略" };
export function ReviewIssueList({ issues, selectedId, currentUserId, onSelect }: { issues: ReviewIssueFull[]; selectedId?: string; currentUserId?: string; onSelect: (issue: ReviewIssueFull) => void }) {
  const [status, setStatus] = useState("active");
  const [severity, setSeverity] = useState("all");
  const [source, setSource] = useState("all");
  const [mine, setMine] = useState(false);
  const [query, setQuery] = useState("");
  const filtered = useMemo(() => issues.filter((issue) => (status === "all" || (status === "active" ? !["resolved", "dismissed"].includes(issue.status) : issue.status === status)) && (severity === "all" || issue.severity === severity) && (source === "all" || issue.source === source) && (!mine || issue.assignee_id === currentUserId) && (!query || `${issue.title} ${issue.description}`.toLocaleLowerCase().includes(query.toLocaleLowerCase()))).sort((a, b) => severityOrder[a.severity] - severityOrder[b.severity] || b.created_at.localeCompare(a.created_at)), [issues, status, severity, source, mine, currentUserId, query]);
  return <aside className="review-issues feature-panel" aria-label="审稿问题列表"><header className="feature-panel-header"><div><h2>审稿问题</h2><p className="text-xs t-secondary">{filtered.length} / {issues.length}</p></div></header><div className="review-filters">
    <Input type="search" aria-label="搜索审稿问题" placeholder="搜索标题和说明" value={query} onChange={(event) => setQuery(event.target.value)} />
    <div className="form-grid"><label className="field"><span>状态</span><Select aria-label="问题状态筛选" value={status} onChange={(event) => setStatus(event.target.value)}><option value="active">全部未解决</option><option value="all">全部</option><option value="pending_recheck">待复核</option><option value="resolved">已解决</option><option value="dismissed">已忽略</option></Select></label><label className="field"><span>严重度</span><Select aria-label="严重度筛选" value={severity} onChange={(event) => setSeverity(event.target.value)}><option value="all">全部</option>{Object.keys(severityOrder).map((value) => <option value={value} key={value}>{value}</option>)}</Select></label></div>
    <div className="form-grid"><label className="field"><span>来源</span><Select aria-label="来源筛选" value={source} onChange={(event) => setSource(event.target.value)}><option value="all">全部</option><option value="ai">AI 建议</option><option value="human">手动创建</option></Select></label><label className="check-field"><input type="checkbox" checked={mine} onChange={(event) => setMine(event.target.checked)} />我负责的</label></div>
    {status !== "active" || severity !== "all" || source !== "all" || mine || query ? <Button size="sm" variant="ghost" className="mt-2" onClick={() => { setStatus("active"); setSeverity("all"); setSource("all"); setMine(false); setQuery(""); }}>清除筛选</Button> : null}
  </div><ul className="issue-list">{filtered.map((issue) => <li key={issue.id}><button type="button" className={`issue-card severity-${issue.severity} ${issue.id === selectedId ? "selected" : ""}`} aria-pressed={issue.id === selectedId} onClick={() => onSelect(issue)}><span className="issue-card-title">{issue.title}</span><span className="row gap-2 mt-2"><Badge tone={issue.status === "resolved" ? "success" : issue.status === "pending_recheck" ? "warning" : issue.status === "dismissed" ? "neutral" : "info"}>{statusLabels[issue.status]}</Badge><Badge tone={issue.severity === "blocker" ? "danger" : issue.severity === "major" ? "warning" : "neutral"}>{issue.severity}</Badge><span className="text-xs t-secondary">{issue.assignee_id ? "已分配" : "未分配"}</span></span><span className="text-xs t-secondary mt-2">证据 {issue.evidence_ids?.length ?? 0}{issue.anchor ? ` · 第 ${issue.anchor.page_number} 页` : ""}</span></button></li>)}</ul>{!filtered.length ? <p className="feature-empty">没有符合条件的问题。</p> : null}</aside>;
}
