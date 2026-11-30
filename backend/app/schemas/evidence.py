from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .paper import BoundingBox


class ClaimCreate(BaseModel):
    text: str = Field(min_length=1, max_length=5000)
    claim_type: str = Field(default="review_claim", pattern="^[a-z_]+$")


class ClaimOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    text: str
    claim_type: str
    sufficiency: str
    created_by: UUID
    created_at: datetime
    updated_at: datetime


class ClaimListOut(BaseModel):
    items: list[ClaimOut]
    next_cursor: str | None = None


class EvidenceCreate(BaseModel):
    paper_id: UUID
    claim_id: UUID | None = None
    relation: str = Field(pattern="^(supports|contradicts|qualifies|context)$")
    quote: str = Field(min_length=1, max_length=3000)
    page_number: int = Field(ge=1)
    bbox: BoundingBox | None = None
    text_block_id: UUID | None = None
    extraction_version: int = Field(default=0, ge=0)
    method_note: str | None = Field(default=None, max_length=1000)
    confidence: str | None = Field(default=None, pattern="^(high|medium|low)$")
    verified: bool = False


class EvidenceUpdate(BaseModel):
    quote: str | None = Field(default=None, min_length=1, max_length=3000)
    relation: str | None = Field(default=None, pattern="^(supports|contradicts|qualifies|context)$")
    verified: bool | None = None
    method_note: str | None = Field(default=None, max_length=1000)


class EvidenceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    claim_id: UUID
    issue_id: UUID | None = None
    paper_id: UUID
    relation: str
    quote: str
    page_number: int
    bbox: BoundingBox | None = None
    text_block_id: UUID | None = None
    extraction_version: int
    method_note: str | None = None
    confidence: str | None = None
    verified: bool
    verified_by: UUID | None = None
    verified_at: datetime | None = None
    anchor_status: str
    version: int
    needs_recheck: bool = False
    stale: bool = False
    created_at: datetime

    @model_validator(mode="after")
    def derive_anchor_presentation(self):
        self.needs_recheck = self.anchor_status == "needs_recheck"
        self.stale = self.anchor_status == "stale"
        return self


class EvidenceListOut(BaseModel):
    items: list[EvidenceOut]
    next_cursor: str | None = None
