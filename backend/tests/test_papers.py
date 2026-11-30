from io import BytesIO

from fastapi.testclient import TestClient
from reportlab.pdfgen import canvas


def make_pdf(text: str = "The result was positive.") -> bytes:
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer)
    pdf.drawString(72, 720, text)
    pdf.save()
    return buffer.getvalue()


def test_upload_and_parse_pdf(
    client: TestClient, auth_headers: dict, project_id: str, pdf_bytes: bytes, drain_jobs
):
    response = client.post(
        f"/v1/projects/{project_id}/papers",
        headers=auth_headers,
        json={
            "file_name": "paper.pdf",
            "content_type": "application/pdf",
            "size_bytes": len(pdf_bytes),
        },
    )
    assert response.status_code == 201
    body = response.json()
    paper_id = body["paper"]["id"]
    upload_url = body["upload"]["url"]

    response = client.put(
        upload_url,
        headers={**auth_headers, "Content-Type": "application/pdf"},
        content=pdf_bytes,
    )
    assert response.status_code == 202

    response = client.post(f"{upload_url}/complete", headers=auth_headers)
    assert response.status_code == 202
    drain_jobs()

    response = client.get(f"/v1/papers/{paper_id}", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["parse_status"] == "ready"
    assert response.json()["page_count"] == 1

    response = client.get(f"/v1/papers/{paper_id}/pages/1", headers=auth_headers)
    assert response.status_code == 200
    assert "The result was positive" in response.json()["blocks"][0]["text"]


def test_upload_rejects_invalid_pdf(
    client: TestClient, auth_headers: dict, project_id: str
):
    response = client.post(
        f"/v1/projects/{project_id}/papers",
        headers=auth_headers,
        json={
            "file_name": "fake.pdf",
            "content_type": "application/pdf",
            "size_bytes": 4,
        },
    )
    upload_url = response.json()["upload"]["url"]

    response = client.put(
        upload_url,
        headers={**auth_headers, "Content-Type": "application/pdf"},
        content=b"fake",
    )
    assert response.status_code == 400
    assert response.json()["code"] == "INVALID_PDF"
