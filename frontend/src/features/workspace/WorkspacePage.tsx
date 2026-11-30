"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { GitBranch, PanelLeft, PanelRight, Table2 } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Modal } from "@/components/ui/Modal";
import { Select } from "@/components/ui/Select";
import { ErrorState } from "@/components/ui/ErrorState";
import { useToast } from "@/components/ui/Toast";
import { useAuth } from "@/features/auth/AuthProvider";
import { apiRequest, getIfMatch, idempotencyKey } from "@/lib/api";
import { reportScope } from "@/features/delivery/reportScope";
import type { Evidence, Matrix, MatrixCell, Paper, Project, ReviewIssue } from "@/lib/types";
import { PdfPreviewDialog } from "@/components/pdf/PdfPreviewDialog";
import type { PdfSelection } from "@/components/pdf/TextSelectionToolbar";
import { AddEvidenceDialog } from "./AddEvidenceDialog";
import { CellInspector } from "./CellInspector";
import { CreateIssueDialog, type IssueContext } from "./CreateIssueDialog";
import { EvidenceGraph, type Claim } from "./EvidenceGraph";
import { LiteratureMatrix } from "./LiteratureMatrix";
import { PaperPanel } from "./PaperPanel";
import { useMatrixAutosave } from "./useMatrixAutosave";
import { workspaceStyles } from "./workspace.css";

