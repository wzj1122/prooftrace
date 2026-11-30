from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base
from .base import GUID
from .types import UTCDateTime, utcnow


class ReviewSession(Base):
    __tablename__ = "review_sessions"

    id: Mapped[UUID] = mapped_column(GUID, primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(GUID, ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    mode: Mapped[str] = mapped_column(String(20))
    title: Mapped[str] = mapped_column(String(200))
    paper_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    claim_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(20), default="active")
    review_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)


class ReviewIssue(Base):
    __tablename__ = "review_issues"

    id: Mapped[UUID] = mapped_column(GUID, primary_key=True, default=uuid4)
    session_id: Mapped[UUID] = mapped_column(GUID, ForeignKey("review_sessions.id", ondelete="CASCADE"), index=True)
    project_id: Mapped[UUID] = mapped_column(GUID, ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    claim_id: Mapped[UUID | None] = mapped_column(GUID, ForeignKey("claims.id", ondelete="SET NULL"), nullable=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text)
    issue_type: Mapped[str] = mapped_column(String(40))
    severity: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(30), default="open")
    assignee_id: Mapped[UUID | None] = mapped_column(GUID, ForeignKey("users.id"), nullable=True)
    due_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    anchor: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    evidence_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    suggested_action: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolution_criteria: Mapped[str] = mapped_column(Text)
    resolution_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    source: Mapped[str] = mapped_column(String(10), default="human")
    version: Mapped[int] = mapped_column(Integer, default=1)
    resolved_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    created_by: Mapped[UUID] = mapped_column(GUID, ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow)


class Comment(Base):
    __tablename__ = "comments"

    id: Mapped[UUID] = mapped_column(GUID, primary_key=True, default=uuid4)
    issue_id: Mapped[UUID] = mapped_column(GUID, ForeignKey("review_issues.id", ondelete="CASCADE"), index=True)
    author_id: Mapped[UUID] = mapped_column(GUID, ForeignKey("users.id"))
    body: Mapped[str] = mapped_column(Text)
    anchor: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    edited_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
