from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class WsTicketOut(BaseModel):
    ticket: str
    expires_at: datetime


class RealtimeEvent(BaseModel):
    event_id: str
    type: str
    session_id: str
    sequence: int = Field(ge=0)
    occurred_at: datetime
    actor_id: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)


class TypingRequest(BaseModel):
    type: str = Field(pattern="^(typing.started|typing.stopped)$")
    issue_id: UUID


class ActivityOut(BaseModel):
    id: UUID
    project_id: UUID
    actor_id: UUID | None = None
    action: str
    target_type: str
    target_id: str
    metadata_: dict = Field(default_factory=dict, alias="metadata")
    created_at: datetime

    model_config = {"from_attributes": True, "populate_by_name": True}


class ActivityPage(BaseModel):
    items: list[ActivityOut]
    next_cursor: str | None = None
