from fastapi.testclient import TestClient


def create_claim(client: TestClient, headers: dict, project_id: str) -> dict:
    response = client.post(
        f"/v1/projects/{project_id}/claims",
        headers=headers,
        json={"text": "The intervention works.", "claim_type": "review_claim"},
    )
    assert response.status_code == 201
    return response.json()


def test_create_grounded_evidence(
    client: TestClient, auth_headers: dict, project_id: str, paper_id: str
):
    claim = create_claim(client, auth_headers, project_id)
    response = client.post(
        f"/v1/claims/{claim['id']}/evidence",
        headers=auth_headers,
        json={
            "paper_id": paper_id,
            "relation": "supports",
            "quote": "The result was positive.",
            "page_number": 1,
            "extraction_version": 1,
            "confidence": "medium",
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["verified"] is False
    assert body["anchor_status"] == "valid"
    assert body["claim_id"] == claim["id"]


def test_reparse_marks_existing_evidence_for_recheck(
    client: TestClient, auth_headers: dict, project_id: str, paper_id: str
):
    claim = create_claim(client, auth_headers, project_id)
    evidence = client.post(
        f"/v1/claims/{claim['id']}/evidence",
        headers=auth_headers,
        json={
            "paper_id": paper_id,
            "relation": "supports",
            "quote": "The result was positive.",
            "page_number": 1,
            "extraction_version": 1,
        },
    ).json()

    response = client.post(f"/v1/papers/{paper_id}/reparse", headers=auth_headers)
    assert response.status_code == 202

    response = client.get(f"/v1/claims/{claim['id']}/evidence", headers=auth_headers)
    assert response.status_code == 200
    updated = response.json()["items"][0]
    assert updated["id"] == evidence["id"]
    assert updated["anchor_status"] == "needs_recheck"


def test_evidence_rejects_missing_page(
    client: TestClient, auth_headers: dict, project_id: str, paper_id: str
):
    claim = create_claim(client, auth_headers, project_id)
    response = client.post(
        f"/v1/claims/{claim['id']}/evidence",
        headers=auth_headers,
        json={
            "paper_id": paper_id,
            "relation": "supports",
            "quote": "Not on this page",
            "page_number": 99,
            "extraction_version": 1,
        },
    )
    assert response.status_code == 400
    assert response.json()["code"] == "INVALID_ANCHOR"
