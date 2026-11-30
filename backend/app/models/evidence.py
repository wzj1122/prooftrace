from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base
from .base import GUID
from .types import UTCDateTime, utcnow


class Claim(Base):
    __tablename__ = "claims"

    id: Mapped[UUID] = mapped_column(GUID, primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(GUID, ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    text: Mapped[str] = mapped_column(Text)
    claim_type: Mapped[str] = mapped_column(String(40), default="review_claim")
    sufficiency: Mapped[str] = mapped_column(String(20), default="not_assessed")
    created_by: Mapped[UUID] = mapped_column(GUID, ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow)


class Evidence(Base):
    __tablename__ = "evidence"

    id: Mapped[UUID] = mapped_column(GUID, primary_key=True, default=uuid4)
    claim_id: Mapped[UUID] = mapped_column(GUID, ForeignKey("claims.id", ondelete="CASCADE"), index=True)
    issue_id: Mapped[UUID | None] = mapped_column(GUID, ForeignKey("review_issues.id", ondelete="SET NULL"), nullable=True, index=True)
    project_id: Mapped[UUID] = mapped_column(GUID, ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    paper_id: Mapped[UUID] = mapped_column(GUID, ForeignKey("papers.id", ondelete="CASCADE"), index=True)
    relation: Mapped[str] = mapped_column(String(20))
    quote: Mapped[str] = mapped_column(Text)
    page_number: Mapped[int] = mapped_column(Integer)
    bbox: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    text_block_id: Mapped[UUID | None] = mapped_column(GUID, ForeignKey("text_blocks.id", ondelete="SET NULL"), nullable=True)
    extraction_version: Mapped[int] = mapped_column(Integer, default=0)
    method_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    confidence: Mapped[str | None] = mapped_column(String(20), nullable=True)
    verified: Mapped[bool] = mapped_column(default=False)
    verified_by: Mapped[UUID | None] = mapped_column(GUID, ForeignKey("users.id"), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    anchor_status: Mapped[str] = mapped_column(String(20), default="valid")
    version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
