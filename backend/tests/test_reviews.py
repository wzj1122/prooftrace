from fastapi.testclient import TestClient


def create_review_session(
    client: TestClient, headers: dict, project_id: str, paper_id: str, claim_id: str | None = None
) -> dict:
    payload = {
        "title": "Review",
        "mode": "single_paper",
        "paper_ids": [paper_id],
    }
    if claim_id:
        payload["claim_ids"] = [claim_id]
    response = client.post(
        f"/v1/projects/{project_id}/review-sessions",
        headers=headers,
        json=payload,
    )
    assert response.status_code == 202
    return response.json()


def test_deterministic_review_creates_insufficient_issue(
    client: TestClient, auth_headers: dict, project_id: str, paper_id: str, drain_jobs
):
    claim = client.post(
        f"/v1/projects/{project_id}/claims",
        headers=auth_headers,
        json={"text": "The intervention works.", "claim_type": "review_claim"},
    ).json()
    session = create_review_session(client, auth_headers, project_id, paper_id, claim["id"])
    drain_jobs()
    assert session["status"] == "active"
    assert session["completed_at"] is None

    response = client.get(f"/v1/review-sessions/{session['id']}/issues", headers=auth_headers)
    assert response.status_code == 200
    issues = response.json()["items"]
    assert any(issue["issue_type"] == "insufficient_evidence" for issue in issues)
    assert all(issue["source"] == "ai" for issue in issues)


def test_create_issue_and_resolve(
    client: TestClient, auth_headers: dict, project_id: str, paper_id: str
):
    session = create_review_session(client, auth_headers, project_id, paper_id)
    response = client.post(
        f"/v1/review-sessions/{session['id']}/issues",
        headers=auth_headers,
        json={
            "title": "Claim is overstated",
            "description": "Evidence is mixed.",
            "issue_type": "overstated_claim",
            "severity": "blocker",
            "resolution_criteria": "The claim is qualified.",
            "source": "human",
        },
    )
    assert response.status_code == 201
    issue = response.json()

    response = client.post(
        f"/v1/issues/{issue['id']}/resolve",
        headers={**auth_headers, "If-Match": str(issue["version"])},
        json={"resolution_summary": "Qualified in the revised draft."},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "resolved"


def test_issue_comments_round_trip(
    client: TestClient, auth_headers: dict, project_id: str, paper_id: str
):
    session = create_review_session(client, auth_headers, project_id, paper_id)
    issue = client.post(
        f"/v1/review-sessions/{session['id']}/issues",
        headers=auth_headers,
        json={
            "title": "Check citation",
            "description": "The citation may not support the sentence.",
            "issue_type": "citation_mismatch",
            "severity": "major",
            "resolution_criteria": "Citation replaced with a supporting source.",
            "source": "human",
        },
    ).json()

    response = client.post(
        f"/v1/issues/{issue['id']}/comments",
        headers=auth_headers,
        json={"body": "Please verify page 2."},
    )
    assert response.status_code == 201

    response = client.get(f"/v1/issues/{issue['id']}/comments", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["items"][0]["body"] == "Please verify page 2."
