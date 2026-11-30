from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ReportCreate(BaseModel):
    format: str = Field(pattern="^(pdf|markdown|csv|graph_png)$")
    session_id: UUID | None = None
    claim_id: UUID | None = None
    include_resolved: bool = True


class ReportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    session_id: UUID | None = None
    format: str
    status: str
    error: str | None = None
    version: int
    filter_snapshot: dict
    snapshot_hash: str | None = None
    supersedes_id: UUID | None = None
    created_by: UUID
    created_at: datetime
    ready_at: datetime | None = None


class ReportListOut(BaseModel):
    items: list[ReportOut]
    next_cursor: str | None = None


class ReportDownloadOut(BaseModel):
    url: str
    expires_at: datetime
    media_type: str
    file_name: str
