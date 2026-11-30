import csv
import io

from .common import (
    anchor_summary,
    assignee_display,
    claim_text,
    format_datetime,
    issue_evidence,
    session_title,
    severity_label,
    short_text,
    source_label,
    status_label,
    type_label,
)


HEADERS = [
    "title", "type", "severity", "status", "source", "assignee", "due_at",
    "description", "resolution_criteria", "resolution_summary",
    "evidence_count", "anchors", "claim", "session",
]


def safe_cell(value) -> str:
    text = "" if value is None else str(value)
    if text.lstrip().startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + text
    return text


def render_csv(snapshot: dict) -> bytes:
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(HEADERS)
    evidence = snapshot.get("evidence") or []
    for issue in snapshot["issues"]:
        anchors = issue_evidence(issue, evidence)
        writer.writerow([safe_cell(value) for value in [
            issue["title"],
            type_label(issue["type"]),
            severity_label(issue["severity"]),
            status_label(issue["status"]),
            source_label(issue.get("source")),
            assignee_display(issue),
            format_datetime(issue["due_at"]),
            issue["description"],
            issue["resolution_criteria"],
            issue["resolution_summary"],
            len(anchors),
            "; ".join(anchor_summary(snapshot, item) for item in anchors) or "无关联证据",
            short_text(claim_text(snapshot, issue.get("claim_id")), 60),
            session_title(snapshot, issue),
        ]])
    return output.getvalue().encode("utf-8-sig")
