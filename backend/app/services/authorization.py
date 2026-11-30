from uuid import UUID

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import (
    Claim, Evidence, Matrix, Paper, Project, ProjectMember, ProjectRole,
    Report, ReviewIssue, ReviewSession, Task, User,
)

READ_ROLES = {ProjectRole.owner, ProjectRole.editor, ProjectRole.reviewer, ProjectRole.viewer}
WRITE_ROLES = {ProjectRole.owner, ProjectRole.editor}
REVIEW_ROLES = {ProjectRole.owner, ProjectRole.editor, ProjectRole.reviewer}
ACTION_ROLES = {
    "read": READ_ROLES,
    "export": READ_ROLES,
    "upload": WRITE_ROLES,
    "matrix_write": WRITE_ROLES,
    "create_issue": REVIEW_ROLES,
    "comment": REVIEW_ROLES,
    "evidence": REVIEW_ROLES,
    "handle_issue": REVIEW_ROLES,
    "write": WRITE_ROLES,
}


def _not_found() -> HTTPException:
    return HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Resource not found", "details": {}, "trace_id": "authorization"})


def _authorize(db: Session, user: User, project_id: UUID, *, write: bool = False, action: str = "read"):
    project = db.get(Project, project_id)
    if project is None or project.status == "deleted":
        raise _not_found()
    membership = db.query(ProjectMember).filter(
        ProjectMember.project_id == project_id, ProjectMember.user_id == user.id
    ).one_or_none()
    if membership is None:
        raise _not_found()
    action = "write" if write and action == "read" else action
    if ProjectRole(membership.role) not in ACTION_ROLES.get(action, READ_ROLES):
        raise HTTPException(status_code=403, detail={"code": "FORBIDDEN", "message": "Insufficient project permissions", "details": {}, "trace_id": "authorization"})
    if project.status == "archived" and action not in {"read", "export"}:
        raise HTTPException(status_code=403, detail={"code": "PROJECT_ARCHIVED", "message": "Archived projects are read-only", "details": {}, "trace_id": "authorization"})
    return project


def authorize_paper(db: Session, user: User, paper_id: UUID, **kwargs) -> Paper:
    paper = db.get(Paper, paper_id)
    if paper is None:
        raise _not_found()
    _authorize(db, user, paper.project_id, **kwargs)
    return paper


def authorize_matrix(db: Session, user: User, matrix_id: UUID, **kwargs) -> Matrix:
    matrix = db.get(Matrix, matrix_id)
    if matrix is None:
        raise _not_found()
    _authorize(db, user, matrix.project_id, **kwargs)
    return matrix


def authorize_claim(db: Session, user: User, claim_id: UUID, **kwargs) -> Claim:
    claim = db.get(Claim, claim_id)
    if claim is None:
        raise _not_found()
    _authorize(db, user, claim.project_id, **kwargs)
    return claim


def authorize_evidence(db: Session, user: User, evidence_id: UUID, **kwargs) -> Evidence:
    evidence = db.get(Evidence, evidence_id)
    if evidence is None:
        raise _not_found()
    _authorize(db, user, evidence.project_id, **kwargs)
    return evidence


def authorize_session(db: Session, user: User, session_id: UUID, **kwargs) -> ReviewSession:
    session = db.get(ReviewSession, session_id)
    if session is None:
        raise _not_found()
    _authorize(db, user, session.project_id, **kwargs)
    return session


def authorize_issue(db: Session, user: User, issue_id: UUID, **kwargs) -> ReviewIssue:
    issue = db.get(ReviewIssue, issue_id)
    if issue is None:
        raise _not_found()
    _authorize(db, user, issue.project_id, **kwargs)
    return issue


def authorize_task(db: Session, user: User, task_id: UUID, **kwargs) -> Task:
    task = db.get(Task, task_id)
    if task is None:
        raise _not_found()
    _authorize(db, user, task.project_id, **kwargs)
    return task


def authorize_report(db: Session, user: User, report_id: UUID, **kwargs) -> Report:
    report = db.get(Report, report_id)
    if report is None:
        raise _not_found()
    _authorize(db, user, report.project_id, **kwargs)
    return report
