"use client";

import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { apiRequest, idempotencyKey } from "@/lib/api";
import type { ReportFormat } from "@/lib/types";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Modal } from "@/components/ui/Modal";
import { useToast } from "@/components/ui/Toast";
import type { ProjectReport } from "./types";
import { reportScope } from "./reportScope";

const formats: { id: ReportFormat; label: string; hint: string }[] = [{ id: "pdf", label: "PDF", hint: "正式交付文档" }, { id: "markdown", label: "Markdown", hint: "可编辑文本" }, { id: "csv", label: "CSV", hint: "问题与证据数据" }, { id: "graph_png", label: "当前图谱 PNG", hint: "一跳证据关系图" }];
const labels: Record<ProjectReport["status"], string> = { queued: "正在准备", generating: "正在生成", ready: "可下载", failed: "失败" };
export function ExportReportDialog({ open, projectId, claimId, reports, onClose, onDownload, onPreview }: { open: boolean; projectId: string; claimId?: string; reports: ProjectReport[]; onClose: () => void; onDownload: (report: ProjectReport) => void; onPreview: (report: ProjectReport) => void }) {
  const queryClient = useQueryClient();
  const { toast } = useToast();
  const [selected, setSelected] = useState<ReportFormat[]>(["pdf"]);
  const [createdIds, setCreatedIds] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const active = reports.filter((report) => createdIds.includes(report.id));
  const polling = active.some((report) => report.status === "queued" || report.status === "generating");
  const create = async () => {
    if (!selected.length) { setError("请至少选择一种格式。"); return; }
    setBusy(true); setError(null);
    try {
      const created = await Promise.all(selected.map((format) => apiRequest<ProjectReport>(`/projects/${projectId}/reports`, { method: "POST", headers: { "Idempotency-Key": idempotencyKey() }, body: { format, include_resolved: true, ...(format === "graph_png" ? reportScope(claimId) : {}) } })));
      setCreatedIds(created.map((report) => report.id)); await queryClient.invalidateQueries({ queryKey: ["reports", "project", projectId] }); toast("导出任务已创建，正在轮询后端状态。", { variant: "success" });
    } catch (cause) { setError(cause instanceof Error ? cause.message : "创建导出失败。"); }
    finally { setBusy(false); }
  };
  const retry = async (report: ProjectReport) => {
    try { await apiRequest(`/reports/${report.id}/retry`, { method: "POST", headers: { "Idempotency-Key": idempotencyKey() } }); await queryClient.invalidateQueries({ queryKey: ["reports", "project", projectId] }); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "重试失败。"); }
  };
  return <Modal open={open} onClose={onClose} title="导出报告" description="所有文件由后端生成，并通过鉴权 Blob 请求下载；前端不会伪造文件。" size="md" footer={<><Button variant="ghost" onClick={onClose}>关闭</Button><Button variant="primary" loading={busy} disabled={!selected.length || polling} onClick={() => void create()}>生成所选格式</Button></>}>
    <fieldset className="export-formats"><legend>选择格式（可多选）</legend>{formats.map((format) => <label className="export-format" key={format.id}><input type="checkbox" checked={selected.includes(format.id)} onChange={(event) => setSelected((current) => event.target.checked ? [...current, format.id] : current.filter((id) => id !== format.id))} /><span><strong>{format.label}</strong><small className="t-secondary">{format.hint}</small></span></label>)}</fieldset>
    {polling ? <p className="anchor-summary" role="status">正在每 2 秒轮询报告状态，页面关闭不会停止后端任务。</p> : null}
    {active.length ? <section className="export-jobs" aria-label="导出任务"><h3>本次导出</h3>{active.map((report) => <article key={report.id}><div className="row gap-2"><strong className="grow">{report.format} · v{report.version}</strong><Badge tone={report.status === "ready" ? "success" : report.status === "failed" ? "danger" : "warning"}>{labels[report.status]}</Badge></div>{report.status === "failed" ? <p className="error-text">{report.error ?? "后端生成失败。"}</p> : null}<div className="row gap-2 mt-2">{report.status === "ready" ? <><Button size="sm" variant="primary" onClick={() => onDownload(report)}>下载</Button><Button size="sm" onClick={() => onPreview(report)}>预览</Button></> : null}{report.status === "failed" ? <Button size="sm" onClick={() => void retry(report)}>重试</Button> : null}</div></article>)}</section> : null}
    {error ? <p className="error-text" role="alert">{error}</p> : null}
  </Modal>;
}

export function useReportPolling(projectId: string) {
  return useQuery({ queryKey: ["reports", "project", projectId], queryFn: () => apiRequest<{ items: ProjectReport[] }>(`/projects/${projectId}/reports?limit=100`), enabled: !!projectId, refetchInterval: (query) => query.state.data?.items.some((report) => report.status === "queued" || report.status === "generating") ? 2000 : false });
}
