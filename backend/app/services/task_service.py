from sqlalchemy.orm import Session

from app.models import ReviewIssue, Task
from app.models.types import utcnow


ISSUE_TO_TASK = {
    "open": "todo",
    "triage": "todo",
    "assigned": "in_progress",
    "evidence_added": "in_progress",
    "pending_recheck": "in_review",
    "resolved": "done",
    "dismissed": "blocked",
}

TASK_TO_ISSUE = {
    "todo": "open",
    "in_progress": "evidence_added",
    "in_review": "pending_recheck",
    "done": "resolved",
    "blocked": "dismissed",
}


def sync_task_from_issue(issue: ReviewIssue, db: Session) -> Task:
    task = db.query(Task).filter(Task.issue_id == issue.id).one_or_none()
    if task is None:
        task = Task(issue_id=issue.id, project_id=issue.project_id, title=issue.title, version=1)
        db.add(task)
    task.title = issue.title
    task.assignee_id = issue.assignee_id
    task.due_at = issue.due_at
    task.status = ISSUE_TO_TASK[issue.status]
    task.priority = {"blocker": "urgent", "major": "high", "minor": "medium", "suggestion": "low"}[issue.severity]
    task.completed_at = utcnow() if issue.status == "resolved" else None
    task.version += 1
    db.flush()
    return task


def update_task(db: Session, task_id, payload, actor_id, expected_version: int):
    from sqlalchemy import update
    from app.dependencies import api_error
    from app.models import ProjectMember

    task = db.get(Task, task_id)
    if task is None:
        raise api_error(404, "NOT_FOUND", "Task not found")
    if task.version != expected_version:
        raise api_error(409, "VERSION_CONFLICT", "Task has been updated by another user")
    values = {"version": task.version + 1, "updated_at": utcnow()}
    cas_version = expected_version
    if "assignee_id" in payload.model_fields_set:
        if payload.assignee_id is not None and db.query(ProjectMember).filter(ProjectMember.project_id == task.project_id, ProjectMember.user_id == payload.assignee_id).first() is None:
            raise api_error(400, "INVALID_ASSIGNEE", "Assignee must be a project member")
        values["assignee_id"] = payload.assignee_id
    if "priority" in payload.model_fields_set and payload.priority is not None:
        values["priority"] = payload.priority
    if "due_at" in payload.model_fields_set:
        values["due_at"] = payload.due_at
    if "status" in payload.model_fields_set and payload.status is not None:
        from .issue_service import transition_issue
        issue = db.get(ReviewIssue, task.issue_id)
        note = getattr(payload, "resolution_summary", None) or getattr(payload, "note", None)
        transition_issue(db, issue.id, to_status=TASK_TO_ISSUE[payload.status], actor_id=actor_id, expected_version=issue.version, note=note, assignee_id=values.get("assignee_id", issue.assignee_id))
        task = db.query(Task).filter(Task.issue_id == issue.id).one()
        values["version"] = task.version + 1
        values["status"] = payload.status
        cas_version = task.version
    result = db.execute(update(Task).where(Task.id == task.id, Task.version == cas_version).values(**values))
    if result.rowcount != 1:
        raise api_error(409, "VERSION_CONFLICT", "Task has been updated by another user")
    db.flush()
    db.refresh(task)
    return task
