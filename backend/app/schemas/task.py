from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class TaskUpdate(BaseModel):
    status: str | None = Field(default=None, pattern="^(todo|in_progress|in_review|done|blocked)$")
    assignee_id: UUID | None = None
    priority: str | None = Field(default=None, pattern="^(low|medium|high|urgent)$")
    due_at: datetime | None = None
    resolution_summary: str | None = Field(default=None, max_length=2000)
    note: str | None = Field(default=None, max_length=2000)


class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    issue_id: UUID
    project_id: UUID
    title: str
    assignee_id: UUID | None = None
    status: str
    priority: str
    due_at: datetime | None = None
    completed_at: datetime | None = None
    version: int


class TaskListOut(BaseModel):
    items: list[TaskOut]
    next_cursor: str | None = None
