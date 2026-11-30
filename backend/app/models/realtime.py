from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import ForeignKey, Index, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base
from .base import GUID
from .types import UTCDateTime, utcnow


class DocumentPage(Base):
    __tablename__ = "document_pages"
    __table_args__ = (Index("ix_document_page_paper", "paper_id", "page_number"),)

    id: Mapped[UUID] = mapped_column(GUID, primary_key=True, default=uuid4)
    paper_id: Mapped[UUID] = mapped_column(GUID, ForeignKey("papers.id", ondelete="CASCADE"), index=True)
    page_number: Mapped[int] = mapped_column(Integer)
    parse_version: Mapped[int] = mapped_column(Integer)
    width: Mapped[float] = mapped_column()
    height: Mapped[float] = mapped_column()
    text: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
