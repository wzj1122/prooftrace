"use client";

import { Button } from "@/components/ui/Button";
import { Modal } from "@/components/ui/Modal";
import type { ReviewIssueFull } from "./types";

export function IssueConflictDialog({ open, attempted, server, onClose, onUseServer, onRetry }: { open: boolean; attempted?: { status: string; note: string }; server?: ReviewIssueFull; onClose: () => void; onUseServer: () => void; onRetry: () => void }) {
  return <Modal open={open} onClose={onClose} title="问题版本冲突" description="其他成员已更新此问题。当前操作没有生效，请查看差异后重试。" footer={<><Button onClick={onUseServer} disabled={!server}>使用服务器版本</Button><Button variant="primary" onClick={onRetry} disabled={!server}>保留操作并重试</Button></>}><div className="form-grid"><section><h3>我的操作</h3><p className="mt-2">{attempted?.status ?? "更新字段"}</p><p className="text-sm t-secondary">{attempted?.note}</p></section><section><h3>服务器当前状态</h3><p className="mt-2">{server?.status ?? "正在读取…"}</p><p className="text-sm t-secondary">{server?.resolution_summary ?? server?.title}</p></section></div></Modal>;
}
