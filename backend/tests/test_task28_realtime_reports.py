import csv
import io
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfReader

from app.config import get_settings
from app.models import Evidence, IdempotencyRecord, Report
from app.models.types import utcnow
from app.services.realtime_service import consume_ticket, issue_ticket, validate_origin


def session(client, headers, project, paper):
    response = client.post(f"/v1/projects/{project}/review-sessions", headers=headers, json={"mode": "single_paper", "paper_ids": [paper]})
    assert response.status_code == 202
    return response.json()["id"]


def ticket(client, headers, session_id, origin="http://localhost:3000"):
    response = client.post(f"/v1/review-sessions/{session_id}/ws-ticket", headers={**headers, "Origin": origin})
    assert response.status_code == 200, response.text
    return response.json()["ticket"]


def test_ticket_hash_one_time_expiry_exact_origin(client, auth_headers, project_id, paper_id):
    session_id = session(client, auth_headers, project_id, paper_id)
    token = ticket(client, auth_headers, session_id)
    factory = client.app.state.session_factory
    with factory() as db:
        record = db.query(IdempotencyRecord).filter(IdempotencyRecord.scope == "ws_ticket").one()
        assert record.key != token and len(record.key) == 64
        user_id = record.user_id
        assert consume_ticket(db, token, session_id) == user_id
        assert consume_ticket(db, token, session_id) is None
    assert validate_origin("http://localhost:3000") is True
    assert validate_origin("http://localhost:3000.evil.example") is False
    assert validate_origin(None) is False
    expired = issue_ticket(session_factory=factory, session_id=session_id, user_id=user_id)
    with factory() as db:
        db.query(IdempotencyRecord).filter(IdempotencyRecord.scope == "ws_ticket", IdempotencyRecord.resource_id == expired[:12]).update({"expires_at": utcnow() - timedelta(seconds=1)})
        db.commit()
        assert consume_ticket(db, expired, session_id) is None


def test_ws_ticket_snapshot_envelope_typing_heartbeat_presence(client, auth_headers, project_id, paper_id):
    session_id = session(client, auth_headers, project_id, paper_id)
    token = ticket(client, auth_headers, session_id)
    with client.websocket_connect(f"/v1/ws/review/{session_id}?ticket={token}", headers={"Origin": "http://localhost:3000"}) as ws:
        joined = ws.receive_json()
        assert joined["type"] == "presence.joined"
        assert {"event_id", "sequence", "occurred_at", "actor_id", "payload"} <= joined.keys()
        ws.send_json({"type": "typing.started", "issue_id": "00000000-0000-0000-0000-000000000001"})
        assert ws.receive_json()["type"] == "typing.started"
        heartbeat = ws.receive_json()
        assert heartbeat["type"] == "heartbeat"
        live_snapshot = client.get(f"/v1/review-sessions/{session_id}/snapshot", headers=auth_headers)
        assert live_snapshot.status_code == 200
        assert live_snapshot.json()["presence"] == [{"user_id": joined["actor_id"], "name": "林岚"}]
    snapshot = client.get(f"/v1/review-sessions/{session_id}/snapshot", headers=auth_headers)
    assert snapshot.status_code == 200
    assert {"session", "issues", "comments", "evidence", "tasks", "presence"} <= snapshot.json().keys()
    with pytest.raises(Exception):
        with client.websocket_connect(f"/v1/ws/review/{session_id}?ticket={token}", headers={"Origin": "http://localhost:3000"}):
            pass
    with pytest.raises(Exception):
        with client.websocket_connect(f"/v1/ws/review/{session_id}?ticket={ticket(client, auth_headers, session_id)}", headers={"Origin": "http://evil.example"}):
            pass


def generate(client, headers, project, fmt, session_id=None, drain_jobs=None):
    response = client.post(f"/v1/projects/{project}/reports", headers={**headers, "Idempotency-Key": f"report-{fmt}-{session_id}"}, json={"format": fmt, "session_id": session_id})
    assert response.status_code == 202, response.text
    if drain_jobs:
        drain_jobs()
    return response.json()


