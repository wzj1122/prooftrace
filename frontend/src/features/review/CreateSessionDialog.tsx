"use client";

import { useState } from "react";
import { apiRequest, idempotencyKey } from "@/lib/api";
import type { Paper } from "@/lib/types";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Modal } from "@/components/ui/Modal";
import { Select } from "@/components/ui/Select";
import type { ReviewSessionFull } from "./types";

export function CreateSessionDialog({ open, projectId, papers, onClose, onCreated }: { open: boolean; projectId: string; papers: Paper[]; onClose: () => void; onCreated: (session: ReviewSessionFull) => void }) {
  const [title, setTitle] = useState("人工复核");
  const [mode, setMode] = useState<"single_paper" | "cross_paper">("cross_paper");
  const [selected, setSelected] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const ready = papers.filter((paper) => paper.parse_status === "ready");
  const submit = async () => {
    if (!selected.length) { setError("请至少选择一篇已解析论文。"); return; }
    setBusy(true); setError(null);
    try { const created = await apiRequest<ReviewSessionFull>(`/projects/${projectId}/review-sessions`, { method: "POST", headers: { "Idempotency-Key": idempotencyKey() }, body: { title, mode, paper_ids: selected, claim_ids: [] } }); onCreated(created); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "创建审稿场次失败。"); }
    finally { setBusy(false); }
  };
  return <Modal open={open} onClose={onClose} title="创建审稿场次" description="场次会运行后端确定性检查；后续问题由成员处理。" footer={<><Button variant="ghost" onClick={onClose}>取消</Button><Button variant="primary" loading={busy} onClick={() => void submit()}>创建并开始</Button></>}><label className="field"><span>场次名称</span><Input value={title} maxLength={200} onChange={(event) => setTitle(event.target.value)} /></label><label className="field"><span>审稿模式</span><Select value={mode} onChange={(event) => setMode(event.target.value as typeof mode)}><option value="cross_paper">跨文献审稿</option><option value="single_paper">单篇审稿</option></Select></label><fieldset className="paper-checklist"><legend>选择已解析论文</legend>{ready.map((paper) => <label className="check-field" key={paper.id}><input type="checkbox" checked={selected.includes(paper.id)} onChange={(event) => setSelected((current) => event.target.checked ? [...current, paper.id] : current.filter((id) => id !== paper.id))} />{paper.title}</label>)}{!ready.length ? <p className="feature-empty">暂无可用于审稿的已解析论文。</p> : null}</fieldset>{error ? <p className="error-text" role="alert">{error}</p> : null}</Modal>;
}
