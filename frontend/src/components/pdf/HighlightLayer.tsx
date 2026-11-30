"use client";

import type { Evidence } from "@/lib/types";
import { highlightStyle } from "./geometry";

const relationLabels = { supports: "支持", contradicts: "反驳", qualifies: "限定", context: "背景" };
export function HighlightLayer({ evidence, pageWidth, pageHeight, activeId, onSelect }: { evidence: Evidence[]; pageWidth: number; pageHeight: number; activeId?: string; onSelect?: (evidence: Evidence) => void }) {
  return <div className="pdf-highlights" aria-label="本页证据高亮">{evidence.filter((item) => item.bbox).map((item) => <button key={item.id ?? `${item.page_number}-${item.quote}`} type="button" className={`pdf-highlight relation-${item.relation} ${activeId === item.id ? "active" : ""}`} style={highlightStyle(item.bbox!, pageWidth, pageHeight)} onClick={() => onSelect?.(item)} aria-label={`${relationLabels[item.relation]}证据，第 ${item.page_number} 页：${item.quote}`} title={item.quote} />)}</div>;
}
