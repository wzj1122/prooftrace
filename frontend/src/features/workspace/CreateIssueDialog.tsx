"use client";

import { useState } from "react";
import { apiRequest, idempotencyKey } from "@/lib/api";
import type { Evidence, MatrixCell, ReviewIssue, SourceAnchor } from "@/lib/types";
interface ReviewSession { id: string }
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Modal } from "@/components/ui/Modal";
import { Select } from "@/components/ui/Select";
import { Textarea } from "@/components/ui/Textarea";
import { severityLabel } from "@/lib/labels";
import { useAuth } from "@/features/auth/AuthProvider";
import type { PdfSelection } from "@/components/pdf/TextSelectionToolbar";

export interface IssueContext { cell?: MatrixCell; evidence?: Evidence; selection?: PdfSelection }
export function CreateIssueDialog({ open, onClose, projectId, sessionId, papers, context, onCreated }: { open: boolean; onClose: () => void; projectId: string; sessionId?: string; papers: { id: string }[]; context: IssueContext; onCreated: (issue: ReviewIssue) => void }) {
  const { session } = useAuth();
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [type, setType] = useState(context.evidence?.relation === "contradicts" ? "conflicting_evidence" : "insufficient_evidence");
  const [severity, setSeverity] = useState<ReviewIssue["severity"]>(context.cell?.status === "conflicted" ? "major" : "minor");
  const [criteria, setCriteria] = useState("");
  const [assignee, setAssignee] = useState(session?.user.id ?? "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const anchor: SourceAnchor | undefined = context.selection?.anchor ?? (context.evidence ? { paper_id: context.evidence.paper_id, page_number: context.evidence.page_number, quote: context.evidence.quote, bbox: context.evidence.bbox, claim_id: context.evidence.claim_id } : undefined);
  const submit = async () => {
    if (!title.trim() || !description.trim() || !criteria.trim()) { setError("请填写标题、问题说明和关闭条件。"); return; }
    setBusy(true); setError(null);
    try {
      const key = idempotencyKey();
      let targetSession = sessionId;
      if (!targetSession) {
        if (!papers.length) throw new Error("请先上传论文并创建审稿场次。");
        const created = await apiRequest<ReviewSession>(`/projects/${projectId}/review-sessions`, { method: "POST", headers: { "Idempotency-Key": key }, body: { mode: papers.length === 1 ? "single_paper" : "cross_paper", paper_ids: papers.map((paper) => paper.id), claim_ids: [], title: "证据工作台人工审稿" } });
        targetSession = created.id;
      }
      const issue = await apiRequest<ReviewIssue>(`/review-sessions/${targetSession}/issues`, { method: "POST", headers: { "Idempotency-Key": key }, body: { title: title.trim(), description: description.trim(), issue_type: type, severity, resolution_criteria: criteria.trim(), source: "human", assignee_id: assignee || null, anchor, evidence_ids: context.evidence?.id ? [context.evidence.id] : context.cell?.evidence_ids ?? [] } });
      onCreated(issue);
    } catch (cause) { setError(cause instanceof Error ? cause.message : "创建问题失败，请重试。"); }
    finally { setBusy(false); }
  };
  return <Modal open={open} onClose={onClose} title="创建审稿问题" description={sessionId ? "问题将保存到当前审稿场次。" : "当前没有审稿场次；提交时将明确创建跨文献审稿并保存问题。"} footer={<><Button variant="ghost" onClick={onClose}>取消</Button><Button variant="primary" loading={busy} onClick={() => void submit()}>{sessionId ? "创建问题" : "创建审稿并添加问题"}</Button></>}>
    <label className="field"><span>标题</span><Input value={title} onChange={(event) => setTitle(event.target.value)} maxLength={200} placeholder="简要说明需要处理的问题" /></label>
    <label className="field"><span>问题说明</span><Textarea value={description} onChange={(event) => setDescription(event.target.value)} maxLength={5000} placeholder="说明判断依据和影响" /></label>
    <div className="form-grid"><label className="field"><span>类型</span><Select value={type} onChange={(event) => setType(event.target.value)}>{[["insufficient_evidence", "证据不足"], ["conflicting_evidence", "证据冲突"], ["overstated_claim", "结论过强"], ["citation_mismatch", "引用不符"], ["method_mismatch", "方法不符"], ["missing_comparison", "缺少比较"], ["other", "其他"]].map(([value, label]) => <option key={value} value={value}>{label}</option>)}</Select></label><label className="field"><span>严重度</span><Select value={severity} onChange={(event) => setSeverity(event.target.value as ReviewIssue["severity"])}><option value="blocker">{severityLabel("blocker")}</option><option value="major">{severityLabel("major")}</option><option value="minor">{severityLabel("minor")}</option><option value="suggestion">{severityLabel("suggestion")}</option></Select></label></div>
    <label className="field"><span>关闭条件</span><Textarea value={criteria} onChange={(event) => setCriteria(event.target.value)} maxLength={2000} placeholder="说明复核人应验证什么" /></label>
    <label className="field"><span>负责人</span><Select value={assignee} onChange={(event) => setAssignee(event.target.value)}><option value="">暂不分配</option>{session ? <option value={session.user.id}>{session.user.name}（当前成员）</option> : null}</Select><small className="help">后端项目成员发现接口尚未提供，其他成员 UUID 可通过审稿详情分配。</small></label>
    {anchor ? <p className="anchor-summary">已关联原文：第 {anchor.page_number} 页{anchor.quote ? ` · ${anchor.quote}` : ""}</p> : context.cell ? <p className="anchor-summary">已关联矩阵单元格和证据；单元格本身不等同于某一原文页，因此不虚构页码。</p> : null}
    {error ? <p className="error-text" role="alert">{error}</p> : null}
  </Modal>;
}
