from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from .paper import BoundingBox


class ReviewSessionCreate(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    mode: str = Field(pattern="^(single_paper|cross_paper)$")
    paper_ids: list[UUID] = Field(min_length=1, max_length=20)
    claim_ids: list[UUID] = Field(default_factory=list)


class ReviewSessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    mode: str
    title: str
    paper_ids: list[UUID]
    status: str
    review_error: str | None = None
    started_at: datetime
    completed_at: datetime | None = None


class ReviewSessionListOut(BaseModel):
    items: list[ReviewSessionOut]
    next_cursor: str | None = None


class SourceAnchor(BaseModel):
    paper_id: UUID
    page_number: int = Field(ge=1)
    quote: str | None = None
    bbox: BoundingBox | None = None
    text_block_id: UUID | None = None
    extraction_version: int | None = None
    matrix_cell_id: UUID | None = None
    claim_id: UUID | None = None


class IssueCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1, max_length=5000)
    issue_type: str = Field(pattern="^(insufficient_evidence|conflicting_evidence|overstated_claim|citation_mismatch|method_mismatch|missing_comparison|other)$")
    severity: str = Field(pattern="^(blocker|major|minor|suggestion)$")
    assignee_id: UUID | None = None
    due_at: datetime | None = None
    anchor: SourceAnchor | None = None
    evidence_ids: list[UUID] = Field(default_factory=list)
    suggested_action: str | None = Field(default=None, max_length=2000)
    resolution_criteria: str = Field(min_length=1, max_length=2000)
    source: str = Field(default="human", pattern="^(ai|human)$")


class IssueUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, min_length=1, max_length=5000)
    severity: str | None = Field(default=None, pattern="^(blocker|major|minor|suggestion)$")
    status: str | None = Field(default=None, pattern="^(open|triage|assigned|evidence_added|pending_recheck|resolved|dismissed)$")
    assignee_id: UUID | None = None
    due_at: datetime | None = None
    resolution_summary: str | None = None


class ReviewIssueOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    session_id: UUID
    project_id: UUID
    title: str
    description: str
    issue_type: str
    severity: str
    status: str
    assignee_id: UUID | None = None
    due_at: datetime | None = None
    anchor: SourceAnchor | None = None
    evidence_ids: list[UUID]
    suggested_action: str | None = None
    resolution_criteria: str
    resolution_summary: str | None = None
    source: str
    version: int
    resolved_at: datetime | None = None
    created_by: UUID
    created_at: datetime
    updated_at: datetime


class IssueListOut(BaseModel):
    items: list[ReviewIssueOut]
    next_cursor: str | None = None


class CommentCreate(BaseModel):
    body: str = Field(min_length=1, max_length=5000)
    anchor: SourceAnchor | None = None


class CommentUpdate(BaseModel):
    body: str = Field(min_length=1, max_length=5000)


class CommentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    issue_id: UUID
    author_id: UUID
    body: str
    anchor: SourceAnchor | None = None
    created_at: datetime
    edited_at: datetime | None = None


class CommentListOut(BaseModel):
    items: list[CommentOut]
    next_cursor: str | None = None


class IssueTransitionRequest(BaseModel):
    to_status: str = Field(pattern="^(open|triage|assigned|evidence_added|pending_recheck|resolved|dismissed)$")
    note: str | None = Field(default=None, max_length=2000)
    reviewer_id: UUID | None = None
    assignee_id: UUID | None = None
    evidence_ids: list[UUID] = Field(default_factory=list)
    matrix_change: bool = False


class IssueTransitionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    issue_id: UUID
    from_status: str | None = None
    to_status: str
    actor_id: UUID | None = None
    note: str | None = None
    created_at: datetime


class IssueTransitionPage(BaseModel):
    items: list[IssueTransitionOut]
    next_cursor: str | None = None


class ResolveIssueRequest(BaseModel):
    resolution_summary: str = Field(min_length=1, max_length=2000)
    reviewer_id: UUID | None = None
