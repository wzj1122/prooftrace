import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from app.config import get_settings
from app.models import Evidence, IdempotencyRecord, IssueTransition, Job, ReviewIssue, ReviewSession


def make_review(client, headers, project, paper, *, key=None, claim=None):
    payload = {"mode": "single_paper", "paper_ids": [paper]}
    if claim:
        payload["claim_ids"] = [claim]
    request_headers = dict(headers)
    if key:
        request_headers["Idempotency-Key"] = key
    return client.post(f"/v1/projects/{project}/review-sessions", headers=request_headers, json=payload)


def make_issue(client, headers, session):
    response = client.post(f"/v1/review-sessions/{session}/issues", headers=headers, json={
        "title": "Verify the claim", "description": "The source needs review.",
        "issue_type": "other", "severity": "major", "resolution_criteria": "Source checked.",
    })
    assert response.status_code == 201, response.text
    return response.json()


def evidence_payload(paper, claim=None):
    return {
        "paper_id": paper, "claim_id": claim, "relation": "supports",
        "quote": "The result was positive.", "page_number": 1, "extraction_version": 1,
    }


def test_upload_is_queued_until_worker_runs_and_replay_does_not_duplicate(client, auth_headers, project_id, pdf_bytes):
    created = client.post(f"/v1/projects/{project_id}/papers", headers=auth_headers, json={
        "file_name": "queued.pdf", "content_type": "application/pdf", "size_bytes": len(pdf_bytes),
    }).json()
    url = created["upload"]["url"]
    client.put(url, headers={**auth_headers, "Content-Type": "application/pdf"}, content=pdf_bytes)
    queued = client.post(f"{url}/complete", headers=auth_headers)
    assert queued.status_code == 202
    assert queued.json()["parse_status"] == "queued"
    with client.app.state.session_factory() as db:
        assert db.query(Job).filter(Job.job_type == "parse_paper").count() == 1
    replayed = client.post(f"{url}/complete", headers=auth_headers)
    assert replayed.json()["parse_status"] == "queued"
    with client.app.state.session_factory() as db:
        assert db.query(Job).filter(Job.job_type == "parse_paper").count() == 1


def test_review_and_report_requests_only_enqueue_jobs(client, auth_headers, project_id, paper_id, drain_jobs):
    claim = client.post(f"/v1/projects/{project_id}/claims", headers=auth_headers, json={"text": "Needs evidence"}).json()
    response = make_review(client, auth_headers, project_id, paper_id, claim=claim["id"])
    assert response.status_code == 202
    session_id = response.json()["id"]
    assert client.get(f"/v1/review-sessions/{session_id}/issues", headers=auth_headers).json()["items"] == []
    drain_jobs()
    assert client.get(f"/v1/review-sessions/{session_id}/issues", headers=auth_headers).json()["items"]

    report = client.post(f"/v1/projects/{project_id}/reports", headers=auth_headers, json={"format": "markdown"})
    assert report.status_code == 202
    assert report.json()["status"] == "queued"
    assert client.get(f"/v1/reports/{report.json()['id']}/file", headers=auth_headers).status_code == 409
    drain_jobs()
    assert client.get(f"/v1/reports/{report.json()['id']}", headers=auth_headers).json()["status"] == "ready"


