import csv
import io
from uuid import UUID

from app.models import ReviewIssue


def generate(client, headers, project, fmt, session_id=None, drain_jobs=None):
    response = client.post(
        f"/v1/projects/{project}/reports",
        headers={**headers, "Idempotency-Key": f"content-{fmt}-{session_id}"},
        json={"format": fmt, "session_id": session_id},
    )
    assert response.status_code == 202, response.text
    if drain_jobs:
        drain_jobs()
    return response.json()


def download(client, headers, report_id):
    response = client.get(f"/v1/reports/{report_id}/file", headers=headers)
    assert response.status_code == 200
    return response.content


def test_report_content_localized_with_claim_linked_evidence(client, auth_headers, project_id, paper_id, drain_jobs):
    member = client.post(
        f"/v1/projects/{project_id}/members",
        headers=auth_headers,
        json={"member_id": "user_zhou", "role": "editor"},
    )
    assert member.status_code == 201
    assignee = member.json()

    claim = client.post(
        f"/v1/projects/{project_id}/claims",
        headers=auth_headers,
        json={"text": "数字工具能够稳定提升学习效果。"},
    ).json()
    session = client.post(
        f"/v1/projects/{project_id}/review-sessions",
        headers=auth_headers,
        json={"mode": "single_paper", "paper_ids": [paper_id], "claim_ids": [claim["id"]]},
    )
    assert session.status_code == 202
    session_id = session.json()["id"]

    issue = client.post(
        f"/v1/review-sessions/{session_id}/issues",
        headers=auth_headers,
        json={
            "title": "综述结论过强",
            "description": "综述忽略了相反证据。",
            "issue_type": "overstated_claim",
            "severity": "blocker",
            "source": "ai",
            "assignee_id": assignee["user_id"],
            "due_at": "2026-11-30T18:00:00Z",
            "resolution_criteria": "综述补充限定条件。",
        },
    )
    assert issue.status_code == 201, issue.text
    issue = issue.json()
    # Demo/seed issues carry claim_id (API-created issues currently link
    # evidence directly); emulate the claim-linked shape described in the bug.
    with client.app.state.session_factory() as db:
        db.get(ReviewIssue, UUID(issue["id"])).claim_id = UUID(claim["id"])
        db.commit()

    # Evidence created at claim level has issue_id=None and must still show up
    # in the issue's CSV anchors through the claim -> issue association.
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
    )
    assert evidence.status_code == 201, evidence.text
    assert evidence.json()["issue_id"] is None

    report = generate(client, auth_headers, project_id, "csv", session_id, drain_jobs=drain_jobs)
    snapshot = client.get(f"/v1/reports/{report['id']}/preview", headers=auth_headers).json()
    snapshot_issue = snapshot["issues"][0]
    assert snapshot_issue["evidence_count"] == 1
    assert snapshot_issue["assignee_name"] == "周予"
    assert snapshot_issue["source"] == "ai"

    rows = list(csv.reader(io.StringIO(download(client, auth_headers, report["id"]).decode("utf-8-sig"))))
    header, row = rows[0], rows[1]
    values = dict(zip(header, row))
    assert values["type"] == "结论过强"
    assert values["severity"] == "阻塞"
    assert values["status"] == "处理中"
    assert values["source"] == "AI 建议"
    assert values["assignee"] == "周予"
    assert values["due_at"] == "2026-11-30 18:00"
    assert values["evidence_count"] == "1"
    assert "第 1 页" in values["anchors"] and "The result was positive." in values["anchors"]
    assert values["claim"].startswith("数字工具")
    for internal_id in (issue["id"], claim["id"], assignee["user_id"], evidence.json()["id"]):
        assert internal_id not in row

    markdown_report = generate(client, auth_headers, project_id, "markdown", session_id, drain_jobs=drain_jobs)
    markdown = download(client, auth_headers, markdown_report["id"]).decode()
    assert "类型：结论过强" in markdown
    assert "状态：处理中" in markdown
    assert "来源：AI 建议" in markdown
    assert "负责人：周予" in markdown
    assert "截止时间：2026-11-30 18:00" in markdown
    assert "证据数：1" in markdown
    assert issue["id"] not in markdown and claim["id"] not in markdown and assignee["user_id"] not in markdown
