import asyncio
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID

from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings
from app.models import Job, Paper, ReviewSession
from app.models.types import utcnow

from .jobs import recover_expired_jobs
from .pdf_parser import parse_pdf, persist_extraction
from .report_service import generate_report
from .review_service import run_review

logger = logging.getLogger("prooftrace.jobs")


def handle_parse_paper(job: Job, db: Session) -> dict:
    paper = db.get(Paper, UUID(str(job.payload["paper_id"])))
    if paper is None:
        raise ValueError("Paper no longer exists")
    root = Path(get_settings().storage_dir).resolve()
    path = Path(paper.storage_key) if paper.storage_key else root / "uploads" / paper.file_name
    if not path.is_absolute():
        path = root / path
    paper.parse_status = "parsing"
    db.commit()
    try:
        persist_extraction(db, paper, parse_pdf(path))
        db.commit()
    except Exception as exc:
        db.rollback()
        paper = db.get(Paper, UUID(str(job.payload["paper_id"])))
        paper.parse_status = "failed"
        paper.parse_error = str(exc)
        db.commit()
        raise
    return {"paper_id": str(paper.id), "page_count": paper.page_count, "parse_version": paper.parse_version}


def handle_run_review(job: Job, db: Session) -> dict:
    session_id = UUID(str(job.payload["session_id"]))
    try:
        run_review(session_id, db)
    except Exception as exc:
        db.rollback()
        session = db.get(ReviewSession, session_id)
        if session is not None:
            session.status = "failed"
            session.review_error = str(exc)
            db.commit()
        raise
    session = db.get(ReviewSession, session_id)
    if session is not None:
        session.review_error = None
        if session.status == "failed":
            session.status = "active"
        db.commit()
    return {"session_id": str(session_id)}


def handle_generate_report(job: Job, db: Session) -> dict:
    report_id = UUID(str(job.payload["report_id"]))
    generate_report(report_id, db)
    return {"report_id": str(report_id)}


def default_handlers() -> dict:
    return {"parse_paper": handle_parse_paper, "run_review": handle_run_review, "generate_report": handle_generate_report}


class JobWorker:
    def __init__(self, session_factory: sessionmaker, *, handlers: dict | None = None, max_retries: int | None = None, backoff_base: float | None = None, lease_seconds: int | None = None):
        self.session_factory = session_factory
        self.handlers = handlers or default_handlers()
        settings = get_settings()
        self.max_retries = max_retries if max_retries is not None else settings.job_max_retries
        self.backoff_base = backoff_base if backoff_base is not None else settings.job_backoff_base_seconds
        self.lease_seconds = lease_seconds if lease_seconds is not None else settings.job_lease_seconds
        self._stop = asyncio.Event()

    def claim_job(self) -> Job | None:
        with self.session_factory() as db:
            recover_expired_jobs(db)
            now = datetime.now(timezone.utc)
            job = (
                db.query(Job)
                .filter(Job.status == "queued", Job.next_run_at <= now)
                .order_by(Job.next_run_at, Job.created_at)
                .with_for_update(skip_locked=True)
                .first()
            )
            if job is None:
                return None
            job.status = "running"
            job.attempts += 1
            job.started_at = utcnow()
            job.lease_until = utcnow() + timedelta(seconds=self.lease_seconds)
            db.commit()
            db.refresh(job)
            db.expunge(job)
            return job

    def run_once(self) -> int:
        job = self.claim_job()
        if job is None:
            return 0
        try:
            with self.session_factory() as db:
                result = self.handlers[job.job_type](job, db)
                persisted = db.get(Job, job.id)
                if persisted is not None and persisted.status == "running":
                    persisted.status = "succeeded"
                    persisted.result = result
                    persisted.finished_at = utcnow()
                    persisted.lease_until = None
                    persisted.last_error = None
                    db.commit()
        except Exception as exc:
            logger.exception("Job %s failed", job.id)
            with self.session_factory() as db:
                persisted = db.get(Job, job.id)
                if persisted is not None:
                    persisted.lease_until = None
                    persisted.finished_at = utcnow()
                    persisted.last_error = str(exc)
                    if persisted.attempts <= self.max_retries:
                        persisted.status = "queued"
                        persisted.next_run_at = utcnow() + timedelta(seconds=self.backoff_base * (2 ** (persisted.attempts - 1)))
                    else:
                        persisted.status = "failed"
                    db.commit()
        return 1

    def stop(self) -> None:
        self._stop.set()

    async def run_forever(self) -> None:
        while not self._stop.is_set():
            try:
                await asyncio.to_thread(self.run_once)
            except Exception:
                logger.exception("Worker loop failed")
            try:
                await asyncio.wait_for(self._stop.wait(), timeout=get_settings().job_poll_interval_seconds)
            except asyncio.TimeoutError:
                pass
