from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfReader
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import DemoState, Project, User
from app.seed import stable_id
from app.services.demo.bootstrap import bootstrap_demo
from app.services.demo.pdf_fixtures import generate_all_fixtures, generate_pdf
from app.services.demo.reset import reset_demo


def test_demo_scheduler_defaults_to_daily_reset():
    from app.config import Settings

    assert Settings(_env_file=None).demo_reset_interval_seconds == 24 * 60 * 60


def test_synthetic_pdfs_have_expected_pages_and_quotes(tmp_path: Path):
    paths = generate_all_fixtures(tmp_path)
    expected = {"paper_a": 18, "paper_b": 16, "paper_c": 14, "paper_d": 12, "paper_e": 22}
    assert set(paths) == set(expected)
    from app.seed import DEFAULT_DATA
    import json

    data = json.loads(DEFAULT_DATA.read_text(encoding="utf-8"))
    for item in data["evidence"]:
        reader = PdfReader(str(paths[item["paper_id"]]))
        assert len(reader.pages) == expected[item["paper_id"]]
        assert item["quote"] in reader.pages[item["page_number"] - 1].extract_text()


def test_fixture_generation_is_deterministic(tmp_path: Path):
    first = generate_pdf(tmp_path / "one.pdf", "Synthetic title", 2, [])
    second = generate_pdf(tmp_path / "two.pdf", "Synthetic title", 2, [])
    assert first.read_bytes() == second.read_bytes()


def test_seed_into_empty_database_respects_foreign_keys(db_session: Session):
    from app.models import Evidence, Paper
    from app.seed import seed_database

    if db_session.get_bind().dialect.name == "sqlite":
        db_session.connection().exec_driver_sql("PRAGMA foreign_keys=ON")
    seed_database(db_session)
    assert db_session.query(Paper).count() == 5
    assert db_session.query(Evidence).count() > 0


def test_reset_is_transactional_and_increments_generation(db_session: Session, tmp_path: Path):
    from app.seed import seed_database

    seed_database(db_session)
    db_session.get(Project, stable_id("project_demo")).name = "User edit"
    db_session.commit()
    generation = reset_demo(db_session, "reset-one", tmp_path)
    assert generation >= 1
    assert db_session.get(Project, stable_id("project_demo")).name != "User edit"
    state = db_session.query(DemoState).one()
    assert state.generation == generation
    assert db_session.query(User).count() == 3


def test_reset_endpoint_requires_independent_token_and_idempotency_key(client: TestClient, tmp_path: Path, monkeypatch):
    monkeypatch.setattr(get_settings(), "storage_dir", str(tmp_path))
    assert client.post("/v1/demo/reset", headers={"Authorization": "Bearer wrong", "Idempotency-Key": "one"}).status_code == 401
    headers = {"Authorization": f"Bearer {get_settings().demo_reset_token}", "Idempotency-Key": "one"}
    first = client.post("/v1/demo/reset", headers=headers)
    assert first.status_code == 200, first.text
    second = client.post("/v1/demo/reset", headers=headers)
    assert second.status_code == 200
    assert first.json()["generation"] == second.json()["generation"]


def test_bootstrap_self_heals_without_overwriting_edits(db_session: Session, tmp_path: Path):
    from app.seed import seed_database

    seed_database(db_session)
    project = db_session.get(Project, stable_id("project_demo"))
    project.name = "Keep my edit"
    db_session.commit()
    bootstrap_demo(db_session, tmp_path)
    bootstrap_demo(db_session, tmp_path)
    assert project.name == "Keep my edit"
    uploads = tmp_path / "uploads"
    assert len(list(uploads.glob("*.pdf"))) == 5
    assert db_session.query(User).count() == 3
    (uploads / next(uploads.glob("*.pdf")).name).unlink()
    bootstrap_demo(db_session, tmp_path)
    assert len(list(uploads.glob("*.pdf"))) == 5
