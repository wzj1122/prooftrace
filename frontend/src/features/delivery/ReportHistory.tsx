"use client";

import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import type { ProjectReport } from "./types";
import { formatDateTime } from "@/lib/format";

const statusLabels = { queued: "准备中", generating: "生成中", ready: "可下载", failed: "失败" };
export function ReportHistory({ reports, selectedId, onSelect, onDownload, onRetry }: { reports: ProjectReport[]; selectedId?: string; onSelect: (report: ProjectReport) => void; onDownload: (report: ProjectReport) => void; onRetry: (report: ProjectReport) => void }) {
  return <section className="report-history" aria-label="报告历史"><header className="feature-panel-header"><div><h2>报告历史</h2><p className="text-xs t-secondary">不可变快照 · {reports.length} 份</p></div></header>{reports.length ? <ul>{reports.map((report) => <li key={report.id} className={report.id === selectedId ? "selected" : ""}><button type="button" className="report-history-select" onClick={() => onSelect(report)}><span className="row gap-2"><strong className="grow">{report.format} · v{report.version}</strong><Badge tone={report.status === "ready" ? "success" : report.status === "failed" ? "danger" : "warning"}>{statusLabels[report.status]}</Badge></span><time className="text-xs t-secondary" dateTime={report.created_at}>{formatDateTime(report.created_at)}</time>{report.error ? <span className="error-text">{report.error}</span> : null}</button><div className="row gap-2 report-history-actions">{report.status === "ready" ? <Button size="sm" variant="ghost" onClick={() => onDownload(report)}>下载</Button> : null}{report.status === "failed" ? <Button size="sm" variant="ghost" onClick={() => onRetry(report)}>重试</Button> : null}</div></li>)}</ul> : <p className="feature-empty">还没有报告。先生成一份带审计快照的交付报告。</p>}</section>;
}