def test_idempotent_review_comments_evidence_and_transitions_replay_without_side_effects(client, auth_headers, project_id, paper_id):
    key_headers = {**auth_headers, "Idempotency-Key": "create-review"}
    first = make_review(client, auth_headers, project_id, paper_id, key="create-review")
    replay = make_review(client, auth_headers, project_id, paper_id, key="create-review")
    assert first.status_code == replay.status_code == 202
    assert first.json()["id"] == replay.json()["id"]
    conflict = make_review(client, auth_headers, project_id, paper_id, key="create-review", claim=str(paper_id))
    assert conflict.status_code == 409 and conflict.json()["code"] == "IDEMPOTENCY_CONFLICT"
    with client.app.state.session_factory() as db:
        assert db.query(ReviewSession).count() == 1
        assert db.query(Job).filter(Job.job_type == "run_review").count() == 1

    session_id = first.json()["id"]
    issue = make_issue(client, auth_headers, session_id)
    comment_headers = {**auth_headers, "Idempotency-Key": "comment-once"}
    comment = client.post(f"/v1/issues/{issue['id']}/comments", headers=comment_headers, json={"body": "Same comment"})
    comment_replay = client.post(f"/v1/issues/{issue['id']}/comments", headers=comment_headers, json={"body": "Same comment"})
    assert comment.status_code == comment_replay.status_code == 201
    assert comment.json()["id"] == comment_replay.json()["id"]
    assert len(client.get(f"/v1/issues/{issue['id']}/comments", headers=auth_headers).json()["items"]) == 1
    comment_conflict = client.post(f"/v1/issues/{issue['id']}/comments", headers=comment_headers, json={"body": "Different"})
    assert comment_conflict.status_code == 409 and comment_conflict.json()["code"] == "IDEMPOTENCY_CONFLICT"

    claim = client.post(f"/v1/projects/{project_id}/claims", headers=auth_headers, json={"text": "Grounded claim"}).json()
    evidence_headers = {**auth_headers, "Idempotency-Key": "evidence-once"}
    payload = evidence_payload(paper_id, claim["id"])
    added = client.post(f"/v1/issues/{issue['id']}/evidence", headers=evidence_headers, json=payload)
    added_replay = client.post(f"/v1/issues/{issue['id']}/evidence", headers=evidence_headers, json=payload)
    assert added.status_code == added_replay.status_code == 201
    assert added.json()["id"] == added_replay.json()["id"]
    evidence_conflict = client.post(f"/v1/issues/{issue['id']}/evidence", headers=evidence_headers, json={**payload, "relation": "qualifies"})
    assert evidence_conflict.status_code == 409 and evidence_conflict.json()["code"] == "IDEMPOTENCY_CONFLICT"
    assert len(client.get(f"/v1/claims/{claim['id']}/evidence", headers=auth_headers).json()["items"]) == 1
    current = client.get(f"/v1/issues/{issue['id']}", headers=auth_headers).json()
    assert current["version"] == issue["version"] + 1

    transition_headers = {**auth_headers, "Idempotency-Key": "transition-once", "If-Match": str(current["version"])}
    transition_payload = {"to_status": "resolved", "note": "Evidence checked", "reviewer_id": issue["created_by"]}
    transitioned = client.post(f"/v1/issues/{issue['id']}/transitions", headers=transition_headers, json=transition_payload)
    transition_replay = client.post(f"/v1/issues/{issue['id']}/transitions", headers=transition_headers, json=transition_payload)
    assert transitioned.status_code == transition_replay.status_code == 200
    assert transitioned.json()["id"] == transition_replay.json()["id"]
    assert transitioned.json()["version"] == transition_replay.json()["version"]
    transition_conflict = client.post(f"/v1/issues/{issue['id']}/transitions", headers=transition_headers, json={**transition_payload, "note": "Different"})
    assert transition_conflict.status_code == 409 and transition_conflict.json()["code"] == "IDEMPOTENCY_CONFLICT"
    history = client.get(f"/v1/issues/{issue['id']}/transitions", headers=auth_headers).json()["items"]
    assert len(history) == 1
    with client.app.state.session_factory() as db:
        assert db.query(IssueTransition).count() == 1
        assert db.query(IdempotencyRecord).count() == 4


def test_idempotency_scope_separates_resources(client, auth_headers, project_id, paper_id):
    session = make_review(client, auth_headers, project_id, paper_id).json()
    first = make_issue(client, auth_headers, session["id"])
    second = make_issue(client, auth_headers, session["id"])
    headers = {**auth_headers, "Idempotency-Key": "shared-key"}
    first_comment = client.post(f"/v1/issues/{first['id']}/comments", headers=headers, json={"body": "Same request"})
    second_comment = client.post(f"/v1/issues/{second['id']}/comments", headers=headers, json={"body": "Same request"})
    assert first_comment.status_code == second_comment.status_code == 201
    assert first_comment.json()["id"] != second_comment.json()["id"]


