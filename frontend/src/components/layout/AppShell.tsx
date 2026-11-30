"use client";

import { BookOpenCheck, ClipboardCheck, FileOutput } from "lucide-react";
import type { ReactNode } from "react";
import { MemberSwitcher } from "@/features/auth/MemberSwitcher";
import { deliveryUrl, reviewUrl, workspaceUrl } from "@/lib/urls";

export function AppShell({ active, projectId, sessionId, children }: { active: "workspace" | "review" | "delivery"; projectId: string; sessionId?: string; children: ReactNode }) {
  const items = [
    { key: "workspace", label: "证据工作台", href: workspaceUrl({ project: projectId }), icon: BookOpenCheck },
    { key: "review", label: "共同审稿室", href: reviewUrl({ project: projectId, session: sessionId }), icon: ClipboardCheck },
    { key: "delivery", label: "交付台", href: deliveryUrl({ project: projectId }), icon: FileOutput },
  ];
  return <div className="app-shell">
    <header className="topbar"><div className="logo"><span className="logo-mark" aria-hidden="true">P</span>ProofTrace</div><div className="project-context"><span className="pname">科研证据项目</span><span className="pq">论文 · 证据 · 审稿 · 交付</span></div><nav className="page-nav" aria-label="产品页面">{items.map((item) => { const Icon = item.icon; return <a key={item.key} href={item.href} className={active === item.key ? "active" : undefined} aria-current={active === item.key ? "page" : undefined}><Icon size={15} aria-hidden="true" />{item.label}</a>; })}</nav><div className="topbar-right"><MemberSwitcher /></div></header>
    <main className={`app-main${active === "delivery" ? "" : " app-main-fixed"}`}>{children}</main>
  </div>;
}
