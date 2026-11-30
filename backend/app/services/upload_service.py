import hashlib
import json
import os
import tempfile
from datetime import timedelta
from pathlib import Path
from uuid import UUID

from fastapi import Request
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.config import get_settings
from app.dependencies import api_error
from app.models import Paper, Upload
from app.models.types import utcnow

from .jobs import create_job
from .storage import LocalStorage

MAX_PDF_BYTES = 50 * 1024 * 1024


def _request_hash(payload: dict) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()


def create_upload(db: Session, project_id: UUID, user_id: UUID, payload, idempotency_key: str | None) -> tuple[Paper, Upload]:
    from app.models import IdempotencyRecord

    request_payload = payload.model_dump(mode="json")
    scope = f"paper-upload:{user_id}:{project_id}"
    if idempotency_key:
        existing = db.query(IdempotencyRecord).filter(IdempotencyRecord.scope == scope, IdempotencyRecord.key == idempotency_key).one_or_none()
        if existing:
            if existing.request_hash != _request_hash(request_payload):
                raise api_error(409, "IDEMPOTENCY_CONFLICT", "Idempotency key was already used for another request")
            paper = db.get(Paper, UUID(existing.resource_id))
            upload = db.query(Upload).filter(Upload.paper_id == paper.id).one()
            return paper, upload
    paper = Paper(
        project_id=project_id, title=Path(payload.file_name).stem, file_name=payload.file_name,
        content_type="application/pdf", size_bytes=payload.size_bytes, parse_status="queued",
    )
    db.add(paper)
    db.flush()
    upload = Upload(
        id=paper.id, paper_id=paper.id, project_id=project_id, file_name=payload.file_name,
        content_type="application/pdf", declared_size=payload.size_bytes,
        expires_at=utcnow() + timedelta(hours=1),
    )
    db.add(upload)
    if idempotency_key:
        db.add(IdempotencyRecord(
            scope=scope, key=idempotency_key, user_id=user_id, request_hash=_request_hash(request_payload),
            response_status=201, response_body={"paper_id": str(paper.id)}, resource_id=str(paper.id),
            expires_at=utcnow() + timedelta(hours=24),
        ))
    db.commit()
    db.refresh(paper)
    db.refresh(upload)
    return paper, upload


async def receive_upload(db: Session, upload: Upload, request: Request) -> Paper:
    if upload.status == "completed":
        return upload.paper
    root = LocalStorage().root
    root.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(prefix=f".{upload.id}-", suffix=".part", dir=root)
    digest = hashlib.sha256()
    size = 0
    magic = b""
    try:
        with os.fdopen(descriptor, "wb") as output:
            async for chunk in request.stream():
                size += len(chunk)
                if size > MAX_PDF_BYTES or size > upload.declared_size:
                    raise api_error(400, "INVALID_FILE_SIZE", "Upload exceeds the declared or maximum PDF size")
                if size <= 5:
                    magic += chunk[:5]
                else:
                    magic += chunk[:max(0, 5 - len(magic))]
                digest.update(chunk)
                output.write(chunk)
        if size != upload.declared_size:
            raise api_error(400, "INVALID_FILE_SIZE", "Uploaded size does not match the declared size")
        if not magic.startswith(b"%PDF-"):
            raise api_error(400, "INVALID_PDF", "File does not have a valid PDF signature")
        destination = root / "uploads" / f"{upload.id}.pdf"
        destination.parent.mkdir(parents=True, exist_ok=True)
        os.replace(temporary_name, destination)
        upload.status = "completed"
        upload.actual_size = size
        upload.sha256 = digest.hexdigest()
        upload.storage_key = str(destination.relative_to(root))
        upload.completed_at = utcnow()
        paper = db.get(Paper, upload.paper_id)
        paper.storage_key = upload.storage_key
        paper.size_bytes = size
        db.commit()
        return paper
    except Exception:
        db.rollback()
        Path(temporary_name).unlink(missing_ok=True)
        raise


def complete_upload(db: Session, upload: Upload, user_id: UUID) -> Paper:
    if upload.status != "completed":
        raise api_error(400, "UPLOAD_INCOMPLETE", "Upload the PDF before completing the upload")
    paper = db.get(Paper, upload.paper_id)
    if paper.parse_status in {"parsing", "ready"}:
        return paper
    job = create_job(db, "parse_paper", {"paper_id": str(paper.id), "upload_id": str(upload.id)}, project_id=paper.project_id, created_by=user_id, idempotency_key=f"parse-paper:{upload.id}")
    paper.parse_status = "queued"
    db.commit()
    db.refresh(paper)
    return paper
