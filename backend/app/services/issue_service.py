from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.dependencies import api_error
from app.models import Activity, Evidence, IssueTransition, ProjectMember, ReviewIssue, Task
from app.models.types import utcnow


TRANSITIONS = {
    "open": {"triage", "dismissed", "resolved"},
    "triage": {"assigned", "dismissed"},
    "assigned": {"evidence_added", "pending_recheck", "dismissed"},
    "evidence_added": {"pending_recheck", "assigned", "dismissed"},
    "pending_recheck": {"resolved", "evidence_added", "dismissed"},
    "resolved": {"assigned"},
    "dismissed": {"open"},
}


def transition_issue(
    db: Session, issue_id: UUID, *, to_status: str, actor_id: UUID,
    expected_version: int, note: str | None = None, reviewer_id: UUID | None = None,
    assignee_id: UUID | None = None, evidence_ids: list[UUID] | None = None,
    matrix_change: bool = False, actor_is_ai: bool = False,
) -> ReviewIssue:
    issue = db.get(ReviewIssue, issue_id)
    if issue is None:
        raise api_error(404, "NOT_FOUND", "Issue not found")
    if actor_is_ai:
        raise api_error(403, "AI_TRANSITION_FORBIDDEN", "AI cannot resolve, dismiss or transition issues")
    if to_status not in TRANSITIONS.get(issue.status, set()):
        raise api_error(409, "INVALID_TRANSITION", f"Cannot transition from {issue.status} to {to_status}")
    note = note.strip() if note else None
    if to_status in {"pending_recheck", "resolved", "dismissed"} or issue.status == "dismissed":
        if not note:
            raise api_error(400, "NOTE_REQUIRED", f"{to_status} requires a note")
    if to_status == "assigned":
        assignee_id = assignee_id if assignee_id is not None else issue.assignee_id
        if assignee_id is None:
            raise api_error(400, "ASSIGNEE_REQUIRED", "Assigned issues require an assignee")
        if db.query(ProjectMember).filter(ProjectMember.project_id == issue.project_id, ProjectMember.user_id == assignee_id).first() is None:
            raise api_error(400, "INVALID_ASSIGNEE", "Assignee must be a project member")
    if to_status == "resolved":
        reviewer_id = reviewer_id or actor_id
        if db.query(ProjectMember).filter(ProjectMember.project_id == issue.project_id, ProjectMember.user_id == reviewer_id).first() is None:
            raise api_error(400, "INVALID_REVIEWER", "Reviewer must be a project member")
    linked = list(issue.evidence_ids or [])
    if to_status == "evidence_added":
        new_ids = [str(item) for item in evidence_ids or [] if str(item) not in linked]
        if not new_ids and not matrix_change:
            raise api_error(400, "EVIDENCE_REQUIRED", "evidence_added requires new evidence or a matrix change")
        for item in new_ids:
            evidence = db.get(Evidence, UUID(item))
            if evidence is None or evidence.project_id != issue.project_id or evidence.issue_id != issue.id:
                raise api_error(400, "INVALID_EVIDENCE", "Evidence must already be linked to this issue")
        linked.extend(new_ids)
    values = {
        "status": to_status, "version": issue.version + 1,
        "assignee_id": assignee_id if to_status == "assigned" else issue.assignee_id,
        "evidence_ids": linked, "updated_at": utcnow(),
    }
    if to_status in {"resolved", "dismissed"}:
        values["resolution_summary"] = note
    if to_status == "resolved":
        values["resolved_at"] = utcnow()
    elif issue.status == "resolved":
        values["resolved_at"] = None
    result = db.execute(
        update(ReviewIssue).where(ReviewIssue.id == issue.id, ReviewIssue.version == expected_version).values(**values)
    )
    if result.rowcount != 1:
        raise api_error(409, "VERSION_CONFLICT", "Issue has been updated by another user")
    db.add(IssueTransition(issue_id=issue.id, from_status=issue.status, to_status=to_status, actor_id=actor_id, note=note))
    db.add(Activity(project_id=issue.project_id, actor_id=actor_id, action="issue.transitioned", target_type="issue", target_id=str(issue.id), metadata_={"from": issue.status, "to": to_status}))
    db.flush()
    db.refresh(issue)
    from .task_service import sync_task_from_issue
    sync_task_from_issue(issue, db)
    return issue
