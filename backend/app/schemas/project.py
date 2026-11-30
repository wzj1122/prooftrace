from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import ProjectRole


class DemoLoginRequest(BaseModel):
    member_id: str | None = Field(default=None, min_length=1, max_length=40)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    member_id: str | None = None
    email: str
    name: str
    created_at: datetime


class DemoLoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_at: datetime
    expires_in: int = 3600
    user: UserOut


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    research_question: str = Field(min_length=1, max_length=1000)
    description: str | None = Field(default=None, max_length=2000)


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    research_question: str
    description: str | None = None
    status: str
    created_by: UUID
    created_at: datetime
    updated_at: datetime


class ProjectListOut(BaseModel):
    items: list[ProjectOut]
    next_page_token: str | None = None


class MemberCreate(BaseModel):
    member_id: str = Field(min_length=1, max_length=40)
    role: ProjectRole


class MemberOut(BaseModel):
    user_id: UUID
    name: str
    email: str
    role: ProjectRole


class MemberListOut(BaseModel):
    items: list[MemberOut]
    next_cursor: str | None = None
