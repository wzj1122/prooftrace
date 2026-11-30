import type { components, paths } from "./api.generated";

export type ProjectRole = "owner" | "editor" | "reviewer" | "viewer";
export type EvidenceRelation = "supports" | "contradicts" | "qualifies" | "context";
export type IssueStatus = "open" | "triage" | "assigned" | "evidence_added" | "pending_recheck" | "resolved" | "dismissed";
export type IssueSeverity = "blocker" | "major" | "minor" | "suggestion";
export type TaskStatus = "todo" | "in_progress" | "in_review" | "done" | "blocked";
export type ReportFormat = "pdf" | "markdown" | "csv" | "graph_png";

export interface User {
  id: string;
  member_id?: string;
  name: string;
  email?: string;
  role?: ProjectRole;
}

export interface AuthSession {
  access_token: string;
  token_type: "bearer";
  expires_at: string;
  user: User;
}

export interface Project {
  id: string;
  name: string;
  research_question: string;
  description?: string;
  status: "active" | "archived" | "deleted";
  created_at: string;
  updated_at?: string;
}

export interface Paper {
  id: string;
  project_id: string;
  title: string;
  file_name: string;
  page_count?: number;
  parse_status: "queued" | "parsing" | "ready" | "failed";
  parse_version?: number;
  parse_error?: string | null;
  created_at: string;
}

export interface MatrixCell {
  id: string;
  matrix_id: string;
  row_key: string;
  paper_id: string;
  value: string;
  status: "empty" | "draft" | "verified" | "conflicted";
  evidence_ids?: string[];
  version: number;
  updated_at?: string;
}

export interface Matrix {
  id: string;
  project_id: string;
  name: string;
  version: number;
  rows: { key: string; label: string; prompt?: string }[];
  columns: string[];
  cells: MatrixCell[];
}

export interface BoundingBox { x: number; y: number; width: number; height: number }
export interface SourceAnchor {
  paper_id: string;
  page_number: number;
  quote?: string;
  bbox?: BoundingBox;
  text_block_id?: string | null;
  extraction_version?: number;
  claim_id?: string | null;
  matrix_cell_id?: string | null;
}

export interface Evidence {
  id?: string;
  paper_id: string;
  claim_id?: string;
  relation: EvidenceRelation;
  quote: string;
  page_number: number;
  bbox?: BoundingBox;
  verified?: boolean;
  anchor_status?: "valid" | "needs_recheck" | "stale";
  created_at?: string;
}

export interface ReviewIssue {
  id: string;
  session_id: string;
  project_id: string;
  title: string;
  description: string;
  issue_type: string;
  severity: IssueSeverity;
  status: IssueStatus;
  assignee_id?: string | null;
  version: number;
  created_at: string;
  updated_at: string;
}

export interface Comment {
  id: string;
  issue_id: string;
  author_id: string;
  body: string;
  anchor?: SourceAnchor;
  created_at: string;
}

export type ReviewSnapshot = components["schemas"]["ReviewSnapshot"];

export type RealtimeStatus = "connecting" | "online" | "polling" | "offline";
export type RealtimeEvent = components["schemas"]["RealtimeEvent"];

export interface CursorPage<T> { items: T[]; next_cursor?: string | null }
export interface ProjectPage { items: Project[]; next_page_token?: string | null }
export type ErrorEnvelope = components["schemas"]["ErrorEnvelope"];

export type ApiPaths = paths;
