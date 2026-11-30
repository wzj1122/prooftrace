from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import ForeignKey, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base
from .base import GUID
from .types import UTCDateTime, utcnow


class Matrix(Base):
    __tablename__ = "matrices"

    id: Mapped[UUID] = mapped_column(GUID, primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(GUID, ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    version: Mapped[int] = mapped_column(Integer, default=1)
    rows: Mapped[list[dict]] = mapped_column(JSON, default=list)
    columns: Mapped[list[str]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class MatrixCell(Base):
    __tablename__ = "matrix_cells"
    __table_args__ = (UniqueConstraint("matrix_id", "row_key", "paper_id", name="uq_matrix_cell"),)

    id: Mapped[UUID] = mapped_column(GUID, primary_key=True, default=uuid4)
    matrix_id: Mapped[UUID] = mapped_column(GUID, ForeignKey("matrices.id", ondelete="CASCADE"), index=True)
    row_key: Mapped[str] = mapped_column(String(120))
    paper_id: Mapped[UUID] = mapped_column(GUID, ForeignKey("papers.id", ondelete="CASCADE"))
    value: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="empty")
    evidence_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    version: Mapped[int] = mapped_column(Integer, default=1)
    updated_by: Mapped[UUID | None] = mapped_column(GUID, ForeignKey("users.id"), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow)
