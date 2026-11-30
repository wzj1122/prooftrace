"use client";

import { Modal } from "@/components/ui/Modal";
import type { Evidence, Paper } from "@/lib/types";
import { PdfCanvas } from "./PdfCanvas";
import type { PdfSelection } from "./TextSelectionToolbar";

export function PdfPreviewDialog({ open, onClose, paper, page = 1, evidence = [], activeEvidenceId, canEdit = true, onPageChange, onEvidenceSelect, onCreateIssue, onAddEvidence }: { open: boolean; onClose: () => void; paper: Paper; page?: number; evidence?: Evidence[]; activeEvidenceId?: string; canEdit?: boolean; onPageChange?: (page: number) => void; onEvidenceSelect?: (evidence: Evidence) => void; onCreateIssue: (selection: PdfSelection) => void; onAddEvidence?: (selection: PdfSelection) => void }) {
  return <Modal open={open} onClose={onClose} title={paper.title} description="PDF.js 鉴权渲染 · 高亮来自服务端证据坐标 · 选区坐标将由服务端重新计算" size="lg" className="pdf-modal"><PdfCanvas key={paper.id} paper={paper} initialPage={page} pageRequest={page} evidence={evidence} activeEvidenceId={activeEvidenceId} canEdit={canEdit} onPageChange={onPageChange} onEvidenceSelect={onEvidenceSelect} onCreateIssue={onCreateIssue} onAddEvidence={onAddEvidence} /></Modal>;
}
