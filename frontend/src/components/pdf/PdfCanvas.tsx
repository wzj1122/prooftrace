"use client";

import { useCallback, useEffect, useRef, useState, type CSSProperties, type WheelEvent } from "react";
import { ChevronLeft, ChevronRight, Download, FileText, Minus, Plus, RotateCcw } from "lucide-react";
import type { PDFDocumentLoadingTask, PDFDocumentProxy } from "pdfjs-dist";
import type { components } from "@/lib/api.generated";
import type { Evidence, Paper, SourceAnchor } from "@/lib/types";
import { downloadBlob } from "@/lib/api";
import { Button } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/EmptyState";
import { ErrorState } from "@/components/ui/ErrorState";
import { IconButton } from "@/components/ui/IconButton";
import { Input } from "@/components/ui/Input";
import { Skeleton } from "@/components/ui/Skeleton";
import { HighlightLayer } from "./HighlightLayer";
import { TextSelectionToolbar, type PdfSelection } from "./TextSelectionToolbar";

interface Props {
  paper?: Paper; evidence?: Evidence[]; initialPage?: number; pageRequest?: number; activeEvidenceId?: string; showHighlights?: boolean; canEdit?: boolean;
  onPageChange?: (page: number) => void; onEvidenceSelect?: (evidence: Evidence) => void;
  onCreateIssue?: (selection: PdfSelection) => void; onAddEvidence?: (selection: PdfSelection) => void; onComment?: (selection: PdfSelection) => void;
}
interface PageText { text: string; left: number; top: number; width: number; height: number; font: number }
export type PaperSearchResponse = components["schemas"]["PaperSearchOut"];

export function PdfCanvas(props: Props) {
  const { paper } = props;
  if (!paper) return <section className="pdf-viewer" aria-label="PDF 原文">
    <div className="pdf-scroll">
      <EmptyState icon={<FileText size={28} aria-hidden="true" />} title="选择左侧证据后在此查看原文" description="在问题列表选择问题或点击证据锚点即可定位原文。" />
    </div>
  </section>;
  return <PdfCanvasBody {...props} paper={paper} />;
}

