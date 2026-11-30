from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import api_error, get_current_user, require_project_role
from app.models import Project, ProjectMember, ProjectRole, User
from app.schemas.project import MemberCreate, MemberListOut, MemberOut, ProjectCreate, ProjectListOut, ProjectOut
from app.seed import stable_id
from app.services.pagination import decode_cursor, encode_cursor

router = APIRouter(prefix="/projects", tags=["Projects"])


@router.get("", response_model=ProjectListOut)
def list_projects(
    cursor: str | None = None,
    limit: int = Query(default=20, ge=1, le=100),
    page_size: int | None = Query(default=None, ge=1, le=100, deprecated=True),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    page_limit = page_size if page_size is not None else limit
    query = (
        db.query(Project)
        .join(ProjectMember, ProjectMember.project_id == Project.id)
        .filter(ProjectMember.user_id == current_user.id, Project.status != "deleted")
        .order_by(Project.created_at.desc(), Project.id.desc())
    )
    decoded = decode_cursor(cursor, datetime, UUID)
    if decoded:
        created_at, project_id = decoded
        query = query.filter(or_(
            Project.created_at < created_at,
            and_(Project.created_at == created_at, Project.id < project_id),
        ))
    items = query.limit(page_limit + 1).all()
    next_page_token = encode_cursor(items[-2].created_at, items[-2].id) if len(items) > page_limit else None
    return ProjectListOut(items=items[:page_limit], next_page_token=next_page_token)


@router.post("", response_model=ProjectOut, status_code=201)
def create_project(
    payload: ProjectCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = Project(**payload.model_dump(), created_by=current_user.id)
    db.add(project)
    db.flush()
    db.add(ProjectMember(project_id=project.id, user_id=current_user.id, role=ProjectRole.owner.value))
    db.commit()
    db.refresh(project)
    return project


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(
    project_id: UUID,
    request: Request,
    membership=Depends(require_project_role(ProjectRole.owner, ProjectRole.editor, ProjectRole.reviewer, ProjectRole.viewer)),
    db: Session = Depends(get_db),
):
    return request.state.project


@router.delete("/{project_id}", status_code=204)
def delete_project(
    project_id: UUID,
    request: Request,
    membership=Depends(require_project_role(ProjectRole.owner)),
    db: Session = Depends(get_db),
):
    project = request.state.project
    project.status = "deleted"
    db.commit()
    return Response(status_code=204)


@router.get("/{project_id}/members", response_model=MemberListOut)
def list_members(
    project_id: UUID,
    request: Request,
    cursor: str | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    membership=Depends(require_project_role(ProjectRole.owner, ProjectRole.editor, ProjectRole.reviewer, ProjectRole.viewer)),
    db: Session = Depends(get_db),
):
    query = (
        db.query(ProjectMember, User)
        .join(User, User.id == ProjectMember.user_id)
        .filter(ProjectMember.project_id == project_id)
        .order_by(ProjectMember.created_at, ProjectMember.user_id)
    )
    decoded = decode_cursor(cursor, datetime, UUID)
    if decoded:
        created_at, user_id = decoded
        query = query.filter(or_(
            ProjectMember.created_at > created_at,
            and_(ProjectMember.created_at == created_at, ProjectMember.user_id > user_id),
        ))
    rows = query.limit(limit + 1).all()
    next_cursor = encode_cursor(rows[-2][0].created_at, rows[-2][0].user_id) if len(rows) > limit else None
    return MemberListOut(items=[
        MemberOut(user_id=member.user_id, name=user.name, email=user.email, role=member.role)
        for member, user in rows[:limit]
    ], next_cursor=next_cursor)


@router.post("/{project_id}/members", response_model=MemberOut, status_code=201)
def add_member(
    project_id: UUID,
    payload: MemberCreate,
    request: Request,
    membership=Depends(require_project_role(ProjectRole.owner)),
    db: Session = Depends(get_db),
):
    user = db.get(User, stable_id(payload.member_id))
    if user is None:
        raise api_error(404, "NOT_FOUND", "User must sign in once before being added")
    existing = (
        db.query(ProjectMember)
        .filter(ProjectMember.project_id == project_id, ProjectMember.user_id == user.id)
        .one_or_none()
    )
    if existing is None:
        db.add(ProjectMember(project_id=project_id, user_id=user.id, role=payload.role.value))
    else:
        existing.role = payload.role.value
    db.commit()
    return MemberOut(user_id=user.id, name=user.name, email=user.email, role=payload.role)
