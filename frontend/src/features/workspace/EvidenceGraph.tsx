"use client";

import { useMemo, useState } from "react";
import { Background, Controls, ReactFlow, MarkerType, type Edge, type Node, type NodeProps } from "reactflow";
import "reactflow/dist/style.css";
import { Focus, Plus } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Select } from "@/components/ui/Select";
import type { Evidence, Paper } from "@/lib/types";

export interface Claim { id: string; text: string; sufficiency: string }
export function EvidenceGraph({ claims, evidence, papers, canEdit = true, selectedClaimId, onSelectClaim, onOpenEvidence, onCreateIssue }: { claims: Claim[]; evidence: Evidence[]; papers: Paper[]; canEdit?: boolean; selectedClaimId?: string; onSelectClaim: (id: string) => void; onOpenEvidence: (item: Evidence) => void; onCreateIssue: (item: Evidence) => void }) {
  const claim = claims.find((item) => item.id === selectedClaimId) ?? claims[0];
  const [focused, setFocused] = useState(false);
  const direct = useMemo(() => evidence.filter((item) => item.claim_id === claim?.id), [evidence, claim?.id]);
  const edges = useMemo<Edge[]>(() => direct.map((item, index) => ({ id: `edge-${index}`, source: item.id ?? `evidence-${index}`, target: claim?.id ?? "", type: item.relation === "contradicts" ? "dashed" : item.relation === "qualifies" ? "dotted" : "smoothstep", animated: false, style: { stroke: ({ supports: "#16865C", contradicts: "#C2413B", qualifies: "#B7791F", context: "#52606D" })[item.relation], strokeWidth: 2 }, markerEnd: { type: MarkerType.ArrowClosed, color: ({ supports: "#16865C", contradicts: "#C2413B", qualifies: "#B7791F", context: "#52606D" })[item.relation] }, label: ({ supports: "支持", contradicts: "反驳", qualifies: "限定", context: "背景" })[item.relation] })), [direct, claim?.id]);
  const nodes = useMemo<Node[]>(() => {
    if (!claim) return [];
    const result: Node[] = [{ id: claim.id, type: "claim", position: { x: 320, y: 220 }, data: { claim }, selected: true }];
    direct.forEach((item, index) => {
      const angle = (Math.PI * 2 * index) / Math.max(1, direct.length);
      result.push({ id: item.id ?? `evidence-${index}`, type: "evidence", position: { x: 320 + Math.cos(angle) * 360, y: 220 + Math.sin(angle) * 260 }, data: { evidence: item, paper: papers.find((paper) => paper.id === item.paper_id), canEdit, onOpen: onOpenEvidence, onCreateIssue } });
    });
    return result;
  }, [claim, direct, canEdit, papers, onOpenEvidence, onCreateIssue]);
  if (!claims.length) return <p className="feature-empty">项目中还没有主张。先创建矩阵并补充证据。</p>;
  return <section className="evidence-graph" aria-label="一跳证据图谱"><div className="feature-toolbar"><label className="field filter-field"><span>当前主张</span><Select value={claim.id} onChange={(event) => onSelectClaim(event.target.value)}>{claims.map((item) => <option value={item.id} key={item.id}>{item.text.slice(0, 50)}</option>)}</Select></label><Button size="sm" onClick={() => setFocused((value) => !value)}><Focus size={14} />{focused ? "显示全部" : "聚焦当前节点"}</Button><Badge tone="outline">仅直接证据 · {direct.length} 条</Badge></div>
    <div className="graph-canvas"><ReactFlow nodes={focused ? nodes.filter((node) => node.id === claim.id) : nodes} edges={edges} nodeTypes={{ claim: ClaimNode, evidence: EvidenceNode }} fitView fitViewOptions={{ padding: 0.2 }} nodesDraggable={false} nodesConnectable={false} elementsSelectable proOptions={{ hideAttribution: true }}><Background color="#DDE2E8" gap={20} /><Controls showInteractive={false} /></ReactFlow></div>
    {!direct.length ? <p className="feature-empty">当前主张还没有直接证据。</p> : null}
  </section>;
}

function ClaimNode({ data }: NodeProps<{ claim: Claim }>) {
  return <article className="graph-claim-node"><Badge tone="info">综述主张</Badge><h3>{data.claim.text}</h3><span className="text-xs">充分性：{data.claim.sufficiency}</span></article>;
}
function EvidenceNode({ data }: NodeProps<{ evidence: Evidence; paper?: Paper; canEdit?: boolean; onOpen: (item: Evidence) => void; onCreateIssue: (item: Evidence) => void }>) {
  return <article className={`graph-evidence-node relation-${data.evidence.relation}`} tabIndex={0} role="button" aria-label={`打开证据：${data.evidence.quote}`} onKeyDown={(event) => { if (event.key === "Enter" || event.key === " ") { event.preventDefault(); data.onOpen(data.evidence); } }} onClick={() => data.onOpen(data.evidence)} onDoubleClick={(event) => { if (data.canEdit === false) return; event.stopPropagation(); data.onCreateIssue(data.evidence); }}><span className="text-xs t-secondary">{data.paper?.title ?? data.evidence.paper_id} · 第 {data.evidence.page_number} 页</span><p>{data.evidence.quote}</p><div className="row gap-2"><Badge tone={data.evidence.relation === "supports" ? "success" : data.evidence.relation === "contradicts" ? "danger" : "warning"}>{data.evidence.relation}</Badge><span className="text-xs">{data.evidence.verified ? "已验证" : "未验证"}</span>{data.canEdit === false ? null : <Button size="sm" variant="ghost" onClick={(event) => { event.stopPropagation(); data.onCreateIssue(data.evidence); }}><Plus size={12} />问题</Button>}</div></article>;
}
