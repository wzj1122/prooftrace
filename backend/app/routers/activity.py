from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models import Activity, Project, User
from app.schemas.realtime import ActivityOut, ActivityPage
from app.services.authorization import _authorize
from app.services.graph_service import project_graph
from app.services.pagination import decode_cursor, encode_cursor
from app.services.realtime_service import publish_after_commit

router = APIRouter(tags=["Graph"])


@router.get("/projects/{project_id}/graph", operation_id="getProjectGraph")
def get_graph(project_id: UUID, claim_id: UUID | None = None, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _authorize(db, current_user, project_id)
    return project_graph(db, project_id, claim_id)


@router.get("/projects/{project_id}/activity", response_model=ActivityPage, operation_id="listProjectActivity")
def list_activity(project_id: UUID, cursor: str | None = None, target_id: str | None = None, limit: int = Query(default=50, ge=1, le=100), current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _authorize(db, current_user, project_id)
    query = db.query(Activity).filter(Activity.project_id == project_id).order_by(Activity.created_at.desc(), Activity.id.desc())
    if target_id:
        query = query.filter(Activity.target_id == target_id)
    decoded = decode_cursor(cursor, datetime, UUID)
    if decoded:
        from sqlalchemy import and_
        query = query.filter(and_(Activity.created_at < decoded[0], Activity.id < decoded[1]))
    items = query.limit(limit + 1).all()
    next_cursor = encode_cursor(items[-2].created_at, items[-2].id) if len(items) > limit else None
    serialized = [{"id": item.id, "project_id": item.project_id, "actor_id": item.actor_id, "action": item.action, "target_type": item.target_type, "target_id": item.target_id, "metadata": item.metadata_, "created_at": item.created_at} for item in items[:limit]]
    return ActivityPage(items=serialized, next_cursor=next_cursor)
