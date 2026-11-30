from fastapi.testclient import TestClient


def test_export_markdown_report(client: TestClient, auth_headers: dict, project_id: str, drain_jobs):
    response = client.post(
        f"/v1/projects/{project_id}/reports",
        headers=auth_headers,
        json={"format": "markdown"},
    )
    assert response.status_code == 202
    report_id = response.json()["id"]
    drain_jobs()

    response = client.get(f"/v1/reports/{report_id}", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["status"] == "ready"

    response = client.get(f"/v1/reports/{report_id}/download", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["url"].startswith("/v1/reports/")


def test_export_pdf_report(client: TestClient, auth_headers: dict, project_id: str, drain_jobs):
    response = client.post(
        f"/v1/projects/{project_id}/reports",
        headers=auth_headers,
        json={"format": "pdf"},
    )
    assert response.status_code == 202
    report_id = response.json()["id"]
    drain_jobs()

    response = client.get(f"/v1/reports/{report_id}", headers=auth_headers)
    assert response.json()["status"] == "ready"

    download = client.get(f"/v1/reports/{report_id}/download", headers=auth_headers).json()
    file_response = client.get(download["url"], headers=auth_headers)
    assert file_response.status_code == 200
    assert file_response.content.startswith(b"%PDF-")
    assert client.get(download["url"]).status_code == 401
