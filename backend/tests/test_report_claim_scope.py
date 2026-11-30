from fastapi.testclient import TestClient


def add_claim_evidence(client: TestClient, headers: dict, project_id: str, paper_id: str, text: str):
    claim = client.post(
        f"/v1/projects/{project_id}/claims",
        headers=headers,
        json={"text": text},
    ).json()
    evidence = client.post(
        f"/v1/claims/{claim['id']}/evidence",
        headers=headers,
        json={
            "paper_id": paper_id,
            "relation": "supports",
            "quote": "The result was positive.",
            "page_number": 1,
            "extraction_version": 1,
        },
    )
    assert evidence.status_code == 201, evidence.text
    return claim, evidence.json()


def test_graph_report_is_scoped_to_the_selected_claim(client: TestClient, auth_headers: dict, project_id: str, paper_id: str):
    first, first_evidence = add_claim_evidence(client, auth_headers, project_id, paper_id, "First claim")
    add_claim_evidence(client, auth_headers, project_id, paper_id, "Second claim")
    response = client.post(
        f"/v1/projects/{project_id}/reports",
        headers=auth_headers,
        json={"format": "graph_png", "claim_id": first["id"], "include_resolved": True},
    )
    assert response.status_code == 202, response.text
    report_id = response.json()["id"]
    snapshot = client.get(f"/v1/reports/{report_id}/preview", headers=auth_headers).json()
    assert [claim["id"] for claim in snapshot["claims"]] == [first["id"]]
    assert [item["id"] for item in snapshot["evidence"]] == [first_evidence["id"]]
    detail = client.get(f"/v1/reports/{report_id}", headers=auth_headers).json()
    assert detail["filter_snapshot"]["claim_id"] == first["id"]


def test_graph_report_rejects_a_claim_from_another_project(client: TestClient, auth_headers: dict, project_id: str, paper_id: str):
    other = client.post(
        "/v1/projects",
        headers=auth_headers,
        json={"name": "Other project", "research_question": "Separate scope"},
    ).json()
    foreign_claim = client.post(
        f"/v1/projects/{other['id']}/claims",
        headers=auth_headers,
        json={"text": "Foreign claim"},
    ).json()
    response = client.post(
        f"/v1/projects/{project_id}/reports",
        headers=auth_headers,
        json={"format": "graph_png", "claim_id": foreign_claim["id"]},
    )
    assert response.status_code == 400
    assert response.json()["code"] == "INVALID_CLAIM"
