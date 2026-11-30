from fastapi.testclient import TestClient


def create_issue(client: TestClient, headers: dict, project_id: str, paper_id: str) -> dict:
    session = client.post(
        f"/v1/projects/{project_id}/review-sessions",
        headers=headers,
        json={"mode": "single_paper", "paper_ids": [paper_id]},
    ).json()
    response = client.post(
        f"/v1/review-sessions/{session['id']}/issues",
        headers=headers,
        json={
            "title": "Verify the claim",
            "description": "The claim needs a stronger source.",
            "issue_type": "insufficient_evidence",
            "severity": "major",
            "resolution_criteria": "A supporting source is attached.",
            "source": "human",
        },
    )
    assert response.status_code == 201
    return response.json()


def test_issue_creates_task_and_status_syncs(
    client: TestClient, auth_headers: dict, project_id: str, paper_id: str
):
    issue = create_issue(client, auth_headers, project_id, paper_id)
    response = client.get(f"/v1/projects/{project_id}/tasks", headers=auth_headers)
    assert response.status_code == 200
    task = next(item for item in response.json()["items"] if item["issue_id"] == issue["id"])

    triaged = client.post(
        f"/v1/issues/{issue['id']}/transitions",
        headers={**auth_headers, "If-Match": str(issue["version"])},
        json={"to_status": "triage"},
    )
    assert triaged.status_code == 200
    assigned = client.post(
        f"/v1/issues/{issue['id']}/transitions",
        headers={**auth_headers, "If-Match": str(triaged.json()["version"])},
        json={"to_status": "assigned", "assignee_id": issue["created_by"]},
    )
    assert assigned.status_code == 200
    claim = client.post(
        f"/v1/projects/{project_id}/claims",
        headers=auth_headers,
        json={"text": "A source supports the claim."},
    ).json()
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
    task = client.get(f"/v1/tasks/{task['id']}", headers=auth_headers).json()

    response = client.patch(
        f"/v1/tasks/{task['id']}",
        headers={**auth_headers, "If-Match": str(task["version"])},
        json={"status": "in_review", "note": "Evidence attached; ready for recheck."},
    )
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "in_review"

    response = client.get(f"/v1/issues/{issue['id']}", headers=auth_headers)
    assert response.json()["status"] == "pending_recheck"


def test_resolving_issue_marks_task_done(
    client: TestClient, auth_headers: dict, project_id: str, paper_id: str
):
    issue = create_issue(client, auth_headers, project_id, paper_id)
    response = client.post(
        f"/v1/issues/{issue['id']}/resolve",
        headers={**auth_headers, "If-Match": str(issue["version"])},
        json={"resolution_summary": "Source verified."},
    )
    assert response.status_code == 200

    response = client.get(f"/v1/projects/{project_id}/tasks", headers=auth_headers)
    task = next(item for item in response.json()["items"] if item["issue_id"] == issue["id"])
    assert task["status"] == "done"
    assert task["completed_at"] is not None


def test_dismissed_issue_projects_to_blocked_and_can_reopen(
    client: TestClient, auth_headers: dict, project_id: str, paper_id: str
):
    issue = create_issue(client, auth_headers, project_id, paper_id)
    dismissed = client.post(
        f"/v1/issues/{issue['id']}/transitions",
        headers={**auth_headers, "If-Match": str(issue["version"])},
        json={"to_status": "dismissed", "note": "Waiting for the missing source."},
    )
    assert dismissed.status_code == 200, dismissed.text
    tasks = client.get(f"/v1/projects/{project_id}/tasks", headers=auth_headers).json()["items"]
    task = next(item for item in tasks if item["issue_id"] == issue["id"])
    assert task["status"] == "blocked"

    reopened = client.patch(
        f"/v1/tasks/{task['id']}",
        headers={**auth_headers, "If-Match": str(task["version"])},
        json={"status": "todo", "note": "The source is now available."},
    )
    assert reopened.status_code == 200, reopened.text
    assert reopened.json()["status"] == "todo"
    assert client.get(f"/v1/issues/{issue['id']}", headers=auth_headers).json()["status"] == "open"