def test_scoped_report_history_preview_retry_safe_csv_markdown_cjk_pdf_graph_and_auth(client, auth_headers, project_id, paper_id, drain_jobs):
    first_session = session(client, auth_headers, project_id, paper_id)
    second_session = session(client, auth_headers, project_id, paper_id)
    claim = client.post(f"/v1/projects/{project_id}/claims", headers=auth_headers, json={"text": "中文主张 <script>alert(1)</script>"}).json()
    base = {"paper_id": paper_id, "claim_id": claim["id"], "relation": "supports", "quote": "The result was positive.", "page_number": 1, "extraction_version": 1}
    a = client.post(f"/v1/issues/00000000-0000-0000-0000-000000000099/evidence", headers=auth_headers, json=base)
    assert a.status_code == 404
    # Session A issue and evidence must not leak into Session B's snapshot.
    a_issue = client.post(f"/v1/review-sessions/{first_session}/issues", headers=auth_headers, json={
        "title": "=1+1", "description": "CJK 中文 & <script>alert(1)</script>", "issue_type": "other", "severity": "blocker", "resolution_criteria": "A only",
    }).json()
    client.post(f"/v1/issues/{a_issue['id']}/evidence", headers=auth_headers, json=base)
    report = generate(client, auth_headers, project_id, "markdown", second_session, drain_jobs=drain_jobs)
    snapshot = client.get(f"/v1/reports/{report['id']}/preview", headers=auth_headers).json()
    assert snapshot["issues"] == [] and snapshot["evidence"] == []
    assert report["version"] >= 1 and report["snapshot_hash"]
    second = generate(client, auth_headers, project_id, "csv", second_session, drain_jobs=drain_jobs)
    assert second["version"] > report["version"]
    listing = client.get(f"/v1/projects/{project_id}/reports", headers=auth_headers)
    assert listing.status_code == 200 and len(listing.json()["items"]) == 2
    retried = client.post(f"/v1/reports/{report['id']}/retry", headers=auth_headers)
    assert retried.status_code == 202
    csv_report = generate(client, auth_headers, project_id, "csv", first_session, drain_jobs=drain_jobs)
    downloaded = client.get(f"/v1/reports/{csv_report['id']}/file", headers=auth_headers)
    assert downloaded.status_code == 200 and downloaded.content.startswith(b"\xef\xbb\xbf")
    rows = list(csv.reader(io.StringIO(downloaded.content.decode("utf-8-sig"))))
    assert rows[0][0] == "title" and len(rows[0]) >= 12
    assert "assignee_id" not in rows[0] and "claim_id" not in rows[0] and "session_id" not in rows[0]
    assert rows[1][0].startswith("'") and "其他" in rows[1] and "阻塞" in rows[1]
    markdown_report = generate(client, auth_headers, project_id, "markdown", first_session, drain_jobs=drain_jobs)
    markdown = client.get(f"/v1/reports/{markdown_report['id']}/file", headers=auth_headers).content.decode()
    assert "<script>" not in markdown and "&lt;script&gt;" in markdown
    assert "类型：其他" in markdown and "严重度：阻塞" in markdown and "来源：人工创建" in markdown
    assert a_issue["id"] not in markdown
    pdf_report = generate(client, auth_headers, project_id, "pdf", first_session, drain_jobs=drain_jobs)
    pdf = client.get(f"/v1/reports/{pdf_report['id']}/file", headers=auth_headers)
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF-")
    assert "中文" in "".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(pdf.content)).pages)
    png_report = generate(client, auth_headers, project_id, "graph_png", first_session, drain_jobs=drain_jobs)
    png = client.get(f"/v1/reports/{png_report['id']}/file", headers=auth_headers)
    assert png.status_code == 200 and png.content.startswith(b"\x89PNG\r\n\x1a\n") and len(png.content) > 5000
    assert client.get(f"/v1/reports/{report['id']}/file").status_code == 401
