from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import ForeignKey, Index, JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base
from .base import GUID
from .types import UTCDateTime, utcnow


class Activity(Base):
    __tablename__ = "activities"
    __table_args__ = (Index("ix_activity_project_created", "project_id", "created_at"),)

    id: Mapped[UUID] = mapped_column(GUID, primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(GUID, ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    actor_id: Mapped[UUID | None] = mapped_column(GUID, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    action: Mapped[str] = mapped_column(String(100))
    target_type: Mapped[str] = mapped_column(String(40))
    target_id: Mapped[str] = mapped_column(String(100), index=True)
    metadata_: Mapped[dict] = mapped_column("metadata", JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class IssueTransition(Base):
    __tablename__ = "issue_transitions"

    id: Mapped[UUID] = mapped_column(GUID, primary_key=True, default=uuid4)
    issue_id: Mapped[UUID] = mapped_column(GUID, ForeignKey("review_issues.id", ondelete="CASCADE"), index=True)
    from_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    to_status: Mapped[str] = mapped_column(String(30))
    actor_id: Mapped[UUID | None] = mapped_column(GUID, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    note: Mapped[str | None] = mapped_column(String, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class DemoState(Base):
    __tablename__ = "demo_state"

    id: Mapped[int] = mapped_column(primary_key=True, default=1)
    generation: Mapped[int] = mapped_column(default=0)
    last_reset_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    reset_token_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
