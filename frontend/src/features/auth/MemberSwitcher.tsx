"use client";

import { ChevronDown, LogIn, LogOut } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Avatar } from "../../components/ui/Avatar";
import { Button } from "../../components/ui/Button";
import { DEMO_MEMBERS, type DemoMemberId } from "../../lib/auth";
import { DemoLoginDialog } from "./DemoLoginDialog";
import { useAuth } from "./AuthProvider";
import { useToast } from "../../components/ui/Toast";

export function MemberSwitcher() {
  const { session, login, signOut } = useAuth();
  const { toast } = useToast();
  const [loginOpen, setLoginOpen] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!menuOpen) return;
    const pointer = (event: PointerEvent) => { if (!root.current?.contains(event.target as Node)) setMenuOpen(false); };
    const key = (event: KeyboardEvent) => { if (event.key === "Escape") setMenuOpen(false); };
    document.addEventListener("pointerdown", pointer);
    document.addEventListener("keydown", key);
    return () => { document.removeEventListener("pointerdown", pointer); document.removeEventListener("keydown", key); };
  }, [menuOpen]);
  const switchMember = async (memberId: DemoMemberId) => {
    setBusy(true);
    try { await login(memberId); setMenuOpen(false); } catch (error) { toast(error instanceof Error ? error.message : "切换成员失败，请重试。", { variant: "error" }); } finally { setBusy(false); }
  };
  if (!session) return <><Button variant="secondary" size="sm" onClick={() => setLoginOpen(true)}><LogIn size={14} aria-hidden="true" />Sign in</Button><DemoLoginDialog open={loginOpen} onClose={() => setLoginOpen(false)} /></>;
  return <div className="member-switcher" ref={root}>
    <button type="button" className="current-member" aria-label={session.user.name} aria-expanded={menuOpen} aria-controls="member-menu" onClick={() => setMenuOpen((value) => !value)}><Avatar name={session.user.name} /><span className="ellipsis">{session.user.name}</span><ChevronDown size={14} aria-hidden="true" /></button>
    {menuOpen ? <div className="member-menu" id="member-menu" aria-label="切换演示成员">{DEMO_MEMBERS.map((member) => <button key={member.member_id} type="button" aria-current={session.user.member_id === member.member_id} disabled={busy} onClick={() => void switchMember(member.member_id)}><Avatar name={member.name} color={member.color} size="sm" /><span>{member.name}<br /><span className="member-id">{member.member_id}</span></span></button>)}<button type="button" className="logout" disabled={busy} onClick={() => { setMenuOpen(false); void signOut(); }}><LogOut size={14} aria-hidden="true" />退出登录</button></div> : null}
  </div>;
}
