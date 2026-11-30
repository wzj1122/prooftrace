"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useHydratedSearchParams } from "@/lib/useHydratedSearchParams";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Eye, FilePlus2 } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { Button } from "@/components/ui/Button";
import { ErrorState } from "@/components/ui/ErrorState";
import { Input } from "@/components/ui/Input";
import { Modal } from "@/components/ui/Modal";
import { Select } from "@/components/ui/Select";
import { useToast } from "@/components/ui/Toast";
import { useAuth } from "@/features/auth/AuthProvider";
import { apiRequest, ApiError, downloadBlob, getIfMatch, idempotencyKey } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import { severityLabels, statusLabel } from "@/lib/labels";
import type { Project, ProjectRole, TaskStatus } from "@/lib/types";
import { IssueTransitionDialog } from "@/features/review/IssueTransitionDialog";
import { deliveryStyles } from "./delivery.css";
import { ExportReportDialog, useReportPolling } from "./ExportReportDialog";
import { anchorRate, plannedTransition } from "./logic";
import { ReportHistory } from "./ReportHistory";
import { ReportPreview } from "./ReportPreview";
import { ReportSidebar } from "./ReportSidebar";
import { ReviewTaskBoard } from "./ReviewTaskBoard";
import { TaskDetailDrawer } from "./TaskDetailDrawer";
import type { IssueSummary, ProjectReport, ProjectTask } from "./types";

