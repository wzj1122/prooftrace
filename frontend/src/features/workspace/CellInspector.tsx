"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { FileText, Plus } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import type { Evidence, MatrixCell, Paper } from "@/lib/types";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Tabs } from "@/components/ui/Tabs";
import { useAuth } from "@/features/auth/AuthProvider";

interface Activity { action: string; occurred_at?: string; created_at?: string; actor_id?: string }
export function CellInspector({ cell, evidence, papers, canEdit = true, onOpenEvidence, onCreateIssue }: { cell?: MatrixCell; evidence: Evidence[]; papers: Paper[]; canEdit?: boolean; onOpenEvidence: (item: Evidence) => void; onCreateIssue: (item?: Evidence) => void }) {
  const [tab, setTab] = useState("evidence");
  const { session } = useAuth();
  const paper = papers.find((item) => item.id === cell?.paper_id);
  const linked = evidence.filter((item) => cell?.evidence_ids?.includes(item.id ?? "") || ((item as Evidence & { matrix_cell_id?: string }).matrix_cell_id === cell?.id));
  const activity = useQuery({ queryKey: ["workspace", "activity", cell?.id], queryFn: () => apiRequest<{ items: Activity[] }>(`/projects/${paper?.project_id}/activity?target_id=${cell?.id}`), enabled: !!cell && !!paper && tab === "activity" });
  return <aside className="cell-inspector feature-panel" aria-label="单元格检查器"><header className="feature-panel-header"><h2>检查器</h2>{cell ? <Badge tone="outline">版本 {cell.version}</Badge> : null}</header><Tabs aria-label="检查器标签" value={tab} onValueChange={setTab} items={[{ value: "evidence", label: "证据" }, { value: "details", label: "详情" }, { value: "activity", label: "活动" }]}>
      <div className="feature-padding grow inspector-body">
        {!cell ? <p className="feature-empty">选择矩阵单元格或证据节点查看详情。</p> : null}
        {cell && tab === "evidence" ? <><h3>关联证据</h3>{linked.length ? linked.map((item) => <article className="evidence-card" key={item.id}><div className="row gap-2"><Badge tone={item.relation === "supports" ? "success" : item.relation === "contradicts" ? "danger" : item.relation === "qualifies" ? "warning" : "neutral"}>{({ supports: "支持", contradicts: "反驳", qualifies: "限定", context: "背景" } as const)[item.relation]}</Badge><span className="text-xs">第 {item.page_number} 页</span>{item.anchor_status !== "valid" ? <Badge tone="warning">{item.anchor_status === "stale" ? "锚点过期" : "待复核"}</Badge> : null}</div><p className="evidence-quote">{item.quote}</p><div className="row gap-2"><Button size="sm" onClick={() => onOpenEvidence(item)}><FileText size={13} />在原文中查看</Button>{canEdit ? <Button size="sm" variant="ghost" onClick={() => onCreateIssue(item)}><Plus size={13} />创建问题</Button> : null}</div></article>) : <p className="feature-empty">还没有关联证据。可打开原文选择文字添加证据。</p>}{canEdit ? <Button fullWidth className="mt-4" onClick={() => onCreateIssue()}><Plus size={14} />从单元格创建问题</Button> : null}</> : null}
        {cell && tab === "details" ? <dl className="detail-list"><dt>来源论文</dt><dd>{paper?.title ?? cell.paper_id}</dd><dt>行</dt><dd>{cell.row_key}</dd><dt>状态</dt><dd>{cell.status}</dd><dt>证据数量</dt><dd>{cell.evidence_ids?.length ?? 0}</dd><dt>版本</dt><dd>{cell.version}</dd><dt>当前查看成员</dt><dd>{session?.user.name ?? "未登录"}</dd><dt>更新时间</dt><dd>{cell.updated_at ? formatDateTime(cell.updated_at) : "尚未修改"}</dd></dl> : null}
        {cell && tab === "activity" ? activity.isLoading ? <p>正在加载活动…</p> : activity.error ? <p className="inline-error" role="alert">活动端点暂不可用：{activity.error instanceof Error ? activity.error.message : "请稍后重试"}</p> : activity.data?.items.length ? <ol className="activity-list">{activity.data.items.map((item, index) => <li key={index}><strong>{item.action}</strong><span className="text-xs t-secondary">{item.occurred_at ?? item.created_at ? formatDateTime(item.occurred_at ?? item.created_at) : "时间未知"}</span></li>)}</ol> : <p className="feature-empty">暂无活动。</p> : null}
      </div>
    </Tabs></aside>;
}
