from io import BytesIO
from pathlib import Path

import pdfplumber
import pytest
from fastapi.testclient import TestClient
from reportlab.pdfgen import canvas

from app.models import Job, Upload
from app.services.evidence_anchor import compute_anchor
from app.services.pdf_parser import TextExtractionError, parse_pdf


def multi_page_pdf() -> bytes:
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=(612, 792))
    for page in range(2):
        pdf.setFont("Helvetica", 12)
        pdf.drawString(72, 720, f"Page {page + 1} first block")
        pdf.drawString(72, 680, "Second independent block with exact evidence.")
        pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def blank_pdf() -> bytes:
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer)
    pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def upload(client, headers, project_id, data, *, name="multi.pdf", key=None, drain_jobs=None):
    request_headers = dict(headers)
    if key:
        request_headers["Idempotency-Key"] = key
    response = client.post(
        f"/v1/projects/{project_id}/papers", headers=request_headers,
        json={"file_name": name, "content_type": "application/pdf", "size_bytes": len(data)},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    put = client.put(body["upload"]["url"], headers={**headers, "Content-Type": "application/pdf"}, content=data)
    assert put.status_code == 202, put.text
    done = client.post(f"{body['upload']['url']}/complete", headers=request_headers)
    assert done.status_code == 202, done.text
    if drain_jobs:
        drain_jobs()
    return body["paper"]["id"]


def test_real_pdfplumber_multiblock_dimensions_and_no_text(tmp_path):
    path = tmp_path / "multi.pdf"
    path.write_bytes(multi_page_pdf())
    pages = parse_pdf(path)
    assert len(pages) == 2
    assert pages[0].bbox == {"x": 0, "y": 0, "width": 612, "height": 792}
    assert len(pages[0].blocks) == 2
    assert "first block" in pages[0].blocks[0].text
    assert pages[0].blocks[1].bbox["x"] >= 70
    empty = tmp_path / "empty.pdf"
    empty.write_bytes(blank_pdf())
    with pytest.raises(TextExtractionError, match="TEXT_EXTRACTION_FAILED"):
        parse_pdf(empty)


def test_streaming_upload_checksum_idempotency_durable_job_and_ranges(client, auth_headers, project_id, drain_jobs):
    data = multi_page_pdf()
    paper_id = upload(client, auth_headers, project_id, data, key="same-upload", drain_jobs=drain_jobs)
    paper = client.get(f"/v1/papers/{paper_id}", headers=auth_headers).json()
    assert paper["page_count"] == 2
    blocks = client.get(f"/v1/papers/{paper_id}/pages/1", headers=auth_headers).json()["blocks"]
    assert len(blocks) == 2
    upload_record = client.app.state.session_factory().query(Upload).filter(Upload.paper_id == paper_id).one()
    assert len(upload_record.sha256) == 64
    assert upload_record.actual_size == len(data)
    assert client.app.state.session_factory().query(Job).filter(Job.job_type == "parse_paper").count() == 1
    again = client.post(
        f"/v1/projects/{project_id}/papers", headers={**auth_headers, "Idempotency-Key": "same-upload"},
        json={"file_name": "multi.pdf", "content_type": "application/pdf", "size_bytes": len(data)},
    )
    assert again.status_code == 201
    assert again.json()["paper"]["id"] == paper_id
    full = client.get(f"/v1/papers/{paper_id}/content", headers=auth_headers)
    assert full.status_code == 200 and full.content == data
    assert full.headers["accept-ranges"] == "bytes"
    partial = client.get(f"/v1/papers/{paper_id}/content", headers={**auth_headers, "Range": "bytes=0-9"})
    assert partial.status_code == 206 and partial.content == data[:10]
    assert partial.headers["content-range"] == f"bytes 0-9/{len(data)}"
    suffix = client.get(f"/v1/papers/{paper_id}/content", headers={**auth_headers, "Range": "bytes=-5"})
    assert suffix.status_code == 206 and suffix.content == data[-5:]
    stale = client.get(f"/v1/papers/{paper_id}/content", headers={**auth_headers, "Range": "bytes=0-9", "If-Range": '"wrong"'})
    assert stale.status_code == 200 and stale.content == data
    search = client.get(f"/v1/papers/{paper_id}/search", headers=auth_headers, params={"q": "exact evidence"})
    assert search.status_code == 200
    assert search.json()["items"][0]["page_number"] == 1
    assert search.json()["items"][0]["bbox"]["width"] > 0


def test_no_text_pdf_fails_explicitly(client, auth_headers, project_id, drain_jobs):
    data = blank_pdf()
    response = client.post(f"/v1/projects/{project_id}/papers", headers=auth_headers, json={"file_name": "blank.pdf", "content_type": "application/pdf", "size_bytes": len(data)})
    body = response.json()
    client.put(body["upload"]["url"], headers={**auth_headers, "Content-Type": "application/pdf"}, content=data)
    response = client.post(f"{body['upload']['url']}/complete", headers=auth_headers)
    assert response.status_code == 202
    drain_jobs()
    response = client.get(f"/v1/papers/{body['paper']['id']}", headers=auth_headers)
    assert response.json()["parse_status"] == "failed"
    assert "TEXT_EXTRACTION_FAILED" in response.json()["parse_error"]


def test_server_anchor_rejects_forgery_and_marks_reparse_stale(client, auth_headers, project_id, drain_jobs):
    paper_id = upload(client, auth_headers, project_id, multi_page_pdf(), drain_jobs=drain_jobs)
    claim = client.post(f"/v1/projects/{project_id}/claims", headers=auth_headers, json={"text": "Exact evidence matters."}).json()
    payload = {"paper_id": paper_id, "relation": "supports", "quote": "Second independent block with exact evidence.", "page_number": 1, "extraction_version": 1}
    created = client.post(f"/v1/claims/{claim['id']}/evidence", headers=auth_headers, json=payload)
    assert created.status_code == 201, created.text
    evidence = created.json()
    assert evidence["verified"] is False and evidence["anchor_status"] == "valid"
    assert evidence["bbox"]["width"] > 100
    forged = client.post(f"/v1/claims/{claim['id']}/evidence", headers=auth_headers, json={**payload, "quote": "This sentence was fabricated."})
    assert forged.status_code == 400 and forged.json()["code"] == "INVALID_ANCHOR"
    invalid_bbox = client.post(f"/v1/claims/{claim['id']}/evidence", headers=auth_headers, json={**payload, "bbox": {"x": 500, "y": 500, "width": 1000, "height": 20}})
    assert invalid_bbox.status_code == 400 and invalid_bbox.json()["code"] == "INVALID_BBOX"
    assert client.post(f"/v1/papers/{paper_id}/reparse", headers=auth_headers).status_code == 202
    drain_jobs()
    evidence = client.get(f"/v1/claims/{claim['id']}/evidence", headers=auth_headers).json()["items"][0]
    assert evidence["anchor_status"] == "needs_recheck"
    assert evidence["needs_recheck"] is True and evidence["verified"] is False
    reparsed = client.get(f"/v1/papers/{paper_id}", headers=auth_headers).json()
    assert reparsed["parse_version"] == 2 and reparsed["parse_status"] == "ready"
    blocks = client.get(f"/v1/papers/{paper_id}/pages/1", headers=auth_headers).json()["blocks"]
    assert len(blocks) == 2
