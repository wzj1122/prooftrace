"use client";

import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { Modal } from "@/components/ui/Modal";
import { Textarea } from "@/components/ui/Textarea";

const titles: Record<string, string> = { resolved: "解决并关闭问题", dismissed: "忽略问题", evidence_added: "退回补充证据", pending_recheck: "提交复核", assigned: "重新打开并分配", open: "恢复问题", triage: "开始分诊" };
export function IssueTransitionDialog({ open, target, issueTitle, onClose, onConfirm }: { open: boolean; target: string | null; issueTitle: string; onClose: () => void; onConfirm: (target: string, note: string) => Promise<void> }) {
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  if (!target) return null;
  const confirm = async () => { if (!note.trim()) { setError("此操作必须填写说明。"); return; } setBusy(true); setError(null); try { await onConfirm(target, note.trim()); setNote(""); } catch (cause) { setError(cause instanceof Error ? cause.message : "操作失败，请重试。"); } finally { setBusy(false); } };
  return <Modal open={open} onClose={onClose} title={titles[target] ?? "更新问题"} description={issueTitle} footer={<><Button variant="ghost" onClick={onClose}>取消</Button><Button variant="primary" loading={busy} onClick={() => void confirm()}>确认操作</Button></>}><label className="field"><span>{target === "resolved" ? "解决说明" : target === "dismissed" ? "忽略理由" : target === "pending_recheck" ? "复核说明" : "处理说明"}</span><Textarea autoFocus value={note} onChange={(event) => setNote(event.target.value)} maxLength={2000} placeholder="此说明将写入不可变的处理记录" /></label>{error ? <p className="error-text" role="alert">{error}</p> : null}</Modal>;
}
