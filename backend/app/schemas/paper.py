from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class PaperUploadCreate(BaseModel):
    file_name: str = Field(min_length=1, max_length=255)
    content_type: str
    size_bytes: int = Field(ge=1, le=52_428_800)


class PaperOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    title: str
    title_zh: str | None = None
    authors: str | None = None
    year: int | None = None
    doi: str | None = None
    file_name: str
    page_count: int
    parse_status: str
    parse_version: int
    parse_error: str | None = None
    created_at: datetime


class UploadInstruction(BaseModel):
    url: str
    method: str = "PUT"
    headers: dict[str, str]
    expires_at: datetime


class PaperUploadOut(BaseModel):
    paper: PaperOut
    upload: UploadInstruction


class BoundingBox(BaseModel):
    x: float = Field(allow_inf_nan=False)
    y: float = Field(allow_inf_nan=False)
    width: float = Field(gt=0, allow_inf_nan=False)
    height: float = Field(gt=0, allow_inf_nan=False)


class TextBlockOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    page_number: int
    block_type: str
    text: str
    bbox: BoundingBox
    confidence: float | None = None


class PaperPageOut(BaseModel):
    paper_id: UUID
    page_number: int
    blocks: list[TextBlockOut]


class PaperListOut(BaseModel):
    items: list[PaperOut]
    next_cursor: str | None = None


class PaperSearchItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    page_number: int
    block_index: int
    text: str
    bbox: BoundingBox


class PaperSearchOut(BaseModel):
    items: list[PaperSearchItem]
    next_cursor: str | None = None