def test_evidence_versions_if_match_and_stale_presentation(client, auth_headers, project_id, paper_id):
    claim = client.post(f"/v1/projects/{project_id}/claims", headers=auth_headers, json={"text": "Versioned evidence"}).json()
    payload = evidence_payload(paper_id, claim["id"])
    created = client.post(f"/v1/claims/{claim['id']}/evidence", headers=auth_headers, json=payload)
    assert created.status_code == 201
    evidence = created.json()
    assert evidence["version"] == 1
    assert evidence["needs_recheck"] is False and evidence["stale"] is False
    missing_match = client.patch(f"/v1/evidence/{evidence['id']}", headers=auth_headers, json={"relation": "qualifies"})
    assert missing_match.status_code == 422
    stale_match = client.patch(f"/v1/evidence/{evidence['id']}", headers={**auth_headers, "If-Match": "2"}, json={"relation": "qualifies"})
    assert stale_match.status_code == 409 and stale_match.json()["code"] == "VERSION_CONFLICT"
    updated = client.patch(f"/v1/evidence/{evidence['id']}", headers={**auth_headers, "If-Match": "1"}, json={"relation": "qualifies"})
    assert updated.status_code == 200 and updated.json()["version"] == 2
    assert client.delete(f"/v1/evidence/{evidence['id']}", headers=auth_headers).status_code == 422
    assert client.delete(f"/v1/evidence/{evidence['id']}", headers={**auth_headers, "If-Match": "1"}).status_code == 409
    assert client.delete(f"/v1/evidence/{evidence['id']}", headers={**auth_headers, "If-Match": "2"}).status_code == 204


def test_report_retry_idempotency_replays_original_queued_result(client, auth_headers, project_id):
    report = client.post(f"/v1/projects/{project_id}/reports", headers=auth_headers, json={"format": "markdown"}).json()
    headers = {**auth_headers, "Idempotency-Key": "retry-once"}
    first = client.post(f"/v1/reports/{report['id']}/retry", headers=headers)
    replay = client.post(f"/v1/reports/{report['id']}/retry", headers=headers)
    assert first.status_code == replay.status_code == 202
    assert first.json() == replay.json()
    assert first.json()["status"] == "queued"
    with client.app.state.session_factory() as db:
        assert db.query(Job).filter(Job.job_type == "generate_report").count() == 1
        assert db.query(IdempotencyRecord).filter(IdempotencyRecord.resource_id == report["id"]).count() == 1


@pytest.fixture
def fake_llm():
    state = {"status": 200, "body": None, "requests": []}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            state["requests"].append(json.loads(self.rfile.read(length)))
            data = json.dumps(state["body"]).encode()
            self.send_response(state["status"])
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        state["url"] = f"http://127.0.0.1:{server.server_port}/v1"
        yield state
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def llm_response(content):
    return {"choices": [{"message": {"content": json.dumps(content)}}]}


def configure_llm(monkeypatch, fake_llm):
    monkeypatch.setattr(get_settings(), "llm_api_key", "test-key")
    monkeypatch.setattr(get_settings(), "llm_base_url", fake_llm["url"])
    monkeypatch.setattr(get_settings(), "llm_model", "fake-model")


def test_llm_mode_sanitizes_issues_and_never_resolves_or_assigns(client, auth_headers, project_id, paper_id, drain_jobs, monkeypatch, fake_llm):
    claim = client.post(f"/v1/projects/{project_id}/claims", headers=auth_headers, json={"text": "LLM claim"}).json()
    fake_llm["body"] = llm_response({"issues": [{
        "claim_id": claim["id"], "issue_type": "citation_mismatch", "severity": "major",
        "title": "Check citation", "description": "The quote needs checking.",
        "suggested_action": "Compare the source.", "resolution_criteria": "Citation verified.",
        "status": "resolved", "assignee_id": claim["created_by"], "source": "human",
    }]})
    configure_llm(monkeypatch, fake_llm)
    session = make_review(client, auth_headers, project_id, paper_id, claim=claim["id"]).json()
    drain_jobs()
    issues = client.get(f"/v1/review-sessions/{session['id']}/issues", headers=auth_headers).json()["items"]
    assert len(issues) == 1
    assert issues[0]["source"] == "ai" and issues[0]["status"] == "open"
    assert issues[0]["assignee_id"] is None
    tasks = client.get(f"/v1/projects/{project_id}/tasks", headers=auth_headers).json()["items"]
    assert any(task["issue_id"] == issues[0]["id"] for task in tasks)
    assert fake_llm["requests"][0]["model"] == "fake-model"


