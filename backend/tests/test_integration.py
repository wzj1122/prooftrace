import os
import sqlite3
import subprocess
import sys
from pathlib import Path

from fastapi.testclient import TestClient


BACKEND = Path(__file__).resolve().parents[1]


def test_complete_review_workflow(client: TestClient, auth_headers: dict, pdf_bytes: bytes, drain_jobs):
    project = client.post(
        "/v1/projects",
        headers=auth_headers,
        json={"name": "Integration", "research_question": "Is the claim supported?"},
    ).json()
    upload = client.post(
        f"/v1/projects/{project['id']}/papers",
        headers=auth_headers,
        json={"file_name": "integration.pdf", "content_type": "application/pdf", "size_bytes": len(pdf_bytes)},
    ).json()
    upload_url = upload["upload"]["url"]
    paper_id = upload["paper"]["id"]
    assert client.put(
        upload_url,
        headers={**auth_headers, "Content-Type": "application/pdf"},
        content=pdf_bytes,
    ).status_code == 202
    assert client.post(f"{upload_url}/complete", headers=auth_headers).status_code == 202
    drain_jobs()
    claim = client.post(
        f"/v1/projects/{project['id']}/claims",
        headers=auth_headers,
        json={"text": "The intervention works.", "claim_type": "review_claim"},
    ).json()
    session = client.post(
        f"/v1/projects/{project['id']}/review-sessions",
        headers=auth_headers,
        json={"mode": "single_paper", "paper_ids": [paper_id], "claim_ids": [claim["id"]]},
    ).json()
    drain_jobs()
    issues = client.get(f"/v1/review-sessions/{session['id']}/issues", headers=auth_headers).json()["items"]
    assert any(issue["issue_type"] == "insufficient_evidence" for issue in issues)

    issue = issues[0]
    comment = client.post(
        f"/v1/issues/{issue['id']}/comments",
        headers=auth_headers,
        json={"body": "Please add direct source evidence."},
    )
    assert comment.status_code == 201
    evidence = client.post(
        f"/v1/issues/{issue['id']}/evidence",
        headers=auth_headers,
        json={
            "paper_id": paper_id,
            "claim_id": claim["id"],
            "relation": "supports",
            "quote": "The result was positive.",
            "page_number": 1,
            "extraction_version": 1,
        },
    )
    assert evidence.status_code == 201
    resolved = client.post(
        f"/v1/issues/{issue['id']}/resolve",
        headers={**auth_headers, "If-Match": str(issue["version"] + 1)},
        json={"resolution_summary": "Evidence reviewed and the issue addressed."},
    )
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "resolved"

    tasks = client.get(f"/v1/projects/{project['id']}/tasks", headers=auth_headers).json()["items"]
    assert tasks[0]["status"] == "done"
    report = client.post(
        f"/v1/projects/{project['id']}/reports",
        headers=auth_headers,
        json={"format": "markdown", "include_resolved": True},
    )
    assert report.status_code == 202
    drain_jobs()
    assert client.get(f"/v1/reports/{report.json()['id']}", headers=auth_headers).json()["status"] == "ready"


def _run(command: list[str], database_url: str) -> subprocess.CompletedProcess:
    env = {**os.environ, "DATABASE_URL": database_url}
    return subprocess.run(command, cwd=BACKEND, env=env, capture_output=True, text=True, timeout=60)


def test_alembic_upgrade_and_idempotent_seed(tmp_path: Path):
    database_url = f"sqlite:///{tmp_path / 'migration.db'}"
    upgraded = _run([sys.executable, "-m", "alembic", "upgrade", "head"], database_url)
    assert upgraded.returncode == 0, upgraded.stderr

    with sqlite3.connect(tmp_path / "migration.db") as connection:
        tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"users", "projects", "papers", "claims", "evidence", "review_issues", "tasks", "reports"} <= tables

    seeded = _run([sys.executable, "-m", "app.seed"], database_url)
    assert seeded.returncode == 0, seeded.stderr
    seeded_again = _run([sys.executable, "-m", "app.seed"], database_url)
    assert seeded_again.returncode == 0, seeded_again.stderr

    with sqlite3.connect(tmp_path / "migration.db") as connection:
        assert connection.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 3
        assert connection.execute("SELECT COUNT(*) FROM papers").fetchone()[0] == 5
        assert connection.execute("SELECT COUNT(*) FROM matrix_cells").fetchone()[0] == 25
        assert connection.execute("SELECT COUNT(*) FROM evidence").fetchone()[0] == 13
        assert connection.execute("SELECT COUNT(*) FROM review_issues").fetchone()[0] == 4
        assert connection.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 4
