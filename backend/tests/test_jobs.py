from datetime import timedelta

import pytest
from sqlalchemy.orm import Session

from app.models import Job, OutboxEvent
from app.models.types import utcnow
from app.services.job_worker import JobWorker
from app.services.jobs import create_job, recover_expired_jobs


def test_job_and_outbox_are_atomic_and_idempotent(db_session: Session):
    first = create_job(db_session, "parse_paper", {"paper_id": "one"}, idempotency_key="parse-one")
    second = create_job(db_session, "parse_paper", {"paper_id": "two"}, idempotency_key="parse-one")
    db_session.commit()
    assert first.id == second.id
    assert db_session.query(Job).count() == 1
    assert db_session.query(OutboxEvent).count() == 1


def test_worker_claims_each_job_once(db_session: Session):
    from sqlalchemy.orm import sessionmaker

    create_job(db_session, "parse_paper", {"paper_id": "one"}, idempotency_key="parse-one")
    db_session.commit()
    sessions = sessionmaker(bind=db_session.get_bind())
    seen = []

    def handler(job, db):
        seen.append(job.id)

    worker = JobWorker(sessions, handlers={"parse_paper": handler})
    assert worker.run_once() == 1
    assert worker.run_once() == 0
    assert len(seen) == 1
    assert sessions().query(Job).one().status == "succeeded"


def test_worker_retries_with_bounded_exponential_backoff(db_session: Session):
    from sqlalchemy.orm import sessionmaker

    create_job(db_session, "run_review", {}, idempotency_key="review-one")
    db_session.commit()
    sessions = sessionmaker(bind=db_session.get_bind())
    calls = []

    def handler(job, db):
        calls.append(job.attempts)
        raise RuntimeError("try again")

    worker = JobWorker(sessions, handlers={"run_review": handler}, max_retries=2, backoff_base=0.001)
    assert worker.run_once() == 1
    job = sessions().query(Job).one()
    assert job.status == "queued"
    assert job.attempts == 1
    finished = job.finished_at.replace(tzinfo=None)
    scheduled = job.next_run_at.replace(tzinfo=None)
    assert finished < scheduled < finished + timedelta(seconds=1)
    with sessions() as db:
        db.query(Job).one().next_run_at = utcnow()
        db.commit()
    assert worker.run_once() == 1
    with sessions() as db:
        job = db.query(Job).one()
        job.next_run_at = utcnow()
        db.commit()
    assert worker.run_once() == 1
    assert sessions().query(Job).one().status == "failed"
    assert calls == [1, 2, 3]


def test_expired_lease_is_recovered(db_session: Session):
    create_job(db_session, "generate_report", {}, idempotency_key="report-one")
    job = db_session.query(Job).one()
    job.status = "running"
    job.lease_until = utcnow() - timedelta(seconds=1)
    db_session.commit()
    assert recover_expired_jobs(db_session) == 1
    assert job.status == "queued"
    assert job.lease_until is None


@pytest.mark.parametrize("job_type", ["parse_paper", "run_review", "generate_report"])
def test_required_job_types_have_default_handlers(job_type: str):
    from app.services.job_worker import default_handlers

    assert job_type in default_handlers()
