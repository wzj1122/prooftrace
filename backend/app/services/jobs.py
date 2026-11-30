from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy.orm import Session

from app.models import Job, OutboxEvent
from app.models.types import utcnow


def create_job(
    db: Session,
    job_type: str,
    payload: dict,
    *,
    project_id: UUID | None = None,
    created_by: UUID | None = None,
    idempotency_key: str | None = None,
    max_retries: int | None = None,
) -> Job:
    if job_type not in {"parse_paper", "run_review", "generate_report"}:
        raise ValueError("Unsupported job type")
    if idempotency_key:
        existing = db.query(Job).filter(Job.idempotency_key == idempotency_key).one_or_none()
        if existing is not None:
            return existing
    job = Job(
        job_type=job_type,
        payload=payload,
        project_id=project_id,
        created_by=created_by,
        idempotency_key=idempotency_key,
        max_retries=max_retries if max_retries is not None else 3,
        status="queued",
    )
    db.add(job)
    db.flush()
    db.add(OutboxEvent(job_id=job.id, event_type=f"job.{job_type}.queued", aggregate_id=str(job.id), payload={"job_type": job_type}))
    db.flush()
    return job


def recover_expired_jobs(db: Session) -> int:
    now = datetime.now(timezone.utc)
    jobs = db.query(Job).filter(Job.status == "running", Job.lease_until.is_not(None), Job.lease_until < now).all()
    for job in jobs:
        job.status = "queued"
        job.lease_until = None
        job.next_run_at = utcnow()
    db.commit()
    return len(jobs)
