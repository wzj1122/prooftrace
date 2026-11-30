"use client";

import { useQuery } from "@tanstack/react-query";
import { FileText } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { severityLabel } from "@/lib/labels";
import { Button } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/EmptyState";
import { ErrorState } from "@/components/ui/ErrorState";
import type { ProjectReport, ReportSnapshot } from "./types";

export function ReportSidebar({ report, onExpand, onDownload }: { report?: ProjectReport; onExpand: () => void; onDownload: (report: ProjectReport) => void }) {
  const preview = useQuery({ queryKey: ["reports", "preview", report?.id], queryFn: () => apiRequest<ReportSnapshot>(`/reports/${report?.id}/preview`), enabled: !!report });
  const data = preview.data;
  return <aside className="report-sidebar feature-panel" aria-label="报告预览"><header className="feature-panel-header"><div><h2>报告预览</h2><p className="text-xs t-secondary">{report ? `${report.format} · v${report.version}` : "暂无快照"}</p></div>{report ? <Button size="sm" variant="ghost" onClick={onExpand}>展开</Button> : null}</header>{preview.isLoading ? <p className="feature-empty" role="status">正在读取快照…</p> : null}{preview.error ? <ErrorState title="快照加载失败" description={preview.error instanceof Error ? preview.error.message : "请重试"} onRetry={() => void preview.refetch()} /> : null}{data ? <div className="report-sidebar-scroll"><h3>{data.project?.name}</h3><p className="text-sm t-secondary">{data.project?.research_question}</p><dl className="report-stats"><dt>问题</dt><dd>{data.statistics?.issues ?? 0}</dd><dt>已解决</dt><dd>{data.statistics?.resolved ?? 0}</dd><dt>未解决</dt><dd>{data.statistics?.unresolved ?? 0}</dd><dt>有效锚点</dt><dd>{data.statistics?.valid_anchors ?? 0} / {data.statistics?.evidence ?? 0}</dd></dl><h4>论文</h4><ul>{data.papers?.map((paper, index) => <li key={paper.id ?? index}>{paper.title}</li>)}</ul><h4>未解决风险</h4>{data.unresolved_risks?.length ? <ul>{data.unresolved_risks.map((risk, index) => <li key={risk.id ?? index}>{risk.title} · {severityLabel(risk.severity)}</li>)}</ul> : <p className="t-secondary">没有未解决风险。</p>}{report?.status === "ready" ? <Button fullWidth variant="primary" onClick={() => onDownload(report)}>下载当前报告</Button> : null}</div> : !preview.isLoading && !preview.error ? <EmptyState icon={<FileText size={22} />} title={report ? "快照尚未就绪" : "尚无报告快照"} description={report ? "报告生成完成后，这里会显示统计、论文清单与未解决风险。" : "生成报告后，后端的不可变快照会在这里显示统计、论文与未解决风险。"} /> : null}</aside>;
}
