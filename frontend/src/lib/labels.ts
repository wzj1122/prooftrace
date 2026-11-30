export const statusLabels: Record<string, string> = {
  open: "待处理",
  triage: "分诊中",
  assigned: "处理中",
  evidence_added: "已补证据",
  pending_recheck: "待复核",
  resolved: "已解决",
  dismissed: "已忽略",
};

export const typeLabels: Record<string, string> = {
  insufficient_evidence: "证据不足",
  conflicting_evidence: "证据冲突",
  overstated_claim: "结论过强",
  citation_mismatch: "引用不符",
  method_mismatch: "方法不符",
  missing_comparison: "缺少比较",
  other: "其他",
};

export const severityLabels: Record<string, string> = {
  blocker: "阻塞",
  major: "重要",
  minor: "次要",
  suggestion: "建议",
};

export function statusLabel(value?: string | null): string {
  return (value && statusLabels[value]) || value || "—";
}

export function typeLabel(value?: string | null): string {
  return (value && typeLabels[value]) || value || "—";
}

export function severityLabel(value?: string | null): string {
  return (value && severityLabels[value]) || value || "—";
}
