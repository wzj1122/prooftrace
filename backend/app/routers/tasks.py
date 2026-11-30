from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user, parse_if_match, require_project_role
from app.models import ProjectMember, ProjectRole, ReviewIssue, Task, User
from app.schemas.task import TaskListOut, TaskOut, TaskUpdate
from app.services.authorization import authorize_task
from app.services.realtime import broadcast_sync
from app.services.realtime_service import publish_after_commit
from app.services.task_service import update_task

router = APIRouter(tags=["Tasks"])


@router.get("/projects/{project_id}/tasks", response_model=TaskListOut)
def list_project_tasks(project_id: UUID, cursor: str | None = None, limit: int = Query(default=100, ge=1, le=200), membership=Depends(require_project_role(ProjectRole.owner, ProjectRole.editor, ProjectRole.reviewer, ProjectRole.viewer)), db: Session = Depends(get_db)):
    query = db.query(Task).filter(Task.project_id == project_id).order_by(Task.created_at, Task.id)
    if cursor:
        query = query.filter(Task.id < UUID(cursor))
    items = query.limit(limit + 1).all()
    return TaskListOut(items=items[:limit], next_cursor=str(items[-1].id) if len(items) > limit else None)


@router.get("/tasks/{task_id}", response_model=TaskOut)
def get_task(task_id: UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return authorize_task(db, current_user, task_id)


@router.patch("/tasks/{task_id}", response_model=TaskOut)
def patch_task(task_id: UUID, payload: TaskUpdate, if_match: str = Header(alias="If-Match"), current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    authorize_task(db, current_user, task_id, action="handle_issue")
    expected = parse_if_match(if_match)
    task = update_task(db, task_id, payload, current_user.id, expected)
    issue = db.get(ReviewIssue, task.issue_id)
    publish_after_commit(db, issue.session_id, "task.updated", current_user.id, {"task_id": str(task.id), "issue_id": str(task.issue_id), "status": task.status})
    if issue.status in {"resolved", "dismissed", "pending_recheck", "assigned", "evidence_added"}:
        publish_after_commit(db, issue.session_id, "issue.updated", current_user.id, {"issue_id": str(issue.id), "status": issue.status})
    db.commit()
    broadcast_sync(issue.session_id, "task.updated", {"task_id": str(task.id), "issue_id": str(task.issue_id), "status": task.status}, actor_id=current_user.id)
    return task
