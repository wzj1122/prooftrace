"use client";

import { useState } from "react";
import { CheckCircle2, XCircle } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Modal } from "@/components/ui/Modal";
import type { ReviewIssueFull } from "./types";

export function finishChecks(issues: ReviewIssueFull[]) {
  return [
    { label: "没有未解决的 blocker", valid: !issues.some((issue) => issue.severity === "blocker" && !["resolved", "dismissed"].includes(issue.status)) },
    { label: "所有 major 均已分配", valid: !issues.some((issue) => issue.severity === "major" && !["resolved", "dismissed"].includes(issue.status) && !issue.assignee_id) },
    { label: "没有 pending_recheck 问题", valid: !issues.some((issue) => issue.status === "pending_recheck") },
  ];
}
export function FinishReviewDialog({ open, issues, busy, error, onClose, onFinish }: { open: boolean; issues: ReviewIssueFull[]; busy?: boolean; error?: string | null; onClose: () => void; onFinish: () => Promise<void> }) {
  const [confirmed, setConfirmed] = useState(false);
  const checks = finishChecks(issues);
  const valid = checks.every((check) => check.valid);
  return <Modal open={open} onClose={onClose} title="完成审稿" description="完成后场次将进入 completed。系统会再次校验，不会在前端伪造完成状态。" footer={<><Button variant="ghost" onClick={onClose}>取消</Button><Button variant="primary" disabled={!valid || !confirmed || busy} loading={busy} onClick={() => void onFinish()}>确认完成审稿</Button></>}><ul className="finish-checks">{checks.map((check) => <li key={check.label}>{check.valid ? <CheckCircle2 color="var(--status-success)" /> : <XCircle color="var(--status-danger)" />}<span>{check.label}</span><BadgeCheck valid={check.valid} /></li>)}</ul><label className="check-field"><input type="checkbox" checked={confirmed} onChange={(event) => setConfirmed(event.target.checked)} />我已检查上述风险，确认提交完成审稿。</label>{error ? <p className="error-text" role="alert">{error}</p> : null}</Modal>;
}
function BadgeCheck({ valid }: { valid: boolean }) { return <span className={`text-xs ${valid ? "t-secondary" : "error-text"}`}>{valid ? "通过" : "未通过"}</span>; }
