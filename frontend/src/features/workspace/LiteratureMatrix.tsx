"use client";

import { useMemo, useState, type KeyboardEvent } from "react";
import { AlertTriangle, Check, GripVertical, Pencil, Plus } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import type { Matrix, MatrixCell, Paper } from "@/lib/types";
import type { SaveState } from "./useMatrixAutosave";

const statusLabels = { empty: "待补充", draft: "草稿", verified: "已验证", conflicted: "冲突" };
const saveLabels: Record<SaveState, string> = { editing: "等待保存", saving: "保存中", saved: "已保存", error: "保存失败", conflict: "版本冲突" };
type Props = {
  matrix: Matrix; papers: Pick<Paper, "id" | "title">[]; canEdit: boolean; selectedId?: string;
  onSelect: (cell: MatrixCell, revealInspector?: boolean) => void; onEdit: (cell: MatrixCell) => void; onReorder: (columns: string[]) => void;
  saveStates: Record<string, SaveState>; onCreateIssue: (cell: MatrixCell) => void;
};

export function LiteratureMatrix({ matrix, papers, canEdit, selectedId, onSelect, onEdit, onReorder, saveStates, onCreateIssue }: Props) {
  const [row, setRow] = useState("all");
  const [status, setStatus] = useState("all");
  const [query, setQuery] = useState("");
  const [editing, setEditing] = useState<string | null>(null);
  const [dragOver, setDragOver] = useState<string | null>(null);
  const rows = matrix.rows.filter((item) => row === "all" || item.key === row);
  const titles = useMemo(() => new Map(papers.map((paper) => [paper.id, paper.title])), [papers]);
  const cells = matrix.cells.filter((cell) => rows.some((item) => item.key === cell.row_key) && (status === "all" || cell.status === status) && (!query || cell.value.toLocaleLowerCase().includes(query.toLocaleLowerCase())));
  const findCell = (rowKey: string, paperId: string) => matrix.cells.find((cell) => cell.row_key === rowKey && cell.paper_id === paperId);
  const moveFocus = (cell: MatrixCell, key: string) => {
    const rowIndex = matrix.rows.findIndex((item) => item.key === cell.row_key);
    const columnIndex = matrix.columns.indexOf(cell.paper_id);
    const nextRow = key === "ArrowDown" ? rowIndex + 1 : key === "ArrowUp" ? rowIndex - 1 : rowIndex;
    const nextColumn = key === "ArrowRight" ? columnIndex + 1 : key === "ArrowLeft" ? columnIndex - 1 : columnIndex;
    const next = matrix.rows[nextRow] && findCell(matrix.rows[nextRow].key, matrix.columns[nextColumn]);
    if (next) { onSelect(next); requestAnimationFrame(() => document.querySelector<HTMLTableCellElement>(`[data-cell-id="${next.id}"]`)?.focus()); }
  };
  const onKeyDown = (event: KeyboardEvent<HTMLTableCellElement>, cell: MatrixCell) => {
    if (event.target !== event.currentTarget) return;
    if (["ArrowDown", "ArrowUp", "ArrowRight", "ArrowLeft"].includes(event.key)) { event.preventDefault(); moveFocus(cell, event.key); }
    if (event.key === "Enter" && canEdit) { event.preventDefault(); setEditing(cell.id); onSelect(cell, false); }
  };
  return <section aria-label="文献矩阵" className="feature-section">
    <div className="feature-toolbar matrix-filters">
      <label className="field filter-field"><span>维度</span><Select aria-label="矩阵维度" value={row} onChange={(event) => setRow(event.target.value)}><option value="all">全部维度</option>{matrix.rows.map((item) => <option key={item.key} value={item.key}>{item.label}</option>)}</Select></label>
      <label className="field filter-field"><span>状态</span><Select aria-label="矩阵状态" value={status} onChange={(event) => setStatus(event.target.value)}><option value="all">全部状态</option>{Object.entries(statusLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</Select></label>
      <label className="field grow"><span>搜索矩阵</span><Input type="search" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="搜索单元格内容" /></label>
      {(row !== "all" || status !== "all" || query) && <Button size="sm" variant="ghost" onClick={() => { setRow("all"); setStatus("all"); setQuery(""); }}>清除筛选</Button>}
    </div>
    <div className="matrix-scroll" tabIndex={0} aria-label="可横向滚动的文献矩阵">
      <p className="matrix-hint text-xs t-secondary">拖拽列头或 Alt + ←/→ 调整论文顺序</p>
      <table className="matrix-table" role="grid" aria-label={`${matrix.name}，${matrix.rows.length} 行 ${matrix.columns.length} 列`}>
        <colgroup><col className="col-dim" />{matrix.columns.map((paperId) => <col key={paperId} className="col-paper" />)}</colgroup>
        <thead><tr><th scope="col" className="sticky-cell">比较维度</th>{matrix.columns.map((paperId, index) => <th key={paperId} scope="col" draggable={canEdit} tabIndex={canEdit ? 0 : undefined} aria-keyshortcuts={canEdit ? "Alt+ArrowLeft Alt+ArrowRight" : undefined} onDragStart={(event) => event.dataTransfer.setData("text/paper-id", paperId)} onDragOver={(event) => { event.preventDefault(); setDragOver(paperId); }} onDragLeave={() => setDragOver(null)} onDrop={(event) => { event.preventDefault(); const source = event.dataTransfer.getData("text/paper-id"); if (source && source !== paperId) { const columns = [...matrix.columns]; columns.splice(columns.indexOf(source), 1); columns.splice(index, 0, source); onReorder(columns); } setDragOver(null); }} onKeyDown={(event) => { if (canEdit && event.altKey && (event.key === "ArrowLeft" || event.key === "ArrowRight")) { event.preventDefault(); const columns = [...matrix.columns]; const from = columns.indexOf(paperId); const to = from + (event.key === "ArrowRight" ? 1 : -1); if (to >= 0 && to < columns.length) { [columns[from], columns[to]] = [columns[to], columns[from]]; onReorder(columns); } } }} style={dragOver === paperId ? { boxShadow: "inset 3px 0 var(--primary-600)" } : undefined} title={titles.get(paperId) ?? "未知论文"} aria-label={titles.get(paperId) ?? "未知论文"}><span className="row gap-2"><GripVertical size={14} aria-hidden="true" /><span>论文 {index + 1}</span></span></th>)}</tr></thead>
        <tbody>{rows.map((definition) => <tr key={definition.key}><th scope="row" className="sticky-cell"><strong>{definition.label}</strong>{definition.prompt ? <span className="text-xs t-secondary clamp-2">{definition.prompt}</span> : null}</th>{matrix.columns.map((paperId) => {
          const cell = findCell(definition.key, paperId);
          if (!cell) return <td key={paperId}><span className="t-tertiary text-sm">此维度暂无单元格</span></td>;
          const isEditing = editing === cell.id && canEdit;
          const saveState = saveStates[cell.id] ?? "saved";
          return <td key={cell.id} data-cell-id={cell.id} role="gridcell" aria-selected={selectedId === cell.id} aria-label={`${definition.label} ${titles.get(paperId) ?? paperId}，${statusLabels[cell.status]}`} tabIndex={0} onClick={() => onSelect(cell)} onKeyDown={(event) => onKeyDown(event, cell)} className={selectedId === cell.id ? "selected-cell" : undefined}>
            {isEditing ? <div className="cell-editor"><Input autoFocus aria-label={`编辑 ${definition.label} ${titles.get(paperId) ?? paperId}`} value={cell.value} onChange={(event) => onEdit({ ...cell, value: event.target.value, status: cell.status === "empty" ? "draft" : cell.status })} onBlur={() => setEditing(null)} onKeyDown={(event) => { if (event.key === "Escape") setEditing(null); }} /><Select aria-label="单元格状态" value={cell.status} onChange={(event) => onEdit({ ...cell, status: event.target.value as MatrixCell["status"] })}>{Object.entries(statusLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</Select></div> : <><p className="cell-value">{cell.value || <span className="t-tertiary">尚未补充内容</span>}</p><div className="cell-meta"><Badge tone={cell.status === "verified" ? "success" : cell.status === "conflicted" ? "warning" : "neutral"}>{cell.status === "verified" ? <Check size={12} /> : cell.status === "conflicted" ? <AlertTriangle size={12} /> : null}{statusLabels[cell.status]}</Badge><span className="text-xs t-secondary">证据 {cell.evidence_ids?.length ?? 0}</span><span className={`text-xs save-${saveState}`} aria-live="polite">{saveLabels[saveState]}</span>{canEdit && <Button size="sm" variant="ghost" aria-label={`编辑 ${definition.label} ${titles.get(paperId) ?? paperId}`} onClick={(event) => { event.stopPropagation(); setEditing(cell.id); }}><Pencil size={13} /></Button>}{canEdit && <Button size="sm" variant="ghost" aria-label={`从 ${definition.label} ${titles.get(paperId) ?? paperId} 创建问题`} onClick={(event) => { event.stopPropagation(); onSelect(cell); onCreateIssue(cell); }}><Plus size={13} /></Button>}</div></>}
          </td>;
        })}</tr>)}</tbody>
      </table>
      {!cells.length ? <p className="feature-empty">没有符合筛选条件的矩阵内容。</p> : null}
    </div>
  </section>;
}