@pytest.mark.parametrize("status,body", [
    (401, {"error": "bad key"}),
    (200, {"choices": [{"message": {"content": "not json"}}]}),
    (200, {"choices": [{"message": {"content": "{}"}}]}),
])
def test_llm_failures_are_explicit_on_session_and_job(client, auth_headers, project_id, paper_id, drain_jobs, monkeypatch, fake_llm, status, body):
    claim = client.post(f"/v1/projects/{project_id}/claims", headers=auth_headers, json={"text": "Failure claim"}).json()
    fake_llm.update(status=status, body=body)
    configure_llm(monkeypatch, fake_llm)
    session = make_review(client, auth_headers, project_id, paper_id, claim=claim["id"]).json()
    drain_jobs()
    with client.app.state.session_factory() as db:
        persisted = db.get(ReviewSession, session["id"])
        job = db.query(Job).filter(Job.job_type == "run_review").one()
        assert persisted.status == "failed"
        assert persisted.review_error
        assert job.status == "failed" and job.last_error
    assert client.get(f"/v1/review-sessions/{session['id']}/issues", headers=auth_headers).json()["items"] == []


@pytest.mark.parametrize(("setting", "value"), [
    ("llm_api_key", "   "),
    ("llm_model", ""),
    ("llm_base_url", "not-a-url"),
    ("llm_base_url", "http://127.0.0.1:1/v1"),
])
def test_llm_configuration_and_network_failures_never_fall_back(client, auth_headers, project_id, paper_id, drain_jobs, monkeypatch, setting, value):
    claim = client.post(f"/v1/projects/{project_id}/claims", headers=auth_headers, json={"text": "Failure claim"}).json()
    monkeypatch.setattr(get_settings(), "llm_api_key", "test-key")
    monkeypatch.setattr(get_settings(), "llm_base_url", "http://127.0.0.1:1/v1")
    monkeypatch.setattr(get_settings(), setting, value)
    session = make_review(client, auth_headers, project_id, paper_id, claim=claim["id"]).json()
    drain_jobs()
    with client.app.state.session_factory() as db:
        persisted = db.get(ReviewSession, session["id"])
        assert persisted.status == "failed" and "LLM_REVIEW_FAILED" in persisted.review_error
    assert client.get(f"/v1/review-sessions/{session['id']}/issues", headers=auth_headers).json()["items"] == []


@pytest.mark.parametrize(("source", "expected"), [
    ("postgres://user:pass@host/db", "postgresql+psycopg://user:pass@host/db"),
    ("postgresql://user:pass@host/db", "postgresql+psycopg://user:pass@host/db"),
    ("postgresql+psycopg2://user:pass@host/db", "postgresql+psycopg2://user:pass@host/db"),
    ("postgresql+psycopg://user:pass@host/db", "postgresql+psycopg://user:pass@host/db"),
    ("sqlite:///./test.db", "sqlite:///./test.db"),
])
def test_database_url_normalization(source, expected):
    from app.database import normalize_database_url

    assert normalize_database_url(source) == expected


def test_review_completion_rejects_unassigned_major_and_pending_recheck(client, auth_headers, project_id, paper_id):
    session = make_review(client, auth_headers, project_id, paper_id).json()
    major = make_issue(client, auth_headers, session["id"])
    response = client.post(f"/v1/review-sessions/{session['id']}/complete", headers=auth_headers)
    assert response.status_code == 409 and response.json()["code"] == "UNASSIGNED_MAJOR"
    with client.app.state.session_factory() as db:
        db.get(ReviewIssue, major["id"]).status = "pending_recheck"
        db.get(ReviewIssue, major["id"]).assignee_id = major["created_by"]
        db.commit()
    response = client.post(f"/v1/review-sessions/{session['id']}/complete", headers=auth_headers)
    assert response.status_code == 409 and response.json()["code"] == "PENDING_RECHECK"


def test_review_completion_rejects_plan_blockers_only(client, auth_headers, project_id, paper_id):
    session = make_review(client, auth_headers, project_id, paper_id).json()
    blocker = make_issue(client, auth_headers, session["id"])
    with client.app.state.session_factory() as db:
        issue = db.get(ReviewIssue, blocker["id"])
        issue.severity = "blocker"
        db.commit()
    response = client.post(f"/v1/review-sessions/{session['id']}/complete", headers=auth_headers)
    assert response.status_code == 409 and response.json()["code"] == "UNRESOLVED_BLOCKERS"
    major = make_issue(client, auth_headers, session["id"])
    with client.app.state.session_factory() as db:
        db.get(ReviewIssue, blocker["id"]).status = "resolved"
        db.get(ReviewIssue, major["id"]).status = "assigned"
        db.get(ReviewIssue, major["id"]).assignee_id = major["created_by"]
        db.commit()
    response = client.post(f"/v1/review-sessions/{session['id']}/complete", headers=auth_headers)
    assert response.status_code == 200
