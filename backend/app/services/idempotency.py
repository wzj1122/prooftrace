import hashlib
import json
from datetime import timedelta

from fastapi.encoders import jsonable_encoder
from sqlalchemy.orm import Session

from app.dependencies import api_error
from app.models import IdempotencyRecord
from app.models.types import utcnow


def request_hash(payload: dict) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode()).hexdigest()


def replay(db: Session, scope: str, key: str | None, payload: dict) -> tuple[int, dict] | None:
    if not key:
        return None
    record = db.query(IdempotencyRecord).filter(IdempotencyRecord.scope == scope, IdempotencyRecord.key == key).one_or_none()
    if record is None:
        return None
    if record.request_hash != request_hash(payload):
        raise api_error(409, "IDEMPOTENCY_CONFLICT", "Idempotency key was already used for another request")
    return record.response_status, record.response_body


def remember(db: Session, scope: str, key: str | None, payload: dict, user_id, status: int, body, resource_id: str | None = None) -> None:
    if not key:
        return
    db.flush()
    db.add(IdempotencyRecord(
        scope=scope, key=key, user_id=user_id, request_hash=request_hash(payload),
        response_status=status, response_body=jsonable_encoder(body), resource_id=resource_id,
        expires_at=utcnow() + timedelta(hours=24),
    ))
