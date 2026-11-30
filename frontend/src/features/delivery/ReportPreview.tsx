"use client";

import { useQuery } from "@tanstack/react-query";
import { apiRequest } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import { severityLabel, statusLabel } from "@/lib/labels";
import { Button } from "@/components/ui/Button";
import { ErrorState } from "@/components/ui/ErrorState";
import { Modal } from "@/components/ui/Modal";
import type { ProjectReport, ReportSnapshot } from "./types";

export function ReportPreview({ report, open, onClose, onDownload }: { report?: ProjectReport; open: boolean; onClose: () => void; onDownload: (report: ProjectReport) => void }) {
  const preview = useQuery({ queryKey: ["reports", "preview", report?.id], queryFn: () => apiRequest<ReportSnapshot>(`/reports/${report?.id}/preview`), enabled: open && !!report });
  const data = preview.data;
  return <Modal open={open} onClose={onClose} title="后端报告预览" description={report ? `版本 ${report.version} · ${report.format} · 内容来自生成时的不可变快照` : "请选择报告"} size="lg" footer={<><Button variant="ghost" onClick={onClose}>关闭</Button>{report?.status === "ready" ? <Button variant="primary" onClick={() => onDownload(report)}>下载报告</Button> : null}</>}>
    {preview.isLoading ? <p role="status">正在读取报告快照…</p> : null}{preview.error ? <ErrorState title="报告快照不可用" description={preview.error instanceof Error ? preview.error.message : "请重试"} onRetry={() => void preview.refetch()} /> : null}
    {data ? <article className="report-document"><header><p className="text-xs t-secondary">{data.generated_at ? `生成于 ${formatDateTime(data.generated_at)}` : "审计快照"}</p><h2>{data.project?.name ?? "项目报告"}</h2><p>{data.project?.research_question}</p>{data.session ? <p className="anchor-summary">场次：{data.session.title}</p> : null}</header>
      <section><h3>审稿概览</h3><dl className="report-stats"><dt>论文</dt><dd>{data.statistics?.papers ?? data.papers?.length ?? 0}</dd><dt>问题</dt><dd>{data.statistics?.issues ?? data.issues?.length ?? 0}</dd><dt>已解决</dt><dd>{data.statistics?.resolved ?? 0}</dd><dt>证据</dt><dd>{data.statistics?.evidence ?? data.evidence?.length ?? 0}</dd><dt>有效锚点</dt><dd>{data.statistics?.valid_anchors ?? 0}</dd></dl></section>
      <section><h3>论文清单</h3>{data.papers?.length ? <ul>{data.papers.map((paper, index) => <li key={paper.id ?? index}>{paper.title}{paper.page_count ? ` · ${paper.page_count} 页` : ""}</li>)}</ul> : <p className="t-secondary">快照中没有论文。</p>}</section>
      <section><h3>关键问题与处理结果</h3>{data.issues?.length ? <ul className="report-issue-list">{data.issues.map((issue) => <li key={issue.id}><strong>{issue.title}</strong><span className="text-xs t-secondary">{severityLabel(issue.severity)} · {statusLabel(issue.status)} · 证据 {issue.evidence_count ?? 0}</span><p>{issue.description}</p>{issue.resolution_summary ? <blockquote className="selection-quote">处理说明：{issue.resolution_summary}</blockquote> : null}</li>)}</ul> : <p className="t-secondary">本轮未发现问题；请结合论文清单确认检查范围。</p>}</section>
      <section><h3>未解决风险</h3>{data.unresolved_risks?.length ? <ul>{data.unresolved_risks.map((risk, index) => <li key={risk.id ?? index}><strong>{risk.title}</strong> · {severityLabel(risk.severity)}<p>{risk.description}</p></li>)}</ul> : <p className="t-secondary">没有未解决风险。</p>}</section>
      <section><h3>处理时间线</h3>{data.transitions?.length ? <ol className="report-timeline">{data.transitions.map((transition) => <li key={transition.id}><time dateTime={transition.created_at}>{formatDateTime(transition.created_at)}</time><span>{transition.from_status ? statusLabel(transition.from_status) : "创建"} → {statusLabel(transition.to_status)}</span>{transition.note ? <p>{transition.note}</p> : null}</li>)}</ol> : <p className="t-secondary">尚无状态转换记录。</p>}</section>
    </article> : null}
  </Modal>;
}
