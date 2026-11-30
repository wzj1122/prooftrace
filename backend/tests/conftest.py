from collections.abc import Generator
import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import create_app
from app.models import Job
from app.models.types import utcnow
from app.services.job_worker import JobWorker


def drain_jobs_impl(session_factory, *, force_retries: bool = True) -> int:
    """Run durable jobs in tests where the request worker is disabled."""
    worker = JobWorker(session_factory)
    processed = 0
    while worker.run_once():
        processed += 1
        if force_retries:
            with session_factory() as db:
                for job in db.query(Job).filter(Job.status == "queued").all():
                    job.next_run_at = utcnow()
                db.commit()
        if processed > 100:
            raise AssertionError("durable jobs did not settle")
    return processed


@pytest.fixture
def db_session() -> Generator[Session, None, None]:
    database_url = os.environ.get("TEST_DATABASE_URL")
    if database_url:
        schema = f"test_{uuid4().hex}"
        admin_engine = create_engine(database_url)
        with admin_engine.begin() as connection:
            connection.exec_driver_sql(f'CREATE SCHEMA "{schema}"')
        admin_engine.dispose()
        engine = create_engine(database_url, connect_args={"options": f"-csearch_path={schema}"})
        Base.metadata.create_all(engine)
        TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    else:
        engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
        Base.metadata.create_all(engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture
def client(db_session: Session, monkeypatch):
    from app.config import get_settings
    from app.services.auth_service import ensure_fixed_members

    ensure_fixed_members(db_session)
    monkeypatch.setattr(get_settings(), "job_worker_enabled", False)
    monkeypatch.setattr(get_settings(), "demo_mode", False)
    app = create_app()
    app.state.session_factory = sessionmaker(bind=db_session.get_bind(), autoflush=False, autocommit=False)

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def auth_headers(client) -> dict[str, str]:
    response = client.post(
        "/v1/auth/demo-login",
        json={"member_id": "user_lin"},
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
def project_id(client: TestClient, auth_headers: dict[str, str]) -> str:
    response = client.post(
        "/v1/projects",
        headers=auth_headers,
        json={"name": "Demo Project", "research_question": "Does the evidence support the claim?"},
    )
    assert response.status_code == 201
    return response.json()["id"]


@pytest.fixture
def pdf_bytes() -> bytes:
    from io import BytesIO

    from reportlab.pdfgen import canvas

    buffer = BytesIO()
    pdf = canvas.Canvas(buffer)
    pdf.drawString(72, 720, "The result was positive.")
    pdf.save()
    return buffer.getvalue()


@pytest.fixture
def drain_jobs(client):
    return lambda: drain_jobs_impl(client.app.state.session_factory)


@pytest.fixture
def paper_id(client: TestClient, auth_headers: dict[str, str], project_id: str, pdf_bytes: bytes, drain_jobs) -> str:
    created = client.post(
        f"/v1/projects/{project_id}/papers",
        headers=auth_headers,
        json={"file_name": "paper.pdf", "content_type": "application/pdf", "size_bytes": len(pdf_bytes)},
    ).json()
    upload_url = created["upload"]["url"]
    client.put(upload_url, headers={**auth_headers, "Content-Type": "application/pdf"}, content=pdf_bytes)
    client.post(f"{upload_url}/complete", headers=auth_headers)
    drain_jobs()
    return created["paper"]["id"]
