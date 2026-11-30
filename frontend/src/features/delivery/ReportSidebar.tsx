"use client";

import { useQuery } from "@tanstack/react-query";
import { apiRequest } from "@/lib/api";
import { Button } from "@/components/ui/Button";
import { ErrorState } from "@/components/ui/ErrorState";
import type { ProjectReport, ReportSnapshot } from "./types";

export function ReportSidebar({ report, onExpand, onDownload }: { report?: ProjectReport; onExpand: () => void; onDownload: (report: ProjectReport) => void }) {
  const preview = useQuery({ queryKey: ["reports", "preview", report?.id], queryFn: () => apiRequest<ReportSnapshot>(`/reports/${report?.id}/preview`), enabled: !!report });
  const data = preview.data;
  return <aside className="report-sidebar feature-panel" aria-label="报告预览"><header className="feature-panel-header"><div><h2>报告预览</h2><p className="text-xs t-secondary">{report ? `${report.format} · v${report.version}` : "暂无快照"}</p></div>{report ? <Button size="sm" variant="ghost" onClick={onExpand}>展开</Button> : null}</header>{preview.isLoading ? <p className="feature-empty" role="status">正在读取快照…</p> : null}{preview.error ? <ErrorState title="快照加载失败" description={preview.error instanceof Error ? preview.error.message : "请重试"} onRetry={() => void preview.refetch()} /> : null}{data ? <div className="report-sidebar-scroll"><h3>{data.project?.name}</h3><p className="text-sm t-secondary">{data.project?.research_question}</p><dl className="report-stats"><dt>问题</dt><dd>{data.statistics?.issues ?? 0}</dd><dt>已解决</dt><dd>{data.statistics?.resolved ?? 0}</dd><dt>未解决</dt><dd>{data.statistics?.unresolved ?? 0}</dd><dt>有效锚点</dt><dd>{data.statistics?.valid_anchors ?? 0} / {data.statistics?.evidence ?? 0}</dd></dl><h4>论文</h4><ul>{data.papers?.map((paper, index) => <li key={paper.id ?? index}>{paper.title}</li>)}</ul><h4>未解决风险</h4>{data.unresolved_risks?.length ? <ul>{data.unresolved_risks.map((risk, index) => <li key={risk.id ?? index}>{risk.title} · {risk.severity}</li>)}</ul> : <p className="t-secondary">没有未解决风险。</p>}{report?.status === "ready" ? <Button fullWidth variant="primary" onClick={() => onDownload(report)}>下载当前报告</Button> : null}</div> : !preview.isLoading && !preview.error ? <p className="feature-empty">生成报告后，这里会显示后端不可变快照。</p> : null}</aside>;
}
