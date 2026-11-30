import type { ReviewIssue, SourceAnchor, TaskStatus } from "@/lib/types";

export type IssueSummary = Pick<ReviewIssue, "id" | "title" | "severity" | "status" | "issue_type"> & { description?: string; assignee_id?: string | null; version?: number; anchor?: SourceAnchor; evidence_ids?: string[]; resolution_summary?: string | null; resolution_criteria?: string; source?: "ai" | "human"; session_id?: string; project_id?: string; created_at?: string; updated_at?: string };
export interface ProjectTask {
  id: string;
  issue_id: string;
  project_id: string;
  title: string;
  assignee_id?: string | null;
  status: TaskStatus;
  priority: "low" | "medium" | "high" | "urgent";
  due_at?: string | null;
  completed_at?: string | null;
  version: number;
  issue?: IssueSummary;
}
export interface ProjectReport {
  id: string;
  project_id: string;
  session_id?: string | null;
  format: "pdf" | "markdown" | "csv" | "graph_png";
  status: "queued" | "generating" | "ready" | "failed";
  error?: string | null;
  created_at: string;
  ready_at?: string | null;
  version?: number;
}
export interface ReportIssueView { id: string; title: string; description?: string; type?: string; issue_type?: string; severity: string; status: string; assignee_id?: string | null; due_at?: string | null; evidence_count?: number; resolution_criteria?: string; resolution_summary?: string | null }
export interface ReportSnapshot {
  generated_at?: string;
  project?: { id?: string; name: string; research_question: string };
  session?: { id: string; title: string } | null;
  statistics?: { papers?: number; claims?: number; issues?: number; evidence?: number; resolved?: number; blockers?: number; valid_anchors?: number; unresolved?: number };
  papers?: { id?: string; title: string; page_count?: number }[];
  claims?: { id: string; text: string; sufficiency?: string }[];
  issues?: ReportIssueView[];
  evidence?: { id: string; quote: string; page_number: number; verified: boolean; anchor_status?: string }[];
  transitions?: { id: string; issue_id: string; from_status?: string | null; to_status: string; note?: string | null; created_at: string; actor_id?: string | null }[];
  unresolved_risks?: { id?: string; title: string; description?: string; severity?: string; status?: string }[];
}
