from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import WRITE_ROLES, api_error, get_current_user, parse_if_match, require_project_role
from app.models import Activity, Claim, Comment, Evidence, IssueTransition, Paper, ProjectMember, ProjectRole, ReviewIssue, ReviewSession, Task, User
from app.schemas.evidence import EvidenceCreate, EvidenceOut
from app.schemas.review import CommentCreate, CommentListOut, CommentOut, CommentUpdate, IssueCreate, IssueListOut, IssueTransitionPage, IssueTransitionRequest, IssueUpdate, ResolveIssueRequest, ReviewIssueOut, ReviewSessionCreate, ReviewSessionListOut, ReviewSessionOut
from app.services.authorization import authorize_issue, authorize_session
from app.services.idempotency import remember, replay
from app.services.issue_service import TRANSITIONS, transition_issue
from app.services.jobs import create_job
from app.services.realtime import broadcast_sync
from app.services.realtime_service import publish_after_commit
from app.services.task_service import sync_task_from_issue
from app.models.types import utcnow
from .evidence import create_evidence_record

router = APIRouter(tags=["Reviews"])


def validate_assignee(assignee_id: UUID | None, project_id: UUID, db: Session) -> None:
    if assignee_id is not None and db.query(ProjectMember).filter(ProjectMember.project_id == project_id, ProjectMember.user_id == assignee_id).first() is None:
        raise api_error(400, "INVALID_ASSIGNEE", "Assignee must be a project member")


@router.get("/projects/{project_id}/review-sessions", response_model=ReviewSessionListOut)
def list_review_sessions(
    project_id: UUID,
    cursor: UUID | None = None,
    limit: int = Query(default=20, ge=1, le=100),
    membership=Depends(require_project_role(ProjectRole.owner, ProjectRole.editor, ProjectRole.reviewer, ProjectRole.viewer)),
    db: Session = Depends(get_db),
):
    query = db.query(ReviewSession).filter(ReviewSession.project_id == project_id).order_by(ReviewSession.started_at.desc(), ReviewSession.id.desc())
    if cursor:
        query = query.filter(ReviewSession.id < cursor)
    items = query.limit(limit + 1).all()
    return ReviewSessionListOut(items=items[:limit], next_cursor=str(items[-1].id) if len(items) > limit else None)


@router.post("/projects/{project_id}/review-sessions", response_model=ReviewSessionOut, status_code=202)
def create_review_session(project_id: UUID, payload: ReviewSessionCreate, idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"), current_user: User = Depends(get_current_user), membership=Depends(require_project_role(*WRITE_ROLES)), db: Session = Depends(get_db)):
    request = payload.model_dump(mode="json")
    scope = f"review-session:{current_user.id}:{project_id}"
    previous = replay(db, scope, idempotency_key, request)
    if previous is not None:
        return previous[1]
    paper_ids = list(dict.fromkeys(payload.paper_ids))
    if db.query(Paper).filter(Paper.id.in_(paper_ids), Paper.project_id == project_id).count() != len(paper_ids):
        raise api_error(400, "INVALID_PAPER", "All papers must belong to the project")
    claim_ids = list(dict.fromkeys(payload.claim_ids))
    if db.query(Claim).filter(Claim.id.in_(claim_ids), Claim.project_id == project_id).count() != len(claim_ids):
        raise api_error(400, "INVALID_CLAIM", "All claims must belong to the project")
    session = ReviewSession(project_id=project_id, mode=payload.mode, title=payload.title or ("Cross-paper review" if payload.mode == "cross_paper" else "Paper review"), paper_ids=[str(item) for item in paper_ids], claim_ids=[str(item) for item in claim_ids], status="active")
    db.add(session)
    db.flush()
    create_job(db, "run_review", {"session_id": str(session.id)}, project_id=project_id, created_by=current_user.id, idempotency_key=f"run-review:{session.id}")
    remember(db, scope, idempotency_key, request, current_user.id, 202, session, str(session.id))
    db.commit()
    db.refresh(session)
    return session


@router.get("/review-sessions/{session_id}", response_model=ReviewSessionOut)
def get_review_session(session_id: UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return authorize_session(db, current_user, session_id)


@router.get("/review-sessions/{session_id}/issues", response_model=IssueListOut)
def list_review_issues(session_id: UUID, status: list[str] | None = Query(default=None), severity: list[str] | None = Query(default=None), assignee_id: UUID | None = None, cursor: str | None = None, limit: int = Query(default=50, ge=1, le=100), current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    session = authorize_session(db, current_user, session_id)
    query = db.query(ReviewIssue).filter(ReviewIssue.session_id == session.id)
    if status:
        query = query.filter(ReviewIssue.status.in_(status))
    if severity:
        query = query.filter(ReviewIssue.severity.in_(severity))
    if assignee_id:
        query = query.filter(ReviewIssue.assignee_id == assignee_id)
    query = query.order_by(ReviewIssue.created_at, ReviewIssue.id)
    if cursor:
        query = query.filter(ReviewIssue.id < UUID(cursor))
    items = query.limit(limit + 1).all()
    return IssueListOut(items=items[:limit], next_cursor=str(items[-1].id) if len(items) > limit else None)


@router.post("/review-sessions/{session_id}/issues", response_model=ReviewIssueOut, status_code=201)
def create_review_issue(session_id: UUID, payload: IssueCreate, idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"), current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    session = authorize_session(db, current_user, session_id, action="create_issue")
    request = payload.model_dump(mode="json")
    scope = f"review-issue:{current_user.id}:{session_id}"
    previous = replay(db, scope, idempotency_key, request)
    if previous is not None:
        return previous[1]
    validate_assignee(payload.assignee_id, session.project_id, db)
    evidence = db.query(Evidence).filter(Evidence.id.in_(payload.evidence_ids), Evidence.project_id == session.project_id).all() if payload.evidence_ids else []
    if len(evidence) != len(set(payload.evidence_ids)):
        raise api_error(400, "INVALID_EVIDENCE", "Evidence must belong to the issue project")
    issue = ReviewIssue(session_id=session.id, project_id=session.project_id, title=payload.title, description=payload.description, issue_type=payload.issue_type, severity=payload.severity, status="assigned" if payload.assignee_id else "open", assignee_id=payload.assignee_id, due_at=payload.due_at, anchor=payload.anchor.model_dump(mode="json") if payload.anchor else None, evidence_ids=[str(item) for item in payload.evidence_ids], suggested_action=payload.suggested_action, resolution_criteria=payload.resolution_criteria, source=payload.source, created_by=current_user.id)
    db.add(issue)
    db.flush()
    for item in evidence:
        item.issue_id = issue.id
    sync_task_from_issue(issue, db)
    db.add(Activity(project_id=issue.project_id, actor_id=current_user.id, action="issue.created", target_type="issue", target_id=str(issue.id)))
    publish_after_commit(db, session.id, "issue.created", current_user.id, {"issue_id": str(issue.id)})
    remember(db, scope, idempotency_key, request, current_user.id, 201, issue, str(issue.id))
    db.commit()
    db.refresh(issue)
    broadcast_sync(session.id, "issue.created", {"issue_id": str(issue.id)}, actor_id=current_user.id)
    return issue


@router.get("/issues/{issue_id}", response_model=ReviewIssueOut)
def get_review_issue(issue_id: UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return authorize_issue(db, current_user, issue_id)


@router.patch("/issues/{issue_id}", response_model=ReviewIssueOut)
def update_review_issue(issue_id: UUID, payload: IssueUpdate, if_match: str = Header(alias="If-Match"), current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    issue = authorize_issue(db, current_user, issue_id, action="handle_issue")
    expected = parse_if_match(if_match)
    if issue.version != expected:
        raise api_error(409, "VERSION_CONFLICT", "Issue has been updated by another user")
    if "assignee_id" in payload.model_fields_set:
        validate_assignee(payload.assignee_id, issue.project_id, db)
    status_changed = "status" in payload.model_fields_set and payload.status is not None and payload.status != issue.status
    if status_changed:
        transition_issue(db, issue.id, to_status=payload.status, actor_id=current_user.id, expected_version=expected, note=payload.resolution_summary, assignee_id=payload.assignee_id)
    values = {"version": issue.version + (0 if status_changed else 1), "updated_at": utcnow()}
    for field in ("title", "description", "severity", "due_at"):
        if field in payload.model_fields_set:
            values[field] = getattr(payload, field)
    if "assignee_id" in payload.model_fields_set:
        values["assignee_id"] = payload.assignee_id
    if "resolution_summary" in payload.model_fields_set and not status_changed:
        values["resolution_summary"] = payload.resolution_summary
    result = db.execute(update(ReviewIssue).where(ReviewIssue.id == issue.id, ReviewIssue.version == issue.version).values(**values))
    if result.rowcount != 1:
        raise api_error(409, "VERSION_CONFLICT", "Issue has been updated by another user")
    db.flush()
    db.refresh(issue)
    sync_task_from_issue(issue, db)
    publish_after_commit(db, issue.session_id, "issue.updated", current_user.id, {"issue_id": str(issue.id), "status": issue.status})
    db.commit()
    broadcast_sync(issue.session_id, "issue.updated", {"issue_id": str(issue.id), "status": issue.status}, actor_id=current_user.id)
    return issue


@router.post("/issues/{issue_id}/transitions", response_model=ReviewIssueOut)
def transition_review_issue(issue_id: UUID, payload: IssueTransitionRequest, if_match: str = Header(alias="If-Match"), idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"), current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    authorize_issue(db, current_user, issue_id, action="handle_issue")
    request = {**payload.model_dump(mode="json"), "if_match": if_match}
    scope = f"issue-transition:{current_user.id}:{issue_id}"
    previous = replay(db, scope, idempotency_key, request)
    if previous is not None:
        return previous[1]
    issue = transition_issue(db, issue_id, to_status=payload.to_status, actor_id=current_user.id, expected_version=parse_if_match(if_match), note=payload.note, reviewer_id=payload.reviewer_id, assignee_id=payload.assignee_id, evidence_ids=payload.evidence_ids, matrix_change=payload.matrix_change)
    publish_after_commit(db, issue.session_id, "issue.updated", current_user.id, {"issue_id": str(issue.id), "status": issue.status})
    remember(db, scope, idempotency_key, request, current_user.id, 200, issue, str(issue.id))
    db.commit()
    broadcast_sync(issue.session_id, "issue.updated", {"issue_id": str(issue.id), "status": issue.status}, actor_id=current_user.id)
    return issue


@router.get("/issues/{issue_id}/transitions", response_model=IssueTransitionPage)
def list_issue_transitions(issue_id: UUID, cursor: str | None = None, limit: int = Query(default=50, ge=1, le=100), current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    authorize_issue(db, current_user, issue_id)
    query = db.query(IssueTransition).filter(IssueTransition.issue_id == issue_id).order_by(IssueTransition.created_at, IssueTransition.id)
    if cursor:
        query = query.filter(IssueTransition.id < UUID(cursor))
    items = query.limit(limit + 1).all()
    return IssueTransitionPage(items=items[:limit], next_cursor=str(items[-1].id) if len(items) > limit else None)


@router.post("/issues/{issue_id}/resolve", response_model=ReviewIssueOut)
def resolve_issue(issue_id: UUID, payload: ResolveIssueRequest, if_match: str = Header(alias="If-Match"), current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    authorize_issue(db, current_user, issue_id, action="handle_issue")
    issue = transition_issue(db, issue_id, to_status="resolved", actor_id=current_user.id, expected_version=parse_if_match(if_match), note=payload.resolution_summary, reviewer_id=payload.reviewer_id)
    publish_after_commit(db, issue.session_id, "issue.updated", current_user.id, {"issue_id": str(issue.id), "status": issue.status})
    db.commit()
    broadcast_sync(issue.session_id, "issue.updated", {"issue_id": str(issue.id), "status": issue.status}, actor_id=current_user.id)
    return issue


@router.get("/issues/{issue_id}/comments", response_model=CommentListOut)
def list_issue_comments(issue_id: UUID, cursor: str | None = None, limit: int = Query(default=50, ge=1, le=100), current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    issue = authorize_issue(db, current_user, issue_id)
    query = db.query(Comment).filter(Comment.issue_id == issue.id).order_by(Comment.created_at, Comment.id)
    if cursor:
        query = query.filter(Comment.id < UUID(cursor))
    items = query.limit(limit + 1).all()
    return CommentListOut(items=items[:limit], next_cursor=str(items[-1].id) if len(items) > limit else None)


@router.post("/issues/{issue_id}/comments", response_model=CommentOut, status_code=201)
def create_issue_comment(issue_id: UUID, payload: CommentCreate, idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"), current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    issue = authorize_issue(db, current_user, issue_id, action="comment")
    request = payload.model_dump(mode="json")
    scope = f"issue-comment:{current_user.id}:{issue_id}"
    previous = replay(db, scope, idempotency_key, request)
    if previous is not None:
        return previous[1]
    comment = Comment(issue_id=issue.id, author_id=current_user.id, body=payload.body, anchor=payload.anchor.model_dump(mode="json") if payload.anchor else None)
    db.add(comment)
    publish_after_commit(db, issue.session_id, "issue.comment_added", current_user.id, {"issue_id": str(issue.id), "comment_id": str(comment.id)})
    remember(db, scope, idempotency_key, request, current_user.id, 201, comment, str(comment.id))
    db.commit()
    db.refresh(comment)
    broadcast_sync(issue.session_id, "issue.comment_added", {"issue_id": str(issue.id), "comment_id": str(comment.id)}, actor_id=current_user.id)
    return comment


@router.patch("/issues/{issue_id}/comments/{comment_id}", response_model=CommentOut)
def edit_issue_comment(issue_id: UUID, comment_id: UUID, payload: CommentUpdate, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    authorize_issue(db, current_user, issue_id, action="comment")
    comment = db.query(Comment).filter(Comment.id == comment_id, Comment.issue_id == issue_id).one_or_none()
    if comment is None:
        raise api_error(404, "NOT_FOUND", "Comment not found")
    if comment.author_id != current_user.id:
        raise api_error(403, "FORBIDDEN", "Only the author can edit a comment")
    comment.body = payload.body
    comment.edited_at = utcnow()
    db.commit()
    db.refresh(comment)
    return comment


@router.delete("/issues/{issue_id}/comments/{comment_id}", status_code=204)
def delete_issue_comment(issue_id: UUID, comment_id: UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    issue = authorize_issue(db, current_user, issue_id, action="comment")
    comment = db.query(Comment).filter(Comment.id == comment_id, Comment.issue_id == issue_id).one_or_none()
    if comment is None:
        raise api_error(404, "NOT_FOUND", "Comment not found")
    if comment.author_id != current_user.id:
        raise api_error(403, "FORBIDDEN", "Only the author can delete a comment")
    db.delete(comment)
    db.commit()
    from fastapi import Response
    return Response(status_code=204)


@router.post("/issues/{issue_id}/evidence", response_model=EvidenceOut, status_code=201)
def add_issue_evidence(issue_id: UUID, payload: EvidenceCreate, idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"), current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    issue = authorize_issue(db, current_user, issue_id, action="evidence")
    request = payload.model_dump(mode="json")
    scope = f"issue-evidence:{current_user.id}:{issue_id}"
    previous = replay(db, scope, idempotency_key, request)
    if previous is not None:
        return previous[1]
    claim_id = payload.claim_id or issue.claim_id
    if claim_id is None:
        raise api_error(400, "CLAIM_REQUIRED", "A claim_id is required when the issue is not linked to a claim")
    claim = db.get(Claim, claim_id)
    if claim is None or claim.project_id != issue.project_id:
        raise api_error(400, "INVALID_CLAIM", "Claim must belong to the issue project")
    session = db.get(ReviewSession, issue.session_id)
    payload.claim_id = claim_id
    evidence = create_evidence_record(payload, claim, db, current_user, issue=issue, session=session, commit=False)
    if issue.status != "evidence_added" and "evidence_added" in TRANSITIONS.get(issue.status, set()):
        transition_issue(db, issue.id, to_status="evidence_added", actor_id=current_user.id, expected_version=issue.version, evidence_ids=[evidence.id])
    else:
        issue.evidence_ids = [*issue.evidence_ids, str(evidence.id)]
        issue.version += 1
        sync_task_from_issue(issue, db)
    publish_after_commit(db, issue.session_id, "evidence.added", current_user.id, {"issue_id": str(issue.id), "evidence_id": str(evidence.id), "claim_id": str(evidence.claim_id)})
    remember(db, scope, idempotency_key, request, current_user.id, 201, evidence, str(evidence.id))
    db.commit()
    db.refresh(evidence)
    broadcast_sync(issue.session_id, "evidence.added", {"issue_id": str(issue.id), "evidence_id": str(evidence.id), "claim_id": str(evidence.claim_id)}, actor_id=current_user.id)
    return evidence


@router.post("/review-sessions/{session_id}/complete", response_model=ReviewSessionOut)
def complete_review_session(session_id: UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    session = authorize_session(db, current_user, session_id, action="handle_issue")
    issues = db.query(ReviewIssue).filter(ReviewIssue.session_id == session.id).all()
    if any(issue.status not in {"resolved", "dismissed"} and issue.severity == "blocker" for issue in issues):
        raise api_error(409, "UNRESOLVED_BLOCKERS", "Resolve or dismiss all blockers before completing review")
    if any(issue.status not in {"resolved", "dismissed"} and issue.severity == "major" and issue.assignee_id is None for issue in issues):
        raise api_error(409, "UNASSIGNED_MAJOR", "Assign all unresolved major issues before completing review")
    if any(issue.status == "pending_recheck" for issue in issues):
        raise api_error(409, "PENDING_RECHECK", "Complete pending rechecks before finishing review")
    session.status = "completed"
    session.completed_at = utcnow()
    db.add(Activity(project_id=session.project_id, actor_id=current_user.id, action="review.completed", target_type="review_session", target_id=str(session.id)))
    db.commit()
    db.refresh(session)
    return session
