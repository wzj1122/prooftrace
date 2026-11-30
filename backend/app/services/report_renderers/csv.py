import csv
import io


HEADERS = ["id", "title", "type", "severity", "status", "assignee_id", "due_at", "description", "resolution_criteria", "resolution_summary", "evidence_count", "anchors", "claim_id", "session_id"]


def safe_cell(value) -> str:
    text = "" if value is None else str(value)
    if text.lstrip().startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + text
    return text


def render_csv(snapshot: dict) -> bytes:
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(HEADERS)
    for issue in snapshot["issues"]:
        anchors = [item for item in snapshot["evidence"] if item["issue_id"] == issue["id"]]
        writer.writerow([safe_cell(value) for value in [
            issue["id"], issue["title"], issue["type"], issue["severity"], issue["status"], issue["assignee_id"], issue["due_at"],
            issue["description"], issue["resolution_criteria"], issue["resolution_summary"], issue["evidence_count"],
            "; ".join(f"{item['paper_id']}:p{item['page_number']}:{item['anchor_status']}" for item in anchors),
            issue["claim_id"], issue["session_id"],
        ]])
    return output.getvalue().encode("utf-8-sig")
