"use client";

import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { apiRequest, idempotencyKey } from "@/lib/api";
import type { Evidence, Paper } from "@/lib/types";
import { Button } from "@/components/ui/Button";
import { Modal } from "@/components/ui/Modal";
import { Select } from "@/components/ui/Select";
import { PdfCanvas } from "@/components/pdf/PdfCanvas";
import type { PdfSelection } from "@/components/pdf/TextSelectionToolbar";
import type { Claim } from "@/features/workspace/EvidenceGraph";
import { CreateIssueDialog } from "@/features/workspace/CreateIssueDialog";
import type { ReviewIssueFull } from "./types";
import { displayEvidence, staleEvidence } from "./evidenceState";

export function PdfEvidenceViewer({ issue, papers, claims, projectId, pageRequest, canEdit = true, onComment, onIssueCreated }: { issue?: ReviewIssueFull; papers: Paper[]; claims: Claim[]; projectId: string; pageRequest?: number; canEdit?: boolean; onComment: (anchor: NonNullable<ReviewIssueFull["anchor"]>) => void; onIssueCreated: () => void }) {
  const queryClient = useQueryClient();
  const [selection, setSelection] = useState<PdfSelection | null>(null);
  const [claimId, setClaimId] = useState("");
  const [relation, setRelation] = useState<Evidence["relation"]>("supports");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [creatingIssue, setCreatingIssue] = useState(false);
  const issueEvidence = useQuery({ queryKey: ["reviews", "evidence", issue?.id, issue?.evidence_ids?.join(","), claims.map((claim) => claim.id).join(",")], queryFn: async () => {
    const lists = await Promise.all(claims.map((claim) => apiRequest<{ items: Evidence[] }>(`/claims/${claim.id}/evidence`)));
    return lists.flatMap((list) => list.items).filter((item) => issue?.evidence_ids?.includes(item.id ?? ""));
  }, enabled: !!issue?.evidence_ids?.length });
  if (!issue?.anchor) return <section className="review-pdf feature-panel" aria-label="PDF 原文"><p className="feature-empty">此问题没有有效原文锚点。请在详情中补充证据后再定位 PDF。</p></section>;
  const paper = papers.find((item) => item.id === issue.anchor?.paper_id);
  const anchorEvidence: Evidence = { id: `issue-${issue.id}`, paper_id: issue.anchor.paper_id, page_number: issue.anchor.page_number, quote: issue.anchor.quote ?? issue.title, bbox: issue.anchor.bbox, relation: "context", verified: true };
  const stale = staleEvidence(issueEvidence.data ?? []);
  const currentEvidence = displayEvidence(issueEvidence.data ?? []);
  const addEvidence = async () => {
    if (!selection || !claimId) { setError("请选择关联主张。"); return; }
    setBusy(true); setError(null);
    try { await apiRequest(`/issues/${issue.id}/evidence`, { method: "POST", headers: { "Idempotency-Key": idempotencyKey() }, body: { ...selection.anchor, claim_id: claimId, relation, verified: false, confidence: "medium" } }); setSelection(null); await queryClient.invalidateQueries({ queryKey: ["reviews"] }); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "添加证据失败。"); }
    finally { setBusy(false); }
  };
  return <section className="review-pdf feature-panel" aria-label="PDF 原文"><header className="feature-panel-header"><h2>PDF 原文</h2>{issue.anchor.quote ? <span className="text-xs t-secondary">已定位第 {issue.anchor.page_number} 页</span> : null}</header>{stale.length ? <p className="inline-error" role="status">{stale.length} 条证据锚点待复核或已过期，已隐藏旧高亮并回退到问题页码。请重新核验原文。</p> : null}<PdfCanvas paper={paper} evidence={currentEvidence.length ? currentEvidence : [anchorEvidence]} initialPage={issue.anchor.page_number} pageRequest={pageRequest} activeEvidenceId={anchorEvidence.id} canEdit={canEdit} onPageChange={() => undefined} onComment={(value) => onComment(value.anchor)} onCreateIssue={(value) => { setSelection(value); setCreatingIssue(true); }} onAddEvidence={(value) => { setSelection(value); setClaimId(claims[0]?.id ?? ""); }} />
    <Modal open={!!selection && !creatingIssue} onClose={() => setSelection(null)} title="补充问题证据" description="服务端将按原文重新计算 bbox，并保留旧锚点供审计。" footer={<><Button variant="ghost" onClick={() => setSelection(null)}>取消</Button><Button variant="primary" loading={busy} onClick={() => void addEvidence()}>添加证据</Button></>}><blockquote className="selection-quote">{selection?.quote}</blockquote><label className="field"><span>关联主张</span><Select value={claimId} onChange={(event) => setClaimId(event.target.value)}><option value="">选择主张</option>{claims.map((claim) => <option value={claim.id} key={claim.id}>{claim.text}</option>)}</Select></label><label className="field"><span>关系</span><Select value={relation} onChange={(event) => setRelation(event.target.value as Evidence["relation"])}><option value="supports">支持</option><option value="contradicts">反驳</option><option value="qualifies">限定</option><option value="context">背景</option></Select></label>{error ? <p className="error-text" role="alert">{error}</p> : null}</Modal>
    <CreateIssueDialog open={creatingIssue} onClose={() => { setCreatingIssue(false); setSelection(null); }} projectId={projectId} sessionId={issue.session_id} papers={papers} context={{ selection: selection ?? undefined }} onCreated={() => { setCreatingIssue(false); setSelection(null); onIssueCreated(); }} />
  </section>;
}
