"use client";

import type { CSSProperties } from "react";
import type { Evidence } from "@/lib/types";
import { highlightStyle } from "./geometry";

const relationLabels = { supports: "支持", contradicts: "反驳", qualifies: "限定", context: "背景" };
type QuoteRect = { left: number; top: number; width: number; height: number };
export function HighlightLayer({ evidence, pageWidth, pageHeight, activeId, onSelect, rects }: { evidence: Evidence[]; pageWidth: number; pageHeight: number; activeId?: string; onSelect?: (evidence: Evidence) => void; rects?: Record<string, QuoteRect> }) {
  return <div className="pdf-highlights" role="group" aria-label="本页证据高亮">{evidence.filter((item) => item.bbox || (item.id && rects?.[item.id])).map((item) => {
    const matched = item.id ? rects?.[item.id] : undefined;
    const style: CSSProperties = matched ? { left: matched.left, top: matched.top, width: matched.width, height: matched.height } : highlightStyle(item.bbox!, pageWidth, pageHeight);
    return <button key={item.id ?? `${item.page_number}-${item.quote}`} type="button" className={`pdf-highlight relation-${item.relation} ${activeId === item.id ? "active" : ""}`} style={style} onClick={() => onSelect?.(item)} aria-label={`${relationLabels[item.relation]}证据，第 ${item.page_number} 页：${item.quote}`} title={item.quote} />;
  })}</div>;
}
