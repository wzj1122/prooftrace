from fastapi.testclient import TestClient


ORIGIN = "http://localhost:3000"


def ws_ticket(client: TestClient, headers: dict, session_id: str) -> str:
    response = client.post(
        f"/v1/review-sessions/{session_id}/ws-ticket",
        headers={**headers, "Origin": ORIGIN},
    )
    assert response.status_code == 200
    return response.json()["ticket"]


def receive_event(websocket, event_type: str) -> dict:
    for _ in range(20):
        event = websocket.receive_json()
        if event["type"] == event_type:
            return event
    raise AssertionError(f"Did not receive {event_type}")


def test_websocket_presence(client: TestClient, auth_headers: dict, project_id: str, paper_id: str):
    session = client.post(
        f"/v1/projects/{project_id}/review-sessions",
        headers=auth_headers,
        json={"mode": "single_paper", "paper_ids": [paper_id]},
    ).json()
    token = ws_ticket(client, auth_headers, session['id'])

    with client.websocket_connect(f"/v1/ws/review/{session['id']}?ticket={token}", headers={"Origin": ORIGIN}) as websocket:
        event = websocket.receive_json()
        assert event["type"] == "presence.joined"
        assert event["session_id"] == session["id"]


def test_websocket_receives_issue_created(client: TestClient, auth_headers: dict, project_id: str, paper_id: str):
    session = client.post(
        f"/v1/projects/{project_id}/review-sessions",
        headers=auth_headers,
        json={"mode": "single_paper", "paper_ids": [paper_id]},
    ).json()
    token = ws_ticket(client, auth_headers, session['id'])

    with client.websocket_connect(f"/v1/ws/review/{session['id']}?ticket={token}", headers={"Origin": ORIGIN}) as websocket:
        assert websocket.receive_json()["type"] == "presence.joined"
        response = client.post(
            f"/v1/review-sessions/{session['id']}/issues",
            headers=auth_headers,
            json={
                "title": "Realtime issue",
                "description": "Created while connected.",
                "issue_type": "other",
                "severity": "minor",
                "resolution_criteria": "Reviewed by the team.",
                "source": "human",
            },
        )
        assert response.status_code == 201
        event = websocket.receive_json()
        assert event["type"] == "issue.created"
        assert event["payload"]["issue_id"] == response.json()["id"]


def test_websocket_receives_issue_comment_and_task_updates(client: TestClient, auth_headers: dict, project_id: str, paper_id: str):
    session = client.post(
        f"/v1/projects/{project_id}/review-sessions",
        headers=auth_headers,
        json={"mode": "single_paper", "paper_ids": [paper_id]},
    ).json()
    token = ws_ticket(client, auth_headers, session['id'])

    with client.websocket_connect(f"/v1/ws/review/{session['id']}?ticket={token}", headers={"Origin": ORIGIN}) as websocket:
        assert websocket.receive_json()["type"] == "presence.joined"
        issue = client.post(
            f"/v1/review-sessions/{session['id']}/issues",
            headers=auth_headers,
            json={
                "title": "Realtime workflow",
                "description": "Created while connected.",
                "issue_type": "other",
                "severity": "minor",
                "resolution_criteria": "Reviewed by the team.",
                "source": "human",
            },
        ).json()
        assert websocket.receive_json()["type"] == "issue.created"

        updated = client.patch(
            f"/v1/issues/{issue['id']}",
            headers={**auth_headers, "If-Match": str(issue["version"])},
            json={"status": "triage"},
        )
        assert updated.status_code == 200
        assert websocket.receive_json()["type"] == "issue.updated"

        comment = client.post(
            f"/v1/issues/{issue['id']}/comments",
            headers=auth_headers,
            json={"body": "Checking this now."},
        )
        assert comment.status_code == 201
        event = websocket.receive_json()
        assert event["type"] == "issue.comment_added"
        assert event["payload"]["comment_id"] == comment.json()["id"]

        task = client.get(f"/v1/projects/{project_id}/tasks", headers=auth_headers).json()["items"][0]
        response = client.patch(
            f"/v1/tasks/{task['id']}",
            headers={**auth_headers, "If-Match": str(task["version"])},
            json={"priority": "high"},
        )
        assert response.status_code == 200
        event = websocket.receive_json()
        assert event["type"] == "task.updated"
        assert event["payload"]["task_id"] == task["id"]


def test_websocket_receives_evidence_added(client: TestClient, auth_headers: dict, project_id: str, paper_id: str):
    claim = client.post(
        f"/v1/projects/{project_id}/claims",
        headers=auth_headers,
        json={"text": "The intervention improves retention."},
    ).json()
    session = client.post(
        f"/v1/projects/{project_id}/review-sessions",
        headers=auth_headers,
        json={"mode": "single_paper", "paper_ids": [paper_id], "claim_ids": [claim["id"]]},
    ).json()
    token = ws_ticket(client, auth_headers, session['id'])

    with client.websocket_connect(f"/v1/ws/review/{session['id']}?ticket={token}", headers={"Origin": ORIGIN}) as websocket:
        websocket.receive_json()
        issue = client.post(
            f"/v1/review-sessions/{session['id']}/issues",
            headers=auth_headers,
            json={
                "title": "Evidence required",
                "description": "Attach source evidence.",
                "issue_type": "insufficient_evidence",
                "severity": "major",
                "resolution_criteria": "Evidence reviewed.",
                "source": "human",
            },
        ).json()
        websocket.receive_json()
        response = client.post(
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
        assert response.status_code == 201
        event = websocket.receive_json()
        assert event["type"] == "evidence.added"
        assert event["payload"]["evidence_id"] == response.json()["id"]


def test_websocket_receives_claim_evidence_added(client: TestClient, auth_headers: dict, project_id: str, paper_id: str, db_session):
    claim = client.post(
        f"/v1/projects/{project_id}/claims",
        headers=auth_headers,
        json={"text": "The intervention improves retention."},
    ).json()
    session = client.post(
        f"/v1/projects/{project_id}/review-sessions",
        headers=auth_headers,
        json={"mode": "single_paper", "paper_ids": [paper_id], "claim_ids": [claim["id"]]},
    ).json()
    token = ws_ticket(client, auth_headers, session['id'])

    with client.websocket_connect(f"/v1/ws/review/{session['id']}?ticket={token}", headers={"Origin": ORIGIN}) as websocket:
        websocket.receive_json()
        response = client.post(
            f"/v1/claims/{claim['id']}/evidence",
            headers=auth_headers,
            json={
                "paper_id": paper_id,
                "relation": "supports",
                "quote": "The result was positive.",
                "page_number": 1,
                "extraction_version": 1,
            },
        )
        assert response.status_code == 201
        from app.models import OutboxEvent
        assert db_session.query(OutboxEvent).filter(OutboxEvent.event_type == "evidence.added").count() == 1
        event = receive_event(websocket, "evidence.added")
        assert event["payload"]["evidence_id"] == response.json()["id"]


def test_websocket_rejects_invalid_token(client: TestClient, project_id: str, paper_id: str, auth_headers: dict):
    session = client.post(
        f"/v1/projects/{project_id}/review-sessions",
        headers=auth_headers,
        json={"mode": "single_paper", "paper_ids": [paper_id]},
    ).json()
    try:
        with client.websocket_connect(f"/v1/ws/review/{session['id']}?ticket=invalid", headers={"Origin": ORIGIN}):
            pass
    except Exception as exc:
        assert exc.__class__.__name__ == "WebSocketDisconnect"
    else:
        raise AssertionError("Invalid token should be rejected")
