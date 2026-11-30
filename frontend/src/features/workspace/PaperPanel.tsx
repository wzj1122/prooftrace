"use client";

import { useState } from "react";
import { FileText, RefreshCw, Upload } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { IconButton } from "@/components/ui/IconButton";
import { Input } from "@/components/ui/Input";
import { Skeleton } from "@/components/ui/Skeleton";
import type { Paper } from "@/lib/types";
import { PaperUploadDialog } from "./PaperUploadDialog";

const labels = { queued: "排队中", parsing: "解析中", ready: "可阅读", failed: "解析失败" };
export function PaperPanel({ papers, loading, error, selectedId, canEdit, projectId, onSelect, onOpenPdf, onRetry, onUploaded }: { papers: Paper[]; loading: boolean; error?: string; selectedId?: string; canEdit: boolean; projectId: string; onSelect: (paper: Paper) => void; onOpenPdf: (paper: Paper) => void; onRetry: (paper: Paper) => void; onUploaded: () => void }) {
  const [query, setQuery] = useState("");
  const [uploading, setUploading] = useState(false);
  const filtered = papers.filter((paper) => `${paper.title} ${paper.file_name}`.toLocaleLowerCase().includes(query.toLocaleLowerCase()));
  return <aside className="paper-panel feature-panel" aria-label="论文面板">
    <header className="feature-panel-header"><div><h2>论文</h2><p className="text-xs t-secondary">{papers.length} 篇</p></div>{canEdit ? <Button size="sm" variant="primary" onClick={() => setUploading(true)}><Upload size={14} />上传论文</Button> : null}</header>
    <div className="feature-padding"><Input type="search" aria-label="搜索论文" placeholder="搜索标题或文件名" value={query} onChange={(event) => setQuery(event.target.value)} /></div>
    <div className="paper-list">
      {loading && !papers.length ? [0, 1, 2].map((item) => <div className="feature-padding" key={item}><Skeleton className="sk-card" /></div>) : null}
      {error ? <p className="inline-error" role="alert">{error}</p> : null}
      {!loading && !filtered.length ? <p className="feature-empty">没有匹配的论文。可上传 PDF 开始建立证据工作台。</p> : null}
      {filtered.map((paper) => <article key={paper.id} className={`paper-card ${selectedId === paper.id ? "selected" : ""}`}>
        <button type="button" className="paper-select" onClick={() => onSelect(paper)} aria-pressed={selectedId === paper.id}><span className={`parse-dot parse-${paper.parse_status}`} aria-hidden="true" /><span className="grow"><strong>{paper.title}</strong><span className="text-xs t-secondary">{paper.page_count ? `${paper.page_count} 页` : "页数待解析"} · 版本 {paper.parse_version ?? 0}</span></span></button>
        <div className="row gap-2 paper-card-footer"><Badge tone={paper.parse_status === "ready" ? "success" : paper.parse_status === "failed" ? "danger" : "warning"}>{labels[paper.parse_status]}</Badge>{paper.parse_status === "failed" && canEdit ? <Button size="sm" variant="ghost" onClick={() => onRetry(paper)}><RefreshCw size={12} />重试</Button> : null}{paper.parse_status === "ready" ? <IconButton label={`打开 ${paper.title} 原文`} size="sm" onClick={() => onOpenPdf(paper)}><FileText size={15} /></IconButton> : null}</div>
        {paper.parse_status === "failed" && paper.parse_error ? <p className="error-text">{paper.parse_error}</p> : null}
        {(paper.parse_status === "queued" || paper.parse_status === "parsing") && <div className="parse-progress" role="status" aria-label={`${paper.title} 正在解析`}><span /></div>}
      </article>)}
    </div>
    <PaperUploadDialog open={uploading} projectId={projectId} onClose={() => setUploading(false)} onUploaded={() => { setUploading(false); onUploaded(); }} />
  </aside>;
}
