"use client";

import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { apiRequest } from "@/lib/api";
import type { Evidence } from "@/lib/types";
import { Button } from "@/components/ui/Button";
import { Modal } from "@/components/ui/Modal";
import { Select } from "@/components/ui/Select";
import type { PdfSelection } from "@/components/pdf/TextSelectionToolbar";
import type { Claim } from "./EvidenceGraph";

export function AddEvidenceDialog({ open, onClose, selection, claims, onAdded }: { open: boolean; onClose: () => void; selection: PdfSelection | null; claims: Claim[]; onAdded: (evidence: Evidence) => void }) {
  const queryClient = useQueryClient();
  const [claimId, setClaimId] = useState("");
  const [relation, setRelation] = useState<Evidence["relation"]>("supports");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const submit = async () => {
    if (!selection || !claimId) { setError("请选择证据所支持或反驳的主张。"); return; }
    setBusy(true); setError(null);
    try {
      const evidence = await apiRequest<Evidence>(`/claims/${claimId}/evidence`, { method: "POST", body: { ...selection.anchor, claim_id: claimId, relation, verified: false, confidence: "medium", method_note: "从 PDF 人工选区创建；bbox 由服务端重新计算" } });
      onAdded(evidence);
      await queryClient.invalidateQueries({ queryKey: ["workspace", "evidence"] });
    } catch (cause) { setError(cause instanceof Error ? cause.message : "添加证据失败，请重试。"); }
    finally { setBusy(false); }
  };
  return <Modal open={open} onClose={onClose} title="添加原文证据" description="只提交文字、页码和主张；服务端会重新定位并计算 bbox，客户端坐标不会被信任。" footer={<><Button variant="ghost" onClick={onClose}>取消</Button><Button variant="primary" loading={busy} onClick={() => void submit()}>添加证据</Button></>}>
    <blockquote className="selection-quote">{selection?.quote}</blockquote>
    <label className="field"><span>关联主张</span><Select value={claimId} onChange={(event) => setClaimId(event.target.value)}><option value="">选择主张</option>{claims.map((claim) => <option value={claim.id} key={claim.id}>{claim.text}</option>)}</Select></label>
    <label className="field"><span>证据关系</span><Select value={relation} onChange={(event) => setRelation(event.target.value as Evidence["relation"])}><option value="supports">支持</option><option value="contradicts">反驳</option><option value="qualifies">限定</option><option value="context">背景</option></Select></label>
    {error ? <p className="error-text" role="alert">{error}</p> : null}
  </Modal>;
}
