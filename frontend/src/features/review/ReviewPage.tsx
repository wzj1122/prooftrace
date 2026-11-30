"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useHydratedSearchParams } from "@/lib/useHydratedSearchParams";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, FileText, ListFilter, Plus } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { ErrorState } from "@/components/ui/ErrorState";
import { Select } from "@/components/ui/Select";
import { useToast } from "@/components/ui/Toast";
import { useAuth } from "@/features/auth/AuthProvider";
import { apiRequest, ApiError, getIfMatch, idempotencyKey } from "@/lib/api";
import type { IssueStatus, Paper, Project, SourceAnchor } from "@/lib/types";
import type { Claim } from "@/features/workspace/EvidenceGraph";
import { ConnectionBanner } from "./ConnectionBanner";
import { CreateSessionDialog } from "./CreateSessionDialog";
import { FinishReviewDialog } from "./FinishReviewDialog";
import { IssueConflictDialog } from "./IssueConflictDialog";
import { IssueDetail } from "./IssueDetail";
import { IssueTransitionDialog } from "./IssueTransitionDialog";
import { PdfEvidenceViewer } from "./PdfEvidenceViewer";
import { PresenceBar } from "./PresenceBar";
import { ReviewIssueList } from "./ReviewIssueList";
import { reviewStyles } from "./review.css";
import type { ReviewIssueFull, ReviewSessionFull } from "./types";
import { useProjectEvidence } from "./useProjectEvidence";
import { useReviewSocket } from "./useReviewSocket";

export function ReviewPage() {
  const params = useHydratedSearchParams();
  const projectId = params?.get("project") ?? "";
  const sessionId = params?.get("session") ?? "";
  const selectedId = params?.get("issue") ?? "";
  const pageParam = params?.get("page");
  const requestedPage = pageParam ? Math.max(1, Number(pageParam) || 1) : undefined;
  const { session, status } = useAuth();
  const authenticated = status === "authenticated";
  const canEdit = authenticated && session?.user.role !== "viewer" && session?.user.member_id !== "user_chen";
  const queryClient = useQueryClient();
  const { toast } = useToast();
  const [mobilePanel, setMobilePanel] = useState<"issues" | "pdf" | "detail">("issues");
  const [createOpen, setCreateOpen] = useState(false);
  const [transitionTarget, setTransitionTarget] = useState<IssueStatus | null>(null);
  const [finishOpen, setFinishOpen] = useState(false);
  const [finishBusy, setFinishBusy] = useState(false);
  const [finishError, setFinishError] = useState<string | null>(null);
  const [conflict, setConflict] = useState<{ attempted: { status: string; note: string }; server?: ReviewIssueFull } | null>(null);
  const [anchorRequest, setAnchorRequest] = useState<SourceAnchor | undefined>();
  const updateUrl = useCallback((changes: Record<string, string | null>) => {
    const url = new URL(window.location.href);
    Object.entries(changes).forEach(([key, value]) => value ? url.searchParams.set(key, value) : url.searchParams.delete(key));
    window.history.replaceState(null, "", `${url.pathname}${url.search}${url.hash}`);
  }, []);
  const projects = useQuery({ queryKey: ["review", "projects"], queryFn: () => apiRequest<{ items: Project[] }>("/projects"), enabled: authenticated });
  useEffect(() => { if (params && !projectId && projects.data?.items[0]) updateUrl({ project: projects.data.items[0].id }); }, [params, projectId, projects.data, updateUrl]);
  const project = useQuery({ queryKey: ["projects", "detail", projectId], queryFn: () => apiRequest<Project>(`/projects/${projectId}`), enabled: authenticated && !!projectId });
  const papers = useQuery({ queryKey: ["papers", "list", projectId], queryFn: () => apiRequest<{ items: Paper[] }>(`/projects/${projectId}/papers`), enabled: authenticated && !!projectId });
  const reviewSessions = useQuery({ queryKey: ["reviews", "sessions", projectId], queryFn: () => apiRequest<{ items: ReviewSessionFull[]; next_cursor?: string | null }>(`/projects/${projectId}/review-sessions?limit=100`), enabled: authenticated && !!projectId });
  const sessionList = reviewSessions.data?.items;
  useEffect(() => {
    if (params && !sessionId && sessionList?.length) updateUrl({ session: (sessionList.find((item) => item.status === "active") ?? sessionList[0]).id });
  }, [params, sessionId, sessionList, updateUrl]);
  const reviewSession = useQuery({ queryKey: ["reviews", "session", sessionId], queryFn: () => apiRequest<ReviewSessionFull>(`/review-sessions/${sessionId}`), enabled: authenticated && !!sessionId });
  const issues = useQuery({ queryKey: ["reviews", "issues", sessionId], queryFn: () => apiRequest<{ items: ReviewIssueFull[] }>(`/review-sessions/${sessionId}/issues?limit=100`), enabled: authenticated && !!sessionId, refetchInterval: 5000 });
  const claims = useQuery({ queryKey: ["review", "claims", projectId], queryFn: () => apiRequest<{ items: Claim[] }>(`/projects/${projectId}/claims?limit=100`), enabled: authenticated && !!projectId });
  const projectMembers = useQuery({ queryKey: ["projects", "members", projectId], queryFn: () => apiRequest<{ items: { user_id: string; name: string; role: string }[]; next_cursor?: string | null }>(`/projects/${projectId}/members?limit=100`), enabled: authenticated && !!projectId });
  const members = useMemo(() => {
    const listed = projectMembers.data?.items ?? [];
    if (session && session.user && !listed.some((member) => member.user_id === session.user.id)) return [...listed, { user_id: session.user.id, name: session.user.name, role: String(session.user.role ?? "viewer") }];
    return listed;
  }, [projectMembers.data, session]);
  const assigneeLabel = useCallback((id?: string | null) => {
    if (!id) return "未分配";
    const member = members.find((item) => item.user_id === id);
    return member?.name?.trim() || "未知成员";
  }, [members]);
  const evidenceSummary = useProjectEvidence(claims.data?.items ?? [], papers.data?.items ?? []);
  const issue = useQuery({ queryKey: ["reviews", "issue", selectedId], queryFn: () => apiRequest<ReviewIssueFull>(`/issues/${selectedId}`), enabled: authenticated && !!selectedId });
  const realtime = useReviewSocket(sessionId, authenticated && !!sessionId, selectedId);
  const issueList = useMemo(() => issues.data?.items ?? [], [issues.data]);
  const selected = issue.data;
  const setIssue = useCallback((next: ReviewIssueFull) => {
    queryClient.setQueryData(["reviews", "issue", next.id], next);
    queryClient.setQueryData<{ items: ReviewIssueFull[] }>(["reviews", "issues", next.session_id], (current) => ({ items: current?.items.map((item) => item.id === next.id ? next : item) ?? [next] }));
  }, [queryClient]);
  useEffect(() => { if (params && !selectedId && issueList[0]) updateUrl({ issue: issueList[0].id, page: null }); }, [params, selectedId, issueList, updateUrl]);
  const selectIssue = (next: ReviewIssueFull) => {
    setAnchorRequest(undefined); setMobilePanel("pdf");
    updateUrl({ issue: next.id, page: next.anchor ? String(next.anchor.page_number) : null, evidence: null });
  };
  const openAnchor = (anchor: SourceAnchor) => { setAnchorRequest(anchor); setMobilePanel("pdf"); updateUrl({ paper: anchor.paper_id, page: String(anchor.page_number) }); };
  const performTransition = async (target: IssueStatus, note: string, base?: ReviewIssueFull) => {
    const current = base ?? selected;
    if (!current) throw new Error("请先选择问题。");
    const result = await apiRequest<ReviewIssueFull>(`/issues/${current.id}/transitions`, { method: "POST", headers: { "If-Match": getIfMatch(current.version), "Idempotency-Key": idempotencyKey() }, body: { to_status: target, note: note || null, assignee_id: target === "assigned" ? session?.user?.id : undefined } });
    setIssue(result); setConflict(null); setTransitionTarget(null);
    await queryClient.invalidateQueries({ queryKey: ["reviews"] });
    toast("问题状态已更新。", { variant: "success" });
  };
  const transition = async (target: IssueStatus, note = "", base?: ReviewIssueFull, showDialogError = false) => {
    if (!canEdit || !selected) return;
    try { await performTransition(target, note, base); }
    catch (cause) {
      if (cause instanceof ApiError && cause.status === 409 && cause.code === "VERSION_CONFLICT") {
        setTransitionTarget(null);
        try { const latest = await apiRequest<ReviewIssueFull>(`/issues/${selected.id}`); setIssue(latest); setConflict({ attempted: { status: target, note }, server: latest }); }
        catch { toast("发生版本冲突，且无法读取服务器版本。", { variant: "error" }); }
      } else {
        const friendly = cause instanceof ApiError && cause.code === "INVALID_TRANSITION"
          ? "当前状态需要先在原文中选择文字并添加为证据，再提交复核。"
          : cause instanceof Error ? cause.message : "状态更新失败。";
        toast(friendly, { variant: "error" });
        if (showDialogError) throw new Error(friendly);
      }
    }
  };
  const requestTransition = (target: IssueStatus) => {
    if (target === "triage") { void transition(target); return; }
    if (target === "assigned") { void transition(target, session?.user.id ? "由当前成员接续处理。" : ""); return; }
    setTransitionTarget(target);
  };
  const assign = async (assigneeId: string) => {
    if (!selected) return;
    try { const next = await apiRequest<ReviewIssueFull>(`/issues/${selected.id}`, { method: "PATCH", headers: { "If-Match": getIfMatch(selected.version), "Idempotency-Key": idempotencyKey() }, body: { assignee_id: assigneeId || null } }); setIssue(next); await queryClient.invalidateQueries({ queryKey: ["reviews"] }); toast("负责人已更新。", { variant: "success" }); }
    catch (cause) { toast(cause instanceof Error ? cause.message : "负责人更新失败。", { variant: "error" }); }
  };
  const finish = async () => {
    setFinishBusy(true); setFinishError(null);
    try { await apiRequest<ReviewSessionFull>(`/review-sessions/${sessionId}/complete`, { method: "POST", headers: { "Idempotency-Key": idempotencyKey() } }); setFinishOpen(false); await queryClient.invalidateQueries({ queryKey: ["reviews"] }); toast("审稿已完成。", { variant: "success" }); }
    catch (cause) { setFinishError(cause instanceof Error ? cause.message : "完成审稿失败。"); }
    finally { setFinishBusy(false); }
  };
  if (status === "loading") return <main className="page-placeholder">正在恢复登录状态…</main>;
  const typingNames = realtime.typing.filter((user) => user.issue_id === selectedId).map((user) => user.name ?? "成员");
  return <AppShell active="review" projectId={projectId} sessionId={sessionId || undefined}><style>{reviewStyles}</style><div className="review-page"><header className="review-heading"><div className="grow"><h1 className="page-title">协作审稿室</h1><p>{project.data?.name ?? "项目"} · {reviewSession.data?.title ?? "连接真实审稿场次"}</p></div>{reviewSession.data ? <Badge tone={reviewSession.data.status === "completed" ? "success" : "warning"}>{reviewSession.data.status}</Badge> : null}{canEdit && sessionId ? <Button variant="primary" size="sm" onClick={() => setFinishOpen(true)} disabled={reviewSession.data?.status === "completed"}><CheckCircle2 size={15} />完成审稿</Button> : null}</header>
    {!authenticated ? <div className="placeholder-card"><h2>登录后进入审稿室</h2><p>协作状态、问题、评论与原文均需要真实登录和项目权限。</p></div> : <>
      <div className="review-session-bar">{(sessionList?.length ?? 0) > 1 ? <label className="field grow"><span>审稿场次</span><Select aria-label="选择审稿场次" value={sessionId} onChange={(event) => updateUrl({ session: event.target.value, issue: null })}>{sessionList?.map((item) => <option key={item.id} value={item.id}>{item.title}（{item.status}）</option>)}{sessionId && !sessionList?.some((item) => item.id === sessionId) ? <option value={sessionId}>{reviewSession.data?.title ?? "当前链接的场次"}</option> : null}</Select></label> : null}{canEdit ? <Button variant="secondary" onClick={() => setCreateOpen(true)}><Plus size={15} />创建场次</Button> : null}</div>
      {!sessionId ? reviewSessions.isLoading ? <p className="feature-empty" role="status">正在发现项目审稿场次…</p> : reviewSessions.error ? <ErrorState title="审稿场次列表加载失败" description={reviewSessions.error instanceof Error ? reviewSessions.error.message : "无法加载项目场次，请重试。"} onRetry={() => void reviewSessions.refetch()} /> : <div className="placeholder-card"><h2>创建审稿场次</h2><p>此项目还没有审稿场次。选择论文并创建场次后即可开始协作审稿。</p></div> : reviewSession.isLoading ? <p className="feature-empty" role="status">正在加载审稿场次…</p> : reviewSession.error || issues.error ? <ErrorState title="审稿加载失败" description={reviewSession.error instanceof Error ? reviewSession.error.message : issues.error instanceof Error ? issues.error.message : "请重试"} onRetry={() => { void reviewSession.refetch(); void issues.refetch(); }} /> : <>
        <div className="review-live-status"><ConnectionBanner status={realtime.status} error={realtime.connectionError} onRetry={realtime.retry} /></div><PresenceBar users={realtime.presence} typing={realtime.typing} />
        <div className="mobile-panel-switch" aria-label="移动端审稿面板"><button aria-pressed={mobilePanel === "issues"} onClick={() => setMobilePanel("issues")}><ListFilter size={15} />问题</button><button aria-pressed={mobilePanel === "pdf"} onClick={() => setMobilePanel("pdf")}><FileText size={15} />原文</button><button aria-pressed={mobilePanel === "detail"} onClick={() => setMobilePanel("detail")}>详情</button></div>
        <div className="review-grid"><div data-mobile-panel="issues" data-active={mobilePanel === "issues"}><ReviewIssueList issues={issueList} selectedId={selectedId} currentUserId={session?.user.id} onSelect={selectIssue} /></div><div data-mobile-panel="pdf" data-active={mobilePanel === "pdf"}><PdfEvidenceViewer key={selectedId} issue={selected} papers={papers.data?.items ?? []} claims={claims.data?.items ?? []} projectId={projectId} pageRequest={requestedPage} canEdit={canEdit} onComment={openAnchor} onIssueCreated={() => void queryClient.invalidateQueries({ queryKey: ["reviews"] })} /></div><div data-mobile-panel="detail" data-active={mobilePanel === "detail"}><IssueDetail issue={selected} papers={papers.data?.items ?? []} canEdit={canEdit} typing={typingNames.length ? `${typingNames.join("、")} 正在输入…` : undefined} onTyping={() => selectedId ? realtime.sendTyping(selectedId) : undefined} anchorRequest={anchorRequest} onCommentAnchor={(anchor) => { setMobilePanel("pdf"); updateUrl({ paper: anchor.paper_id, page: String(anchor.page_number) }); }} onTransition={requestTransition} onAssign={(id) => void assign(id)} onAnchor={openAnchor} assigneeLabel={assigneeLabel} members={members} evidenceById={evidenceSummary.evidenceById} authorLabel={assigneeLabel} /></div></div>
      </>}
    </>}
  </div>
  <CreateSessionDialog open={createOpen} onClose={() => setCreateOpen(false)} projectId={projectId} papers={papers.data?.items ?? []} onCreated={(created) => { setCreateOpen(false); updateUrl({ project: created.project_id, session: created.id, issue: null }); void queryClient.invalidateQueries({ queryKey: ["reviews"] }); }} />
  <IssueTransitionDialog open={!!transitionTarget} target={transitionTarget} issueTitle={selected?.title ?? ""} onClose={() => setTransitionTarget(null)} onConfirm={(target, note) => transition(target as IssueStatus, note, undefined, true)} />
  <IssueConflictDialog open={!!conflict} attempted={conflict?.attempted} server={conflict?.server} onClose={() => setConflict(null)} onUseServer={() => { setConflict(null); void queryClient.invalidateQueries({ queryKey: ["reviews"] }); }} onRetry={() => conflict ? void transition(conflict.attempted.status as IssueStatus, conflict.attempted.note, conflict.server) : undefined} />
  <FinishReviewDialog open={finishOpen} issues={issueList} busy={finishBusy} error={finishError} onClose={() => setFinishOpen(false)} onFinish={finish} />
  </AppShell>;
}
