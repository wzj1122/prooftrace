from datetime import datetime, timezone

from fastapi.testclient import TestClient
from sqlalchemy import update

from app.models import MatrixCell, ReviewIssue, Task


def issue(client, headers, project, paper):
    session = client.post(f"/v1/projects/{project}/review-sessions", headers=headers, json={"mode": "single_paper", "paper_ids": [paper]}).json()
    response = client.post(f"/v1/review-sessions/{session['id']}/issues", headers=headers, json={
        "title": "Needs authoritative resolution", "description": "A real workflow issue.",
        "issue_type": "other", "severity": "blocker", "resolution_criteria": "Reviewed and documented.",
    })
    assert response.status_code == 201, response.text
    return session, response.json()


def test_matrix_patch_order_null_and_atomic_conflict(client, auth_headers, project_id, paper_id):
    matrix = client.post(f"/v1/projects/{project_id}/matrices", headers=auth_headers, json={"name": "Matrix", "paper_ids": [paper_id], "rows": []}).json()
    assert matrix["rows"] == [] and matrix["cells"] == []
    response = client.patch(f"/v1/matrices/{matrix['id']}", headers={**auth_headers, "If-Match": "1"}, json={
        "name": "Renamed", "rows": [{"key": "b", "label": "B"}, {"key": "a", "label": "A"}],
    })
    assert response.status_code == 200, response.text
    assert [row["key"] for row in response.json()["rows"]] == ["b", "a"]
    assert len(response.json()["cells"]) == 2
    response = client.patch(f"/v1/matrices/{matrix['id']}", headers={**auth_headers, "If-Match": "2"}, json={"rows": None})
    assert response.status_code == 200 and response.json()["rows"] == []
    cell_matrix = client.post(f"/v1/projects/{project_id}/matrices", headers=auth_headers, json={"name": "Atomic", "paper_ids": [paper_id]}).json()
    cell = cell_matrix["cells"][0]
    factory = client.app.state.session_factory
    with factory() as db:
        db.execute(update(MatrixCell).where(MatrixCell.id == cell["id"]).values(version=2))
        db.commit()
    conflict = client.patch(f"/v1/matrices/{cell_matrix['id']}/cells/{cell['id']}", headers={**auth_headers, "If-Match": "1"}, json={"value": "lose"})
    assert conflict.status_code == 409 and conflict.json()["code"] == "VERSION_CONFLICT"


def test_authoritative_transitions_notes_reviewer_history_and_task_projection(client, auth_headers, project_id, paper_id):
    session, opened = issue(client, auth_headers, project_id, paper_id)
    url = f"/v1/issues/{opened['id']}/transitions"
    missing = client.post(url, headers={**auth_headers, "If-Match": str(opened["version"])}, json={"to_status": "resolved", "note": ""})
    assert missing.status_code == 400
    current = client.post(url, headers={**auth_headers, "If-Match": str(opened["version"])}, json={"to_status": "resolved", "note": "Checked source and revised claim.", "reviewer_id": opened["created_by"]})
    assert current.status_code == 200, current.text
    assert current.json()["status"] == "resolved"
    history = client.get(f"/v1/issues/{opened['id']}/transitions", headers=auth_headers)
    assert history.status_code == 200 and history.json()["items"][0]["note"].startswith("Checked")
    tasks = client.get(f"/v1/projects/{project_id}/tasks", headers=auth_headers).json()["items"]
    task = next(item for item in tasks if item["issue_id"] == opened["id"])
    assert task["status"] == "done" and task["completed_at"]
    no_note = client.patch(f"/v1/tasks/{task['id']}", headers={**auth_headers, "If-Match": str(task["version"])}, json={"status": "in_progress"})
    assert no_note.status_code == 409
    assert client.get(f"/v1/issues/{opened['id']}", headers=auth_headers).json()["resolution_summary"] == "Checked source and revised claim."


def test_task_done_never_auto_resolves_and_atomic_versions(client, auth_headers, project_id, paper_id):
    _, opened = issue(client, auth_headers, project_id, paper_id)
    task = client.get(f"/v1/projects/{project_id}/tasks", headers=auth_headers).json()["items"][0]
    response = client.patch(f"/v1/tasks/{task['id']}", headers={**auth_headers, "If-Match": str(task["version"])}, json={"status": "done"})
    assert response.status_code == 400
    assert client.get(f"/v1/issues/{opened['id']}", headers=auth_headers).json()["status"] == "open"
    factory = client.app.state.session_factory
    with factory() as db:
        db.execute(update(ReviewIssue).where(ReviewIssue.id == opened["id"]).values(version=2))
        db.commit()
    conflict = client.post(f"/v1/issues/{opened['id']}/transitions", headers={**auth_headers, "If-Match": "1"}, json={"to_status": "triage"})
    assert conflict.status_code == 409 and conflict.json()["code"] == "VERSION_CONFLICT"