export function WorkspacePage() {
  const params = useSearchParams();
  const projectId = params.get("project") ?? "";
  const matrixId = params.get("matrix") ?? "";
  const sessionId = params.get("session") ?? undefined;
  const { session, status } = useAuth();
  const authenticated = status === "authenticated";
  const canEdit = authenticated && session?.user.role !== "viewer" && session?.user.member_id !== "user_chen" && !params.get("readonly");
  const queryClient = useQueryClient();
  const { toast } = useToast();
  const [view, setView] = useState(params.get("view") === "graph" ? "graph" : "matrix");
  const [mobilePanel, setMobilePanel] = useState<"papers" | "workspace" | "inspector">("workspace");
  const [inspectorOpen, setInspectorOpen] = useState(true);
  const [selectedCellId, setSelectedCellId] = useState(params.get("cell") ?? "");
  const [selectedPaperId, setSelectedPaperId] = useState(params.get("paper") ?? "");
  const [selectedClaimId, setSelectedClaimId] = useState(params.get("claim") ?? "");
  const [activeEvidenceId, setActiveEvidenceId] = useState(params.get("evidence") ?? "");
  const [page, setPage] = useState(Number(params.get("page")) || 1);
  const [pdfPaperId, setPdfPaperId] = useState(params.get("modal") === "pdf" ? params.get("paper") ?? "" : "");
  const [issueContext, setIssueContext] = useState<IssueContext | null>(params.get("modal") === "issue" ? { cell: undefined } : null);
  const [addSelection, setAddSelection] = useState<PdfSelection | null>(null);
  const [drafts, setDrafts] = useState<Record<string, MatrixCell>>({});
  const [latestMatrix, setLatestMatrix] = useState<Matrix | null>(null);
  const [createdIssue, setCreatedIssue] = useState<ReviewIssue | null>(null);

  const updateUrl = useCallback((changes: Record<string, string | null>) => {
    const url = new URL(window.location.href);
    Object.entries(changes).forEach(([key, value]) => value ? url.searchParams.set(key, value) : url.searchParams.delete(key));
    window.history.replaceState(null, "", `${url.pathname}${url.search}${url.hash}`);
  }, []);
  const projects = useQuery({ queryKey: ["workspace", "projects"], queryFn: () => apiRequest<{ items: Project[] }>("/projects"), enabled: authenticated });
  useEffect(() => {
    if (!projectId && projects.data?.items[0]) updateUrl({ project: projects.data.items[0].id });
  }, [projectId, projects.data, updateUrl]);
  const project = useQuery({ queryKey: ["projects", "detail", projectId], queryFn: () => apiRequest<Project>(`/projects/${projectId}`), enabled: authenticated && !!projectId });
  const papers = useQuery({ queryKey: ["papers", "list", projectId], queryFn: () => apiRequest<{ items: Paper[] }>(`/projects/${projectId}/papers`), enabled: authenticated && !!projectId, refetchInterval: (query) => query.state.data?.items.some((paper) => paper.parse_status === "queued" || paper.parse_status === "parsing") ? 3000 : false });
  const paperList = papers.data?.items ?? [];
  const matrices = useQuery({ queryKey: ["matrices", "list", projectId], queryFn: () => apiRequest<{ items: Matrix[]; next_cursor?: string | null }>(`/projects/${projectId}/matrices?limit=100`), enabled: authenticated && !!projectId });
  const matrixList = matrices.data?.items;
  useEffect(() => {
    if (!matrixId && matrixList?.[0]) updateUrl({ matrix: matrixList[0].id });
  }, [matrixId, matrixList, updateUrl]);
  const matrix = useQuery({ queryKey: ["matrices", "detail", matrixId], queryFn: () => apiRequest<Matrix>(`/matrices/${matrixId}`), enabled: authenticated && !!matrixId });
  const claims = useQuery({ queryKey: ["workspace", "claims", projectId], queryFn: () => apiRequest<{ items: Claim[] }>(`/projects/${projectId}/claims?limit=100`), enabled: authenticated && !!projectId });
  const evidence = useQuery({ queryKey: ["workspace", "evidence", projectId, claims.data?.items.map((claim) => claim.id).join(",")], queryFn: async () => {
    const lists = await Promise.all((claims.data?.items ?? []).map((claim) => apiRequest<{ items: Evidence[] }>(`/claims/${claim.id}/evidence`)));
    return lists.flatMap((list) => list.items);
  }, enabled: authenticated && !!projectId && !!claims.data?.items.length });

  const selectedCell = useMemo(() => {
    const base = matrix.data?.cells.find((cell) => cell.id === selectedCellId);
    return base ? drafts[base.id] ?? base : undefined;
  }, [matrix.data, selectedCellId, drafts]);
  const displayMatrix = useMemo(() => matrix.data ? { ...matrix.data, cells: matrix.data.cells.map((cell) => drafts[cell.id] ?? cell) } : undefined, [matrix.data, drafts]);
  const onSaved = useCallback((cell: MatrixCell) => {
    queryClient.setQueryData<Matrix>(["matrices", "detail", matrixId], (current) => current ? { ...current, cells: current.cells.map((item) => item.id === cell.id ? cell : item) } : current);
    setDrafts((current) => { const next = { ...current }; delete next[cell.id]; return next; });
  }, [matrixId, queryClient]);
  const autosave = useMatrixAutosave({ matrixId, onSaved, onError: (message) => toast(message, { variant: "error" }) });
  useEffect(() => {
    if (!autosave.conflict || !matrixId) return;
    let cancelled = false;
    void apiRequest<Matrix>(`/matrices/${matrixId}`).then((latest) => { if (!cancelled) { setLatestMatrix(latest); queryClient.setQueryData(["matrices", "detail", matrixId], latest); } }).catch(() => undefined);
    return () => { cancelled = true; };
  }, [autosave.conflict, matrixId, queryClient]);
  const editCell = (cell: MatrixCell) => { setDrafts((current) => ({ ...current, [cell.id]: cell })); autosave.edit(cell); if (!selectedCellId) setSelectedCellId(cell.id); };
  const selectCell = (cell: MatrixCell, revealInspector = true) => { setSelectedCellId(cell.id); setSelectedPaperId(cell.paper_id); if (revealInspector) setMobilePanel("inspector"); updateUrl({ cell: cell.id, paper: cell.paper_id }); };
  const openEvidence = (item: Evidence) => { setActiveEvidenceId(item.id ?? ""); setPdfPaperId(item.paper_id); setPage(item.page_number); updateUrl({ modal: "pdf", paper: item.paper_id, page: String(item.page_number), evidence: item.id ?? null }); };
  const openPaper = (paper: Paper) => { setPdfPaperId(paper.id); setSelectedPaperId(paper.id); setPage(1); updateUrl({ modal: "pdf", paper: paper.id, page: null, evidence: null }); };
  const createIssue = (context: IssueContext) => { setIssueContext(context); updateUrl({ modal: "issue" }); };
  const reorder = async (columns: string[]) => {
    if (!matrix.data) return;
    const previous = matrix.data;
    queryClient.setQueryData<Matrix>(["matrices", "detail", matrixId], { ...previous, columns });
    try {
      const saved = await apiRequest<Matrix>(`/matrices/${matrixId}`, { method: "PATCH", headers: { "If-Match": getIfMatch(previous.version), "Idempotency-Key": idempotencyKey() }, body: { columns } });
      queryClient.setQueryData<Matrix>(["matrices", "detail", matrixId], saved);
      toast("列顺序已保存。", { variant: "success" });
    }
    catch (cause) { queryClient.setQueryData(["matrices", "detail", matrixId], previous); toast(cause instanceof Error ? cause.message : "列排序保存失败。", { variant: "error" }); }
  };
  const createMatrix = async () => {
    const ready = paperList.filter((paper) => paper.parse_status === "ready");
    if (!ready.length) { toast("请先上传并等待至少一篇论文解析完成。", { variant: "warning" }); return; }
    try {
      const created = await apiRequest<Matrix>(`/projects/${projectId}/matrices`, { method: "POST", headers: { "Idempotency-Key": idempotencyKey() }, body: { name: "文献证据矩阵", paper_ids: ready.map((paper) => paper.id) } });
      updateUrl({ matrix: created.id }); await queryClient.invalidateQueries({ queryKey: ["matrices"] }); toast("初始矩阵已创建。", { variant: "success" });
    } catch (cause) { toast(cause instanceof Error ? cause.message : "创建矩阵失败。", { variant: "error" }); }
  };
  const exportGraph = async () => {
    try { await apiRequest(`/projects/${projectId}/reports`, { method: "POST", headers: { "Idempotency-Key": idempotencyKey() }, body: { format: "graph_png", include_resolved: true, ...reportScope(selectedClaimId) } }); toast("图谱导出任务已创建，请在交付台轮询并下载。", { variant: "success" }); }
    catch (cause) { toast(cause instanceof Error ? cause.message : "图谱导出失败。", { variant: "error" }); }
  };
  const pdfPaper = paperList.find((paper) => paper.id === pdfPaperId);
  const pdfEvidence = evidence.data?.filter((item) => item.paper_id === pdfPaperId) ?? [];

  if (status === "loading") return <main className="page-placeholder">正在恢复登录状态…</main>;
  return <AppShell active="workspace" projectId={projectId} sessionId={sessionId}><style>{workspaceStyles}</style><div className="workspace-page">
    <header className="workspace-heading"><div className="grow"><h1 className="page-title">证据工作台</h1><p>{project.data?.name ?? "正在加载项目"} · {project.data?.research_question ?? "连接论文、矩阵与原文证据"}</p></div><Badge tone={canEdit ? "success" : "neutral"}>{canEdit ? "可编辑" : "只读"}</Badge>{canEdit ? <Button size="sm" variant="primary" onClick={() => createIssue({})}>创建审稿问题</Button> : null}</header>
    {!authenticated ? <div className="placeholder-card"><h2>登录后连接真实项目</h2><p>请在右上角选择演示成员。论文、矩阵和 PDF 均需要鉴权访问。</p></div> : <>
      <div className="mobile-panel-switch" aria-label="移动端工作台面板"><button aria-pressed={mobilePanel === "papers"} onClick={() => setMobilePanel("papers")}><PanelLeft size={15} />论文</button><button aria-pressed={mobilePanel === "workspace"} onClick={() => setMobilePanel("workspace")}><Table2 size={15} />矩阵 / 图谱</button><button aria-pressed={mobilePanel === "inspector"} onClick={() => setMobilePanel("inspector")}><PanelRight size={15} />检查器</button></div>
      {!projectId ? <p className="feature-empty">正在定位可访问项目…</p> : null}
      <div className="workspace-grid">
        <div data-mobile-panel="papers" data-active={mobilePanel === "papers"}><PaperPanel projectId={projectId} papers={paperList} loading={papers.isLoading} error={papers.error instanceof Error ? papers.error.message : undefined} selectedId={selectedPaperId} canEdit={canEdit} onSelect={(paper) => { setSelectedPaperId(paper.id); updateUrl({ paper: paper.id }); }} onOpenPdf={openPaper} onRetry={(paper) => { void apiRequest(`/papers/${paper.id}/reparse`, { method: "POST", headers: { "Idempotency-Key": idempotencyKey() } }).then(() => queryClient.invalidateQueries({ queryKey: ["papers", "list", projectId] })).catch((cause: unknown) => toast(cause instanceof Error ? cause.message : "重试失败。", { variant: "error" })); }} onUploaded={() => void queryClient.invalidateQueries({ queryKey: ["papers", "list", projectId] })} /></div>
        <div className="workspace-center" data-mobile-panel="workspace" data-active={mobilePanel === "workspace"}>
          <div className="feature-toolbar"><div className="view-switch" aria-label="工作区视图"><button aria-pressed={view === "matrix"} onClick={() => { setView("matrix"); updateUrl({ view: "matrix" }); }}><Table2 size={14} />文献矩阵</button><button aria-pressed={view === "graph"} onClick={() => { setView("graph"); updateUrl({ view: "graph" }); }}><GitBranch size={14} />证据图谱</button></div><span className="grow" /><span className="text-xs t-secondary" aria-live="polite">{Object.values(autosave.states).includes("saving") ? "正在保存…" : Object.values(autosave.states).some((state) => state === "editing" || state === "error" || state === "conflict") ? "有未保存修改" : "所有修改已保存"}</span>{canEdit ? <Button size="sm" variant="ghost" onClick={() => setInspectorOpen((value) => !value)}>{inspectorOpen ? "收起检查器" : "打开检查器"}</Button> : null}{view === "graph" ? <Button size="sm" onClick={() => void exportGraph()}>导出当前图谱</Button> : null}</div>
          {(matrixList?.length ?? 0) > 1 ? <div className="feature-toolbar"><label className="field grow"><span>文献矩阵</span><Select aria-label="选择文献矩阵" value={matrixId} onChange={(event) => updateUrl({ matrix: event.target.value, cell: null, paper: null })}>{matrixList?.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}{matrixId && !matrixList?.some((item) => item.id === matrixId) ? <option value={matrixId}>{matrix.data?.name ?? "当前链接的矩阵"}</option> : null}</Select></label></div> : null}
          {matrixId ? matrix.isLoading ? <p className="feature-empty" role="status">正在加载文献矩阵…</p> : matrix.error ? <ErrorState title="矩阵加载失败" description={matrix.error instanceof Error ? matrix.error.message : "无法加载当前矩阵，请重试。"} onRetry={() => void matrix.refetch()} /> : displayMatrix ? view === "matrix" ? <LiteratureMatrix matrix={displayMatrix} papers={paperList} canEdit={canEdit} selectedId={selectedCellId} onSelect={selectCell} onEdit={editCell} onReorder={(columns) => void reorder(columns)} saveStates={autosave.states} onCreateIssue={(cell) => createIssue({ cell })} /> : <EvidenceGraph claims={claims.data?.items ?? []} evidence={evidence.data ?? []} papers={paperList} canEdit={canEdit} selectedClaimId={selectedClaimId} onSelectClaim={(id) => { setSelectedClaimId(id); updateUrl({ claim: id }); }} onOpenEvidence={openEvidence} onCreateIssue={(item) => createIssue({ evidence: item })} /> : null : matrices.isLoading ? <p className="feature-empty" role="status">正在发现项目文献矩阵…</p> : matrices.error ? <ErrorState title="矩阵列表加载失败" description={matrices.error instanceof Error ? matrices.error.message : "无法加载项目矩阵，请重试。"} onRetry={() => void matrices.refetch()} /> : matrixList?.length ? displayMatrix ? view === "matrix" ? <LiteratureMatrix matrix={displayMatrix} papers={paperList} canEdit={canEdit} selectedId={selectedCellId} onSelect={selectCell} onEdit={editCell} onReorder={(columns) => void reorder(columns)} saveStates={autosave.states} onCreateIssue={(cell) => createIssue({ cell })} /> : <EvidenceGraph claims={claims.data?.items ?? []} evidence={evidence.data ?? []} papers={paperList} canEdit={canEdit} selectedClaimId={selectedClaimId} onSelectClaim={(id) => { setSelectedClaimId(id); updateUrl({ claim: id }); }} onOpenEvidence={openEvidence} onCreateIssue={(item) => createIssue({ evidence: item })} /> : null : <div className="panel"><div className="panel-body"><h2>创建文献矩阵</h2><p className="t-secondary mt-2">此项目还没有文献矩阵。上传并解析论文后，可创建初始矩阵开始整理证据。</p>{canEdit ? <Button variant="primary" className="mt-4" onClick={() => void createMatrix()}>创建初始矩阵</Button> : null}</div></div>}
        </div>
        {inspectorOpen ? <div className="inspector-backdrop" aria-hidden="true" onClick={() => setInspectorOpen(false)} /> : null}
        <div data-mobile-panel="inspector" data-active={mobilePanel === "inspector"} data-open={inspectorOpen}><CellInspector cell={selectedCell} evidence={evidence.data ?? []} papers={paperList} canEdit={canEdit} onOpenEvidence={openEvidence} onCreateIssue={(item) => createIssue({ cell: selectedCell, evidence: item })} /></div>
      </div>
    </>}
    {createdIssue ? <div className="anchor-summary" role="status">问题已创建：{createdIssue.title} · <a href={`/review.html?project=${encodeURIComponent(projectId)}&session=${encodeURIComponent(createdIssue.session_id)}&issue=${encodeURIComponent(createdIssue.id)}`}>进入审稿室</a></div> : null}
  </div>
  {pdfPaper ? <PdfPreviewDialog open={!!pdfPaperId} onClose={() => { setPdfPaperId(""); updateUrl({ modal: null }); }} paper={pdfPaper} page={page} evidence={pdfEvidence} activeEvidenceId={activeEvidenceId} canEdit={canEdit} onPageChange={(next) => { setPage(next); updateUrl({ page: String(next) }); }} onEvidenceSelect={openEvidence} onCreateIssue={(selection) => createIssue({ selection })} onAddEvidence={(selection) => { if (!claims.data?.items.length) { toast("请先创建主张，再添加证据。", { variant: "warning" }); return; } setAddSelection(selection); }} /> : null}
  <CreateIssueDialog open={!!issueContext} onClose={() => { setIssueContext(null); updateUrl({ modal: null }); }} projectId={projectId} sessionId={sessionId} papers={paperList} context={issueContext ?? {}} onCreated={(issue) => { setIssueContext(null); setCreatedIssue(issue); updateUrl({ modal: null }); void queryClient.invalidateQueries({ queryKey: ["reviews"] }); toast("审稿问题已创建。", { variant: "success" }); }} />
  <AddEvidenceDialog open={!!addSelection} onClose={() => setAddSelection(null)} selection={addSelection} claims={claims.data?.items ?? []} onAdded={(item) => { setAddSelection(null); setActiveEvidenceId(item.id ?? ""); toast("证据已添加，等待人工核验。", { variant: "success" }); }} />
  <Modal open={!!autosave.conflict} onClose={autosave.discard} title="版本冲突" description="这条内容已被其他成员更新。你的本地修改仍保留，请比较后选择。" footer={<><Button onClick={() => { const server = latestMatrix?.cells.find((cell) => cell.id === autosave.conflict?.local.id); autosave.retry(server); if (server) setDrafts((current) => { const next = { ...current }; delete next[server.id]; return next; }); }}>使用服务器版本</Button><Button variant="primary" onClick={() => { const server = latestMatrix?.cells.find((cell) => cell.id === autosave.conflict?.local.id); if (!server) { toast("无法取得服务器版本，请稍后重试。", { variant: "warning" }); return; } autosave.retry(undefined, server.version); }}>保留我的修改并重试</Button></>}>
    <div className="form-grid"><section><h3>我的修改</h3><p className="mt-2">{autosave.conflict?.local.value}</p></section><section><h3>服务器版本</h3><p className="mt-2">{latestMatrix?.cells.find((cell) => cell.id === autosave.conflict?.local.id)?.value ?? "正在读取…"}</p></section></div>
  </Modal>
  </AppShell>;
}
