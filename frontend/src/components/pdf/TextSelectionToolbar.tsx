"use client";

import { MessageSquarePlus, Plus, Search } from "lucide-react";
import { Button } from "@/components/ui/Button";
import type { SourceAnchor } from "@/lib/types";

export interface PdfSelection { quote: string; anchor: SourceAnchor }
export function TextSelectionToolbar({ selection, onCreateIssue, onAddEvidence, onComment }: { selection: PdfSelection | null; onCreateIssue: (selection: PdfSelection) => void; onAddEvidence: (selection: PdfSelection) => void; onComment: (selection: PdfSelection) => void }) {
  return <div className="selection-toolbar" role="group" aria-label="PDF 选区操作" aria-live="polite">
    <span className="text-xs t-secondary">{selection ? `已选择第 ${selection.anchor.page_number} 页文字` : "选择原文文字后可添加证据、评论或问题"}</span>
    <div className="row gap-2"><Button size="sm" disabled={!selection} onClick={() => selection && onAddEvidence(selection)}><Plus size={14} />添加为证据</Button><Button size="sm" disabled={!selection} onClick={() => selection && onComment(selection)}><MessageSquarePlus size={14} />锚点评论</Button><Button size="sm" variant="primary" disabled={!selection} onClick={() => selection && onCreateIssue(selection)}><Search size={14} />创建审稿问题</Button></div>
  </div>;
}
