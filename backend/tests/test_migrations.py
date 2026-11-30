import os
import sqlite3
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlencode
from uuid import uuid4

import pytest
from sqlalchemy import create_engine

BACKEND = Path(__file__).resolve().parents[1]


def alembic(database_url: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=BACKEND,
        env={**os.environ, "DATABASE_URL": database_url},
        capture_output=True,
        text=True,
        timeout=60,
    )


def test_empty_database_upgrade_creates_hardening_schema(tmp_path: Path):
    database = tmp_path / "fresh.db"
    result = alembic(f"sqlite:///{database}", "upgrade", "head")
    assert result.returncode == 0, result.stderr
    with sqlite3.connect(database) as connection:
        tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert {
            "auth_sessions", "ws_tickets", "uploads", "jobs", "outbox_events", "activities",
            "issue_transitions", "idempotency_records", "document_pages", "demo_state",
        } <= tables
        evidence_columns = {row[1] for row in connection.execute("PRAGMA table_info(evidence)")}
        review_columns = {row[1] for row in connection.execute("PRAGMA table_info(review_sessions)")}
        report_columns = {row[1] for row in connection.execute("PRAGMA table_info(reports)")}
        task_indexes = list(connection.execute("PRAGMA index_list(tasks)"))
        block_indexes = list(connection.execute("PRAGMA index_list(text_blocks)"))
    assert {"verified_at", "version"} <= evidence_columns
    assert "review_error" in review_columns
    assert {"version", "filter_snapshot", "snapshot_hash", "supersedes_id"} <= report_columns
    assert sum(1 for row in task_indexes if row[2] and row[3] == "u") == 1
    assert any(any(row[2] == "block_index" for row in connection.execute(f"PRAGMA index_info('{index[1]}')")) for index in block_indexes)


def test_upgrade_from_0001_and_downgrade(tmp_path: Path):
    database = tmp_path / "upgrade.db"
    first = alembic(f"sqlite:///{database}", "upgrade", "53433a6d75e8")
    assert first.returncode == 0, first.stderr
    second = alembic(f"sqlite:///{database}", "upgrade", "head")
    assert second.returncode == 0, second.stderr
    down = alembic(f"sqlite:///{database}", "downgrade", "53433a6d75e8")
    assert down.returncode == 0, down.stderr
    with sqlite3.connect(database) as connection:
        tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert "jobs" not in tables
    assert "evidence" in tables


@pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="requires PostgreSQL")
def test_alembic_accepts_bare_postgresql_url():
    database_url = os.environ["TEST_DATABASE_URL"]
    schema = f"migration_{uuid4().hex}"
    admin_engine = create_engine(database_url)
    with admin_engine.begin() as connection:
        connection.exec_driver_sql(f'CREATE SCHEMA "{schema}"')
    try:
        bare_url = database_url.replace("postgresql+psycopg://", "postgresql://", 1)
        separator = "&" if "?" in bare_url else "?"
        bare_url += separator + urlencode({"options": f"-csearch_path={schema}"})
        result = alembic(bare_url, "upgrade", "head")
        assert result.returncode == 0, result.stderr
    finally:
        with admin_engine.begin() as connection:
            connection.exec_driver_sql(f'DROP SCHEMA "{schema}" CASCADE')
        admin_engine.dispose()
