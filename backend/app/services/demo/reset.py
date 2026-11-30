import fcntl
import hashlib
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import (
    Activity, AuthSession, Claim, Comment, DemoState, DocumentPage, Evidence, IdempotencyRecord,
    IssueTransition, Job, Matrix, MatrixCell, OutboxEvent, Paper, Project, ProjectMember,
    Report, ReviewIssue, ReviewSession, Task, TextBlock, Upload, User, WsTicket,
)
from app.seed import seed_database, stable_id
from app.services.realtime import manager

from .bootstrap import bootstrap_demo, demo_advisory_lock


class ActiveConnectionsError(HTTPException):
    def __init__(self):
        super().__init__(status_code=409, detail={"code": "ACTIVE_CONNECTIONS", "message": "Demo reset blocked by active WebSocket connections", "details": {}, "trace_id": "demo-reset"})


@contextmanager
def process_reset_lock(root: Path):
    root.mkdir(parents=True, exist_ok=True)
    with (root / ".demo-reset.lock").open("a+") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def active_connection_count() -> int:
    return sum(len(connections) for connections in getattr(manager, "_connections", {}).values())


def reset_demo(db: Session, idempotency_key: str, storage_dir: Path | None = None) -> int:
    root = Path(storage_dir or get_settings().storage_dir).resolve()
    with process_reset_lock(root):
        if active_connection_count():
            raise ActiveConnectionsError()
        with demo_advisory_lock(db):
            previous = db.query(IdempotencyRecord).filter(IdempotencyRecord.scope == "demo-reset", IdempotencyRecord.key == idempotency_key).one_or_none()
            if previous is not None:
                return int(previous.response_body.get("generation", 0))
            # Delete the mutable demo graph, retaining only the idempotency receipt.
            for model in (
                Comment, Evidence, IssueTransition, Task, ReviewIssue, ReviewSession, Report,
                TextBlock, DocumentPage, MatrixCell, Matrix, Claim, Paper, Activity, Upload,
                OutboxEvent, Job, WsTicket, AuthSession, ProjectMember, Project, User,
            ):
                db.query(model).delete(synchronize_session=False)
            state = db.query(DemoState).one_or_none()
            if state is None:
                state = DemoState(id=1, generation=0)
                db.add(state)
            state.generation += 1
            state.last_reset_at = datetime.now(timezone.utc)
            state.reset_token_hash = hashlib.sha256(get_settings().demo_reset_token.encode()).hexdigest()
            seed_database(db, commit=False)
            db.add(IdempotencyRecord(
                scope="demo-reset", key=idempotency_key,
                request_hash=hashlib.sha256(idempotency_key.encode()).hexdigest(), response_status=200,
                response_body={"generation": state.generation},
                expires_at=datetime.max.replace(tzinfo=timezone.utc),
            ))
            db.commit()
        bootstrap_demo(db, root)
        return state.generation
