"use client";

import { useMemo } from "react";
import { useQuery } from "@tanstack/react-query";
import { apiRequest } from "@/lib/api";
import type { Evidence, Paper } from "@/lib/types";
import type { Claim } from "@/features/workspace/EvidenceGraph";

export interface EvidenceSummary { paperShort: string; page: number; quote: string }

function clip(value: string | undefined, max: number, fallback: string): string {
  const text = (value ?? "").replace(/\s+/g, " ").trim();
  if (!text) return fallback;
  return text.length > max ? `${text.slice(0, max)}…` : text;
}

/** 把 evidence_id 映射为可读摘要（论文简称 + 页码 + 摘录），避免界面出现原始 UUID。 */
export function useProjectEvidence(claims: Claim[], papers: Paper[] = []) {
  const claimIds = useMemo(() => Array.from(new Set(claims.map((claim) => claim.id))).sort(), [claims]);
  const query = useQuery({
    queryKey: ["review", "evidence-index", claimIds.join(",")],
    queryFn: async () => {
      const lists = await Promise.all(claimIds.map((claimId) => apiRequest<{ items: Evidence[] }>(`/claims/${claimId}/evidence`)));
      return lists.flatMap((list) => list.items);
    },
    enabled: claimIds.length > 0,
    staleTime: 30000,
  });
  const evidenceById = useMemo(() => {
    const map = new Map<string, EvidenceSummary>();
    for (const item of query.data ?? []) {
      if (!item.id) continue;
      const index = papers.findIndex((paper) => paper.id === item.paper_id);
      const paperShort = clip(papers[index]?.title, 10, index >= 0 ? `论文${index + 1}` : "论文");
      map.set(item.id, { paperShort, page: item.page_number, quote: clip(item.quote, 20, "无摘录") });
    }
    return map;
  }, [query.data, papers]);
  return { evidenceById, loading: query.isLoading, error: query.error };
}