import hashlib
import secrets
from datetime import timedelta, timezone
from uuid import UUID

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.config import get_settings
from app.dependencies import api_error
from app.models import Comment, Evidence, IdempotencyRecord, OutboxEvent, ReviewIssue, ReviewSession, Task, User
from app.models.types import utcnow
from app.services.realtime import manager


def validate_origin(origin: str | None) -> bool:
    return origin is not None and origin in set(get_settings().public_origins)


def issue_ticket(db: Session | None = None, *, session_id: UUID, user_id: UUID, session_factory=None) -> str:
    owns_session = db is None
    if owns_session:
        if session_factory is None:
            raise ValueError("session_factory is required when db is omitted")
        db = session_factory()
    try:
        raw = secrets.token_urlsafe(32)
        digest = hashlib.sha256(raw.encode()).hexdigest()
        db.add(IdempotencyRecord(
            scope="ws_ticket", key=digest, user_id=user_id,
            request_hash=hashlib.sha256(str(session_id).encode()).hexdigest(),
            response_status=200, response_body={"user_id": str(user_id), "session_id": str(session_id), "consumed": False},
            resource_id=raw[:12], expires_at=utcnow() + timedelta(seconds=60),
        ))
        db.commit()
        return raw
    finally:
        if owns_session:
            db.close()


def consume_ticket(db: Session, raw: str, session_id: UUID) -> UUID | None:
    digest = hashlib.sha256(raw.encode()).hexdigest()
    record = db.query(IdempotencyRecord).filter(IdempotencyRecord.scope == "ws_ticket", IdempotencyRecord.key == digest).one_or_none()
    if record is None:
        return None
    now = utcnow()
    expiry = record.expires_at
    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)
    if expiry <= now:
        return None
    if record.response_body.get("session_id") != str(session_id):
        return None
    result = db.execute(
        update(IdempotencyRecord)
        .where(
            IdempotencyRecord.id == record.id,
            IdempotencyRecord.response_status == 200,
            IdempotencyRecord.expires_at > now,
        )
        .values(response_status=201)
        .execution_options(synchronize_session=False)
    )
    if result.rowcount != 1:
        db.rollback()
        return None
    db.commit()
    return UUID(record.response_body["user_id"])


def build_snapshot(db: Session, session: ReviewSession) -> dict:
    issues = db.query(ReviewIssue).filter(ReviewIssue.session_id == session.id).order_by(ReviewIssue.created_at, ReviewIssue.id).all()
    issue_ids = [item.id for item in issues]
    comments = db.query(Comment).filter(Comment.issue_id.in_(issue_ids)).order_by(Comment.created_at, Comment.id).all() if issue_ids else []
    evidence = db.query(Evidence).filter(Evidence.issue_id.in_(issue_ids)).order_by(Evidence.created_at, Evidence.id).all() if issue_ids else []
    tasks = db.query(Task).filter(Task.project_id == session.project_id, Task.issue_id.in_(issue_ids)).order_by(Task.created_at, Task.id).all() if issue_ids else []
    presence_ids = sorted({state["user_id"] for socket in manager._connections.get(str(session.id), set()) if (state := getattr(socket, "scope", {}).get("state"))})
    names = {str(user.id): user.name for user in db.query(User).filter(User.id.in_([UUID(user_id) for user_id in presence_ids])).all()} if presence_ids else {}
    latest = db.query(OutboxEvent).filter(OutboxEvent.aggregate_id == str(session.id)).order_by(OutboxEvent.created_at.desc()).first()
    return {
        "session": {"id": str(session.id), "project_id": str(session.project_id), "status": session.status},
        "issues": [{"id": str(item.id), "title": item.title, "status": item.status, "severity": item.severity, "assignee_id": str(item.assignee_id) if item.assignee_id else None, "version": item.version} for item in issues],
        "comments": [{"id": str(item.id), "issue_id": str(item.issue_id), "author_id": str(item.author_id), "body": item.body} for item in comments],
        "evidence": [{"id": str(item.id), "issue_id": str(item.issue_id), "claim_id": str(item.claim_id), "relation": item.relation, "anchor_status": item.anchor_status} for item in evidence],
        "tasks": [{"id": str(item.id), "issue_id": str(item.issue_id), "status": item.status, "version": item.version} for item in tasks],
        "presence": [{"user_id": user_id, "name": names[user_id]} for user_id in presence_ids], "last_event_id": str(latest.id) if latest else None,
    }


def publish_after_commit(db: Session, session_id: UUID | None, event_type: str, actor_id: UUID | None, payload: dict) -> None:
    """Persist an auditable envelope in the same transaction as the domain write."""
    if session_id is None:
        return
    sequence = db.query(OutboxEvent).filter(OutboxEvent.aggregate_id == str(session_id)).count() + 1
    event_id = secrets.token_hex(16)
    envelope = {
        "event_id": event_id, "type": event_type, "session_id": str(session_id),
        "sequence": sequence, "occurred_at": utcnow().isoformat(),
        "actor_id": str(actor_id) if actor_id else None, "payload": payload,
    }
    db.add(OutboxEvent(event_type=event_type, aggregate_id=str(session_id), payload=envelope))
