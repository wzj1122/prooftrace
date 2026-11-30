import type { ReviewIssue, SourceAnchor } from "@/lib/types";

export type ReviewIssueFull = ReviewIssue & {
  anchor?: SourceAnchor | null;
  evidence_ids?: string[];
  due_at?: string | null;
  suggested_action?: string | null;
  resolution_criteria?: string;
  resolution_summary?: string | null;
  resolved_at?: string | null;
  source?: "ai" | "human";
  created_by?: string;
};
export interface ReviewSessionFull {
  id: string;
  project_id: string;
  title: string;
  mode: "single_paper" | "cross_paper";
  status: "active" | "paused" | "completed" | "archived";
  paper_ids: string[];
  started_at: string;
  completed_at?: string | null;
}