interface MoveRequest { task: ProjectTask; target: TaskStatus }
interface MoveConflict { task: ProjectTask; target: TaskStatus; note: string; issue: IssueSummary }
interface ProjectMember { user_id: string; name: string; role: ProjectRole }
const taskStatusText: Record<TaskStatus, string> = { todo: "待办", in_progress: "进行中", in_review: "待复核", done: "完成", blocked: "阻塞" };
const roleText: Record<ProjectRole, string> = { owner: "负责人", editor: "编辑", reviewer: "复核人", viewer: "只读" };
export function DeliveryPage() {
  const params = useHydratedSearchParams();
  const projectId = params?.get("project") ?? "";
  const claimId = params?.get("claim") ?? undefined;
  const { session, status } = useAuth();
  const authenticated = status === "authenticated";
  const canEdit = authenticated && session?.user.role !== "viewer" && session?.user.member_id !== "user_chen";
  const queryClient = useQueryClient();
  const { toast } = useToast();
  const [filter, setFilter] = useState("all");
  const [severity, setSeverity] = useState("all");
  const [assignee, setAssignee] = useState("all");
  const [due, setDue] = useState("all");
  const [query, setQuery] = useState("");
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => { const timer = setInterval(() => setNow(Date.now()), 60000); return () => clearInterval(timer); }, []);
  const [exportOpen, setExportOpen] = useState(false);
  const [previewOpen, setPreviewOpen] = useState(false);
  const [selectedTask, setSelectedTask] = useState<ProjectTask | undefined>();
  const [move, setMove] = useState<MoveRequest | null>(null);
  const [conflict, setConflict] = useState<MoveConflict | null>(null);
  const updateUrl = useCallback((changes: Record<string, string | null>) => { const url = new URL(window.location.href); Object.entries(changes).forEach(([key, value]) => value ? url.searchParams.set(key, value) : url.searchParams.delete(key)); window.history.replaceState(null, "", `${url.pathname}${url.search}${url.hash}`); }, []);
  const projects = useQuery({ queryKey: ["delivery", "projects"], queryFn: () => apiRequest<{ items: Project[] }>("/projects"), enabled: authenticated });
  useEffect(() => { if (params && !projectId && projects.data?.items[0]) updateUrl({ project: projects.data.items[0].id }); }, [params, projectId, projects.data, updateUrl]);
  const project = useQuery({ queryKey: ["projects", "detail", projectId], queryFn: () => apiRequest<Project>(`/projects/${projectId}`), enabled: authenticated && !!projectId });
  const projectMembers = useQuery({ queryKey: ["projects", "members", projectId], queryFn: () => apiRequest<{ items: ProjectMember[]; next_cursor?: string | null }>(`/projects/${projectId}/members?limit=100`), enabled: authenticated && !!projectId });
  const members = useMemo(() => {
    const listed = projectMembers.data?.items ?? [];
    if (session && !listed.some((member) => member.user_id === session.user.id)) return [...listed, { user_id: session.user.id, name: session.user.name, role: session.user.role ?? "viewer" }];
    return listed;
  }, [projectMembers.data, session]);
  const tasks = useQuery({ queryKey: ["delivery", "tasks", projectId], queryFn: async () => {
    const list = await apiRequest<{ items: Omit<ProjectTask, "issue">[] }>(`/projects/${projectId}/tasks?limit=100`);
    return Promise.all(list.items.map(async (task) => ({ ...task, issue: await apiRequest<IssueSummary>(`/issues/${task.issue_id}`) })));
  }, enabled: authenticated && !!projectId, refetchInterval: 5000 });
  const reports = useReportPolling(projectId);
  const reportList = reports.data?.items ?? [];
  const latestReady = reportList.find((report) => report.status === "ready");
  const selectedReport = reportList.find((report) => report.id === params?.get("report")) ?? latestReady;
  const snapshot = useQuery({ queryKey: ["reports", "preview", selectedReport?.id], queryFn: () => apiRequest<{ statistics?: { valid_anchors?: number; evidence?: number } }>(`/reports/${selectedReport?.id}/preview`), enabled: !!selectedReport });
  const taskList = useMemo(() => tasks.data ?? [], [tasks.data]);
  const assigneeOptions = useMemo(() => Array.from(new Set([...members.map((member) => member.user_id), ...taskList.map((task) => task.assignee_id ?? task.issue?.assignee_id).filter((id): id is string => !!id)])), [members, taskList]);
  const assigneeLabel = (id: string) => {
    const member = members.find((item) => item.user_id === id);
    return member ? `${member.name}（${roleText[member.role] ?? member.role}${member.user_id === session?.user.id ? "，当前成员" : ""}）` : "未知成员";
  };
  const resolved = taskList.filter((task) => task.status === "done").length;
  const blockers = taskList.filter((task) => task.issue?.severity === "blocker" && task.status !== "done").length;
  const anchorStats = snapshot.data?.statistics;
  const hasSnapshot = Boolean(snapshot.data);
  const evidenceTotal = anchorStats?.evidence ?? 0;
  const rate = hasSnapshot && evidenceTotal > 0 ? anchorRate(anchorStats?.valid_anchors ?? 0, evidenceTotal) : null;
  const filtered = useMemo(() => taskList.filter((task) => (filter === "all" || (filter === "unresolved" ? task.status !== "done" : filter === "done" ? task.status === "done" : task.issue?.severity === filter)) && (severity === "all" || task.issue?.severity === severity) && (assignee === "all" || (assignee === "none" ? !task.assignee_id : task.assignee_id === assignee)) && (due === "all" || (due === "overdue" ? !!task.due_at && new Date(task.due_at).getTime() < now && task.status !== "done" : !!task.due_at && new Date(task.due_at).getTime() - now < 7 * 86400000)) && (!query || task.title.toLocaleLowerCase().includes(query.toLocaleLowerCase()))), [taskList, filter, severity, assignee, due, query, now]);
  const executeMove = async (request: MoveRequest, note = "", serverIssue?: IssueSummary) => {
    let currentIssue = serverIssue ?? request.task.issue;
    if (!currentIssue) throw new Error("任务缺少关联问题。");
    if (request.task.status === request.target) return;
    const plan = plannedTransition({ ...request.task, issue: currentIssue }, request.target);
    if ("error" in plan) throw new Error(plan.error);
    for (const step of plan.steps) {
      const assigneeId: string | null | undefined = currentIssue.assignee_id ?? request.task.assignee_id ?? session?.user.id;
      if (step === "assigned" && !assigneeId) throw new Error("分配问题前请选择项目成员作为负责人。");
      currentIssue = await apiRequest<IssueSummary>(`/issues/${currentIssue.id}/transitions`, {
        method: "POST",
        headers: { "If-Match": getIfMatch(currentIssue.version ?? 1), "Idempotency-Key": idempotencyKey() },
        body: {
          to_status: step,
          ...(["pending_recheck", "resolved", "dismissed"].includes(step) ? { note: note || null } : {}),
          ...(step === "assigned" ? { assignee_id: assigneeId } : {}),
        },
      });
    }
    setMove(null); setConflict(null); await queryClient.invalidateQueries({ queryKey: ["delivery", "tasks", projectId] }); toast("任务已按真实状态机更新。", { variant: "success" });
  };
  const handleMove = async (request: MoveRequest, note = "", serverIssue?: IssueSummary) => {
    try { await executeMove(request, note, serverIssue); }
    catch (cause) {
      if (cause instanceof ApiError && cause.status === 409) {
        try { const [task, issue] = await Promise.all([apiRequest<ProjectTask>(`/tasks/${request.task.id}`), apiRequest<IssueSummary>(`/issues/${request.task.issue_id}`)]); setConflict({ ...request, task, note, issue }); }
        catch { toast("任务版本冲突，且无法读取服务器版本。", { variant: "error" }); }
      } else toast(cause instanceof Error ? cause.message : "任务更新失败。", { variant: "error" });
    }
  };
  const requestMove = (task: ProjectTask, target: TaskStatus) => {
    const plan = plannedTransition(task, target);
    if ("error" in plan) { toast(plan.error, { variant: "warning" }); return; }
    if (plan.needsNote) setMove({ task, target }); else void handleMove({ task, target });
  };
  const download = async (report: ProjectReport) => { try { const extension = report.format === "markdown" ? "md" : report.format === "graph_png" ? "png" : report.format; const { blob, filename: downloadedName } = await downloadBlob(`/reports/${report.id}/file`, `prooftrace-v${report.version}.${extension}`); const filename = downloadedName.replace(/\.markdown$/i, ".md"); const url = URL.createObjectURL(blob); const link = document.createElement("a"); link.href = url; link.download = filename; document.body.append(link); link.click(); link.remove(); setTimeout(() => URL.revokeObjectURL(url), 0); toast("报告下载已开始。", { variant: "success" }); } catch (cause) { toast(cause instanceof Error ? cause.message : "下载失败。", { variant: "error" }); } };
  const retry = async (report: ProjectReport) => { try { await apiRequest(`/reports/${report.id}/retry`, { method: "POST", headers: { "Idempotency-Key": idempotencyKey() } }); await queryClient.invalidateQueries({ queryKey: ["reports", "project", projectId] }); } catch (cause) { toast(cause instanceof Error ? cause.message : "重试失败。", { variant: "error" }); } };
  if (status === "loading") return <main className="page-placeholder">正在恢复登录状态…</main>;
  const stats = [{ id: "all", label: "审稿问题总数", value: taskList.length, note: "项目任务投影" }, { id: "done", label: "已解决", value: resolved, note: taskList.length ? `${Math.round(resolved / taskList.length * 100)}% 完成` : "尚无问题" }, { id: "blocker", label: "阻塞问题", value: blockers, note: "未解决的阻塞问题" }, { id: "anchors", label: "证据锚定率", value: !hasSnapshot ? "—" : evidenceTotal === 0 ? "0%" : `${rate ?? 0}%`, note: !hasSnapshot ? "尚未生成报告" : evidenceTotal === 0 ? "报告暂无证据" : `来自报告 v${selectedReport?.version ?? "—"} 快照` }];
  return <AppShell active="delivery" projectId={projectId}><style>{deliveryStyles}</style><div className="delivery-page"><header className="delivery-heading"><div className="grow"><h1 className="page-title">交付台</h1><p>{project.data?.name ?? "正在加载项目"} · 最近同步 {tasks.dataUpdatedAt ? formatDateTime(new Date(tasks.dataUpdatedAt).toISOString()) : "—"}</p></div><Button size="sm" disabled={!selectedReport} onClick={() => setPreviewOpen(true)}><Eye size={15} />预览报告</Button><Button size="sm" variant="primary" disabled={!projectId || !canEdit} title={canEdit ? undefined : "只读成员不能生成报告"} onClick={() => setExportOpen(true)}><FilePlus2 size={15} />导出报告</Button></header>
    {!authenticated ? <div className="placeholder-card"><h2>登录后查看交付数据</h2><p>任务、审稿结果与报告文件均需要项目权限。</p></div> : <>
      <section className="delivery-stats" aria-label="交付统计">{stats.map((stat) => <button type="button" className="stat-card" key={stat.id} aria-pressed={filter === stat.id} onClick={() => setFilter(stat.id === "anchors" ? "all" : stat.id)}><span className="stat-card-label">{stat.label}</span><strong className="stat-card-value">{tasks.isLoading && stat.id !== "anchors" ? "—" : stat.value}</strong><span className="stat-card-note">{stat.note}</span></button>)}</section>
      {projectMembers.error ? <p className="inline-error" role="alert">成员列表加载失败，负责人筛选暂使用当前成员和未知成员名称。</p> : null}
      <div className="delivery-toolbar"><Input type="search" aria-label="搜索任务" placeholder="搜索任务" value={query} onChange={(event) => setQuery(event.target.value)} /><label className="field"><span>严重度</span><Select aria-label="任务严重度筛选" value={severity} onChange={(event) => setSeverity(event.target.value)}><option value="all">全部</option>{Object.entries(severityLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</Select></label><label className="field"><span>负责人</span><Select aria-label="负责人筛选" value={assignee} onChange={(event) => setAssignee(event.target.value)}><option value="all">全部</option><option value="none">未分配</option>{assigneeOptions.map((id) => <option key={id} value={id}>{assigneeLabel(id)}</option>)}</Select></label><label className="field"><span>截止时间</span><Select aria-label="截止时间筛选" value={due} onChange={(event) => setDue(event.target.value)}><option value="all">全部</option><option value="overdue">已逾期</option><option value="week">7 天内</option></Select></label><Button size="sm" variant="ghost" onClick={() => { setFilter("all"); setSeverity("all"); setAssignee("all"); setDue("all"); setQuery(""); }}>清除筛选</Button></div>
      {!projectId ? <p className="feature-empty">正在定位可访问项目…</p> : tasks.isLoading ? <p className="feature-empty" role="status">正在加载任务与关联问题…</p> : tasks.error ? <ErrorState title="任务加载失败" description={tasks.error instanceof Error ? tasks.error.message : "请重试"} onRetry={() => void tasks.refetch()} /> : taskList.length ? <div className="delivery-grid"><section className="delivery-board-panel" aria-label="任务看板"><div className="feature-panel-header"><div><h2>审稿任务</h2><p className="text-xs t-secondary">{filtered.length} / {taskList.length} · 拖拽或使用卡片下拉框更新</p></div><BadgeLabel canEdit={canEdit} /></div><div className="task-board-scroll"><ReviewTaskBoard tasks={filtered} canEdit={canEdit} onMove={requestMove} onOpen={(task) => { setSelectedTask(task); updateUrl({ task: task.id }); }} /></div></section><ReportSidebar report={selectedReport} onExpand={() => setPreviewOpen(true)} onDownload={(report) => void download(report)} /></div> : <div className="placeholder-card"><h2>还没有审稿任务</h2><p>先在证据工作台创建问题，或开始一次真实审稿。</p><a className="btn btn-primary btn-sm mt-3" href={`/review.html?project=${encodeURIComponent(projectId)}`}>开始审稿</a></div>}
      <ReportHistory reports={reportList} selectedId={selectedReport?.id} onSelect={(report) => { updateUrl({ report: report.id }); setPreviewOpen(true); }} onDownload={(report) => void download(report)} onRetry={(report) => void retry(report)} />
    </>}
  </div>
  <ExportReportDialog open={exportOpen} projectId={projectId} claimId={claimId} reports={reportList} onClose={() => setExportOpen(false)} onDownload={(report) => void download(report)} onPreview={(report) => { updateUrl({ report: report.id }); setPreviewOpen(true); }} />
  <ReportPreview report={selectedReport} open={previewOpen} onClose={() => setPreviewOpen(false)} onDownload={(report) => void download(report)} />
  <TaskDetailDrawer task={selectedTask} projectId={projectId} assigneeName={selectedTask && (selectedTask.assignee_id ?? selectedTask.issue?.assignee_id) ? assigneeLabel(selectedTask.assignee_id ?? selectedTask.issue?.assignee_id ?? "") : undefined} onClose={() => { setSelectedTask(undefined); updateUrl({ task: null }); }} />
  <IssueTransitionDialog open={!!move} target={move?.target ?? null} issueTitle={move?.task.title ?? ""} onClose={() => setMove(null)} onConfirm={(_target, note) => move ? handleMove(move, note) : Promise.resolve()} />
  <Modal open={!!conflict} onClose={() => setConflict(null)} title="任务版本冲突" description="其他成员已修改任务或问题。当前操作没有生效，请比较后重试。" footer={<><Button onClick={() => { setConflict(null); void tasks.refetch(); }}>使用服务器版本</Button><Button variant="primary" onClick={() => conflict ? void handleMove({ task: conflict.task, target: conflict.target }, conflict.note, conflict.issue) : undefined}>保留操作并重试</Button></>}><div className="form-grid"><section><h3>目标状态</h3><p>{conflict ? taskStatusText[conflict.target] : "—"}</p><p>{conflict?.note}</p></section><section><h3>服务器当前状态</h3><p>{conflict ? `${taskStatusText[conflict.task.status]} / ${statusLabel(conflict.issue.status)}` : "—"}</p><p>{conflict?.issue.title}</p></section></div></Modal>
  </AppShell>;
}
function BadgeLabel({ canEdit }: { canEdit: boolean }) { return <span className="text-xs t-secondary">{canEdit ? "可更新" : "只读"}</span>; }