function PdfCanvasBody({ paper, evidence = [], initialPage = 1, pageRequest, activeEvidenceId, showHighlights = true, canEdit = true, onPageChange, onEvidenceSelect, onCreateIssue, onAddEvidence, onComment }: Props & { paper: Paper }) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const textRef = useRef<HTMLDivElement>(null);
  const pageRef = useRef<HTMLDivElement>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const pdfRef = useRef<PDFDocumentLoadingTask | null>(null);
  const renderTask = useRef<{ cancel: () => void } | null>(null);
  const [pdfDocument, setPdfDocument] = useState<PDFDocumentProxy | null>(null);
  const [page, setPage] = useState(() => Math.max(1, pageRequest ?? initialPage));
  const [lastPageRequest, setLastPageRequest] = useState(pageRequest);
  const [pageCount, setPageCount] = useState(paper.page_count ?? 0);
  const [zoom, setZoom] = useState(1);
  const [fitWidth, setFitWidth] = useState(false);
  const [size, setSize] = useState({ width: 612, height: 792, scale: 1 });
  const [containerW, setContainerW] = useState(0);
  const [text, setText] = useState<PageText[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [retry, setRetry] = useState(0);
  const [selection, setSelection] = useState<PdfSelection | null>(null);
  const [query, setQuery] = useState("");
  const [searching, setSearching] = useState(false);
  const callbacks = useRef({ onPageChange, onEvidenceSelect });
  useEffect(() => { callbacks.current = { onPageChange, onEvidenceSelect }; }, [onPageChange, onEvidenceSelect]);
  useEffect(() => {
    const el = scrollRef.current;
    if (!el) return;
    const update = () => setContainerW(Math.round(el.clientWidth));
    update();
    const observer = new ResizeObserver(update);
    observer.observe(el);
    return () => observer.disconnect();
  }, []);
  const displayedPage = Math.min(Math.max(1, page), pageCount || Math.max(1, page));
  if (pageRequest != null && pageRequest !== lastPageRequest) {
    setLastPageRequest(pageRequest);
    setPage(Math.max(1, Math.min(pageCount || pageRequest, pageRequest)));
  }
  useEffect(() => { const el = scrollRef.current; if (el) el.scrollTop = 0; }, [paper.id, displayedPage]);

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      try {
        const pdfjs = await import("pdfjs-dist");
        if (cancelled) return;
        setLoading(true); setError(null); setSelection(null);
        pdfjs.GlobalWorkerOptions.workerSrc = "/pdfjs/pdf.worker.min.mjs";
        const { blob } = await downloadBlob(`/papers/${paper.id}/content`, paper.file_name);
        if (cancelled) return;
        const task = pdfjs.getDocument({ data: await blob.arrayBuffer(), cMapUrl: "/pdfjs/cmaps/", cMapPacked: true, standardFontDataUrl: "/pdfjs/standard_fonts/" });
        pdfRef.current = task;
        const next = await task.promise;
        if (cancelled) { await task.destroy(); return; }
        setPdfDocument(next); setPageCount(next.numPages);
        setPage((current) => Math.min(Math.max(1, current), next.numPages));
      } catch (cause) {
        if (!cancelled) setError(cause instanceof Error ? cause.message : "PDF 加载失败，请重试或下载原文件。");
      } finally { if (!cancelled) setLoading(false); }
    })();
    return () => { cancelled = true; renderTask.current?.cancel(); const current = pdfRef.current; pdfRef.current = null; void current?.destroy(); };
  }, [paper.id, paper.file_name, retry]);

  useEffect(() => {
    if (!pdfDocument) return;
    const currentPage = displayedPage;
    let cancelled = false;
    void (async () => {
      try {
        const pdfPage = await pdfDocument.getPage(currentPage);
        if (cancelled) return;
        setLoading(true); setError(null);
        const base = pdfPage.getViewport({ scale: 1 });
        const measured = containerW || (pageRef.current?.parentElement?.clientWidth ?? 0);
        const containerWidth = Math.max(280, (measured || 700) - 32);
        const autoScale = Math.max(0.5, Math.min(2, containerWidth / base.width));
        const scale = autoScale * zoom;
        const viewport = pdfPage.getViewport({ scale });
        const canvas = canvasRef.current;
        if (!canvas) throw new Error("PDF 画布尚未准备好");
        const ratio = globalThis.devicePixelRatio || 1;
        canvas.width = Math.floor(viewport.width * ratio); canvas.height = Math.floor(viewport.height * ratio);
        canvas.style.width = `${viewport.width}px`; canvas.style.height = `${viewport.height}px`;
        const context = canvas.getContext("2d");
        if (!context) throw new Error("浏览器无法创建 PDF 画布");
        renderTask.current?.cancel();
        const transform = ratio !== 1 ? [ratio, 0, 0, ratio, 0, 0] : undefined;
        const render = pdfPage.render({ canvasContext: context, viewport, canvas, transform } as Parameters<typeof pdfPage.render>[0]);
        renderTask.current = render;
        await render.promise;
        const content = await pdfPage.getTextContent();
        if (cancelled) return;
        setText(content.items.filter((item): item is Extract<typeof item, { str: string }> => "str" in item).map((item) => {

          const font = Math.max(8, Math.hypot(item.transform[0], item.transform[1]) * scale);
          return { text: item.str, left: item.transform[4] * scale, top: (base.height - item.transform[5]) * scale - font, width: item.width * scale, height: font * 1.2, font };
        }));
        setSize({ width: base.width, height: base.height, scale });
      } catch (cause) {
        if (!cancelled && !(cause instanceof Error && cause.name === "RenderingCancelledException")) setError(cause instanceof Error ? cause.message : "本页渲染失败，请重试。");
      } finally { if (!cancelled) setLoading(false); }
    })();
    return () => { cancelled = true; renderTask.current?.cancel(); };
  }, [pdfDocument, displayedPage, pageCount, zoom, retry, containerW]);

  const goTo = useCallback((next: number) => { const value = Math.max(1, Math.min(pageCount || 1, next)); setPage(value); setSelection(null); callbacks.current.onPageChange?.(value); }, [pageCount]);
  const captureSelection = () => {
    const value = window.getSelection();
    if (!value || value.isCollapsed || !textRef.current || !pageRef.current) { setSelection(null); return; }
    const quote = value.toString().trim();
    if (!quote) { setSelection(null); return; }
    const range = value.getRangeAt(0);
    if (!textRef.current.contains(range.commonAncestorContainer)) { setSelection(null); return; }
    const pageRect = pageRef.current.getBoundingClientRect();
    const rect = range.getBoundingClientRect();
    const anchor: SourceAnchor = {
      paper_id: paper.id, page_number: displayedPage, quote,
      bbox: { x: Math.max(0, (rect.left - pageRect.left) / pageRect.width * size.width), y: Math.max(0, (rect.top - pageRect.top) / pageRect.height * size.height), width: Math.max(1, rect.width / pageRect.width * size.width), height: Math.max(1, rect.height / pageRect.height * size.height) },
      extraction_version: paper.parse_version,
    };
    setSelection({ quote, anchor });
  };
  const search = async () => {
    if (!query.trim()) return;
    setSearching(true); setError(null);
    try {
      const result = await import("@/lib/api").then(({ apiRequest }) => apiRequest<PaperSearchResponse>(`/papers/${paper.id}/search?q=${encodeURIComponent(query.trim())}`));
      const match = result.items[0];
      if (match) goTo(match.page_number);
      else setError("原文中未找到匹配内容。");
    } catch (cause) { setError(cause instanceof Error ? cause.message : "原文搜索失败。"); }
    finally { setSearching(false); }
  };
  const pageEvidence = evidence.filter((item) => item.page_number === displayedPage);
  const quoteRects = (() => {
    const rects: Record<string, { left: number; top: number; width: number; height: number }> = {};
    if (!text.length) return rects;
    const norm = (value: string) => value.replace(/\s+/g, "");
    let full = ""; const owner: number[] = [];
    text.forEach((item, index) => { const value = norm(item.text); for (let i = 0; i < value.length; i++) { full += value[i]; owner.push(index); } });
    for (const item of pageEvidence) {
      if (!item.id || !item.quote) continue;
      const quote = norm(item.quote);
      if (quote.length < 4) continue;
      let start = full.indexOf(quote); let length = quote.length;
      if (start < 0) { const shorter = quote.slice(0, Math.max(8, Math.floor(quote.length * 0.6))); start = full.indexOf(shorter); length = shorter.length; }
      if (start < 0) continue;
      const indexes = new Set<number>();
      for (let i = start; i < start + length; i++) indexes.add(owner[i]);
      let left = Infinity, top = Infinity, right = 0, bottom = 0;
      indexes.forEach((index) => { const line = text[index]; left = Math.min(left, line.left); top = Math.min(top, line.top); right = Math.max(right, line.left + line.width); bottom = Math.max(bottom, line.top + line.height); });
      if (!Number.isFinite(left)) continue;
      rects[item.id] = { left, top, width: Math.max(4, right - left), height: Math.max(8, bottom - top) };
    }
    return rects;
  })();
  const stopScroll = (event: WheelEvent<HTMLDivElement>) => { if (event.currentTarget.scrollWidth > event.currentTarget.clientWidth) event.currentTarget.scrollLeft += event.deltaY; };
  return <section className="pdf-viewer" aria-label={`${paper.title} PDF 阅读器`}>
    <div className="pdf-toolbar">
      <div className="row gap-1"><IconButton label="上一页" disabled={displayedPage <= 1} onClick={() => goTo(displayedPage - 1)}><ChevronLeft /></IconButton><label className="page-jump"><span className="sr-only">页码</span><Input type="number" min={1} max={pageCount} value={displayedPage} onChange={(event) => goTo(Number(event.target.value))} /><span>/ {pageCount}</span></label><IconButton label="下一页" disabled={displayedPage >= pageCount} onClick={() => goTo(displayedPage + 1)}><ChevronRight /></IconButton></div>
      <div className="row gap-1"><IconButton label="缩小" onClick={() => { setFitWidth(false); setZoom((value) => Math.max(0.5, value - 0.25)); }}><Minus /></IconButton><span className="text-xs num">{Math.round(zoom * 100)}%</span><IconButton label="放大" onClick={() => { setFitWidth(false); setZoom((value) => Math.min(2, value + 0.25)); }}><Plus /></IconButton><Button size="sm" variant={fitWidth ? "primary" : "ghost"} onClick={() => { if (fitWidth) { setFitWidth(false); } else { setFitWidth(true); setZoom(1); } }}>适应宽度</Button><IconButton label="重置缩放" onClick={() => { setZoom(1); setFitWidth(false); }}><RotateCcw /></IconButton></div>
      <div className="row grow pdf-search"><Input aria-label="搜索原文" type="search" value={query} onChange={(event) => setQuery(event.target.value)} onKeyDown={(event) => { if (event.key === "Enter") void search(); }} placeholder="搜索原文" /><Button size="sm" loading={searching} onClick={() => void search()}>搜索</Button></div>
      <Button size="sm" variant="ghost" onClick={() => void downloadBlob(`/papers/${paper.id}/content`, paper.file_name).then(({ blob, filename }) => { const url = URL.createObjectURL(blob); const link = document.createElement("a"); link.href = url; link.download = filename; link.click(); URL.revokeObjectURL(url); })}><Download size={14} />原文件</Button>
    </div>
    {canEdit ? <TextSelectionToolbar selection={selection} onCreateIssue={(value) => onCreateIssue?.(value)} onAddEvidence={(value) => onAddEvidence?.(value)} onComment={(value) => onComment?.(value)} /> : <div className="selection-toolbar"><span className="text-xs t-secondary">只读成员不能添加证据、评论或创建问题。</span></div>}
    {pageEvidence.length ? <div className="pdf-evidence-strip" role="group" aria-label="本页证据摘录">{pageEvidence.map((item) => <button type="button" key={item.id} className={activeEvidenceId === item.id ? "active" : ""} onClick={() => callbacks.current.onEvidenceSelect?.(item)}><BadgeRelation relation={item.relation} />第 {item.page_number} 页 · {item.quote}</button>)}</div> : null}
    {error ? <ErrorState inline title={pdfDocument ? "原文渲染失败" : "PDF 加载失败"} description={error} onRetry={() => setRetry((value) => value + 1)} /> : null}
    <div className="pdf-scroll" ref={scrollRef} onWheel={stopScroll}>
      {loading && !pdfDocument ? <div className="pdf-loading" role="status" style={{ flexDirection: "column" }}><Skeleton className="sk-card" style={{ width: "min(420px, 80%)", marginInline: "auto" }} /><span className="text-xs t-secondary">正在鉴权加载并渲染 PDF…</span></div> : null}
      <div ref={pageRef} className="pdf-page" style={{ width: size.width * size.scale, height: size.height * size.scale }} onMouseUp={captureSelection} onKeyUp={captureSelection}>
        <canvas ref={canvasRef} role="img" aria-label={`第 ${displayedPage} 页，共 ${pageCount} 页`} />
        <div ref={textRef} className="pdf-text-layer" role="group" aria-label={`第 ${displayedPage} 页可选文字`}>{text.map((item, index) => <span key={index} style={{ left: item.left, top: item.top, fontSize: item.font, width: item.width, height: item.height } as CSSProperties}>{item.text}</span>)}</div>
        {showHighlights ? <HighlightLayer evidence={pageEvidence} pageWidth={size.width} pageHeight={size.height} activeId={activeEvidenceId} onSelect={onEvidenceSelect} rects={quoteRects} /> : null}
      </div>
    </div>
  </section>;
}

function BadgeRelation({ relation }: { relation: Evidence["relation"] }) {
  return <span className={`relation-text relation-${relation}`}>{({ supports: "支持", contradicts: "反驳", qualifies: "限定", context: "背景" } as const)[relation]}</span>;
}
