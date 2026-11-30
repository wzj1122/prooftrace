"use client";

import { useState } from "react";
import { DEMO_MEMBERS, type DemoMemberId } from "../../lib/auth";
import { Avatar } from "../../components/ui/Avatar";
import { Badge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { Modal } from "../../components/ui/Modal";
import { useAuth } from "./AuthProvider";

export interface DemoLoginDialogProps { open: boolean; onClose: () => void }
export function DemoLoginDialog({ open, onClose }: DemoLoginDialogProps) {
  const { login } = useAuth();
  const [busy, setBusy] = useState<DemoMemberId | null>(null);
  const [error, setError] = useState<string | null>(null);
  const select = async (memberId: DemoMemberId) => {
    setBusy(memberId);
    setError(null);
    try { await login(memberId); onClose(); } catch (cause) { setError(cause instanceof Error ? cause.message : "登录失败，请重试。"); } finally { setBusy(null); }
  };
  return <Modal open={open} title="选择演示成员" description="使用固定演示身份登录。每个浏览器标签页拥有独立的短期会话。" onClose={() => { if (!busy) onClose(); }} footer={<Button variant="ghost" onClick={onClose} disabled={busy !== null}>取消</Button>}>
    <div className="member-list">{DEMO_MEMBERS.map((member) => <button key={member.member_id} type="button" className="member-option" disabled={busy !== null} onClick={() => void select(member.member_id)} aria-label={`${member.name} ${member.member_id} ${member.role}`}><Avatar name={member.name} color={member.color} /><span className="grow"><span className="member-name">{member.name}</span><br /><span className="member-id">{member.member_id}</span></span><Badge tone="outline">{member.role}</Badge></button>)}</div>
    {error ? <p className="error-text" role="alert">{error}</p> : null}
  </Modal>;
}