def test_adding_first_evidence_projects_assigned_issue_to_evidence_added(client, auth_headers, project_id, paper_id):
    _, opened = issue(client, auth_headers, project_id, paper_id)
    triaged = client.post(
        f"/v1/issues/{opened['id']}/transitions",
        headers={**auth_headers, "If-Match": str(opened["version"])},
        json={"to_status": "triage"},
    )
    assert triaged.status_code == 200, triaged.text
    assigned = client.post(
        f"/v1/issues/{opened['id']}/transitions",
        headers={**auth_headers, "If-Match": str(triaged.json()["version"])},
        json={"to_status": "assigned", "assignee_id": opened["created_by"]},
    )
    assert assigned.status_code == 200, assigned.text
    claim = client.post(f"/v1/projects/{project_id}/claims", headers=auth_headers, json={"text": "Evidence supports this claim"}).json()
    added = client.post(f"/v1/issues/{opened['id']}/evidence", headers=auth_headers, json={
        "paper_id": paper_id, "claim_id": claim["id"], "relation": "supports", "quote": "The result was positive.",
        "page_number": 1, "extraction_version": 1,
    })
    assert added.status_code == 201, added.text
    projected = client.get(f"/v1/issues/{opened['id']}", headers=auth_headers).json()
    assert projected["status"] == "evidence_added"
    assert added.json()["id"] in projected["evidence_ids"]


def test_project_claims_activity_graph_pagination_and_isolation(client, auth_headers, project_id, paper_id):
    claims = [client.post(f"/v1/projects/{project_id}/claims", headers=auth_headers, json={"text": f"Claim {index}"}).json() for index in range(3)]
    evidence = client.post(f"/v1/claims/{claims[0]['id']}/evidence", headers=auth_headers, json={
        "paper_id": paper_id, "relation": "supports", "quote": "The result was positive.", "page_number": 1, "extraction_version": 1,
    }).json()
    page = client.get(f"/v1/projects/{project_id}/claims", headers=auth_headers, params={"limit": 2})
    assert page.status_code == 200 and len(page.json()["items"]) == 2 and page.json()["next_cursor"]
    graph = client.get(f"/v1/projects/{project_id}/graph", headers=auth_headers, params={"claim_id": claims[0]["id"]})
    assert graph.status_code == 200, graph.text
    assert {node["type"] for node in graph.json()["nodes"]} == {"claim", "evidence", "paper"}
    assert len(graph.json()["nodes"]) == 3
    activity = client.get(f"/v1/projects/{project_id}/activity", headers=auth_headers, params={"limit": 1})
    assert activity.status_code == 200 and len(activity.json()["items"]) == 1


def test_reviewer_permissions_comments_edit_delete_and_finish(client, auth_headers, project_id, paper_id):
    reviewer = client.post("/v1/auth/demo-login", json={"member_id": "user_zhou"}).json()["access_token"]
    headers = {"Authorization": f"Bearer {reviewer}"}
    member = client.post(f"/v1/projects/{project_id}/members", headers=auth_headers, json={"member_id": "user_zhou", "role": "reviewer"})
    assert member.status_code in {200, 201}
    forbidden = client.post(f"/v1/projects/{project_id}/claims", headers=headers, json={"text": "Viewer action"})
    assert forbidden.status_code == 403
    session = client.post(f"/v1/projects/{project_id}/review-sessions", headers=auth_headers, json={"mode": "single_paper", "paper_ids": [paper_id]}).json()
    opened = client.post(f"/v1/review-sessions/{session['id']}/issues", headers=headers, json={
        "title": "Reviewer issue", "description": "A real workflow issue.", "issue_type": "other", "severity": "blocker", "resolution_criteria": "Reviewed.",
    }).json()
    comment = client.post(f"/v1/issues/{opened['id']}/comments", headers=headers, json={"body": "Reviewer comment"}).json()
    edited = client.patch(f"/v1/issues/{opened['id']}/comments/{comment['id']}", headers=headers, json={"body": "Edited"})
    assert edited.status_code == 200 and edited.json()["body"] == "Edited"
    assert client.delete(f"/v1/issues/{opened['id']}/comments/{comment['id']}", headers=headers).status_code == 204
    finished = client.post(f"/v1/review-sessions/{session['id']}/complete", headers=headers)
    assert finished.status_code == 409
