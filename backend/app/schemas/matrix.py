from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class MatrixRowDefinition(BaseModel):
    key: str
    label: str
    prompt: str | None = None


class MatrixCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    paper_ids: list[UUID] = Field(min_length=1, max_length=20)
    rows: list[MatrixRowDefinition] | None = None


class MatrixPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    rows: list[MatrixRowDefinition] | None = None
    columns: list[UUID] | None = None


class MatrixCellUpdate(BaseModel):
    value: str | None = None
    status: str | None = Field(default=None, pattern="^(empty|draft|verified|conflicted)$")
    evidence_ids: list[UUID] | None = None


class MatrixCellOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    matrix_id: UUID
    row_key: str
    paper_id: UUID
    value: str
    evidence_ids: list[UUID]
    status: str
    version: int
    updated_by: UUID | None = None
    updated_at: datetime


class MatrixOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    name: str
    version: int
    rows: list[MatrixRowDefinition]
    columns: list[UUID]
    cells: list[MatrixCellOut]


class MatrixListOut(BaseModel):
    items: list[MatrixOut]
    next_cursor: str | None = None
