import re


def escape_markdown(value) -> str:
    text = "" if value is None else str(value)
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    text = re.sub(r"([\\`*_{}\[\]()#+.!|>-])", r"\\\1", text)
    return text.replace("\r", " ").replace("\n", " ")


def render_markdown(snapshot: dict) -> bytes:
    project = snapshot["project"]
    stats = snapshot["statistics"]
    lines = [f"# ProofTrace Review Report: {escape_markdown(project['name'])}", "", f"- Research question: {escape_markdown(project['research_question'])}"]
    if snapshot["session"]:
        lines.append(f"- Review session: {escape_markdown(snapshot['session']['title'])}")
    lines.extend(["", "## Summary", "", f"- Papers: {stats['papers']}", f"- Claims: {stats['claims']}", f"- Evidence: {stats['evidence']}", f"- Issues: {stats['issues']}", f"- Unresolved risks: {stats['unresolved']}", "", "## Papers", ""])
    lines.extend(f"- {escape_markdown(item['title'])} ({escape_markdown(item['file_name'])})" for item in snapshot["papers"])
    lines.extend(["", "## Issues", ""])
    for issue in snapshot["issues"]:
        lines.extend([f"### {escape_markdown(issue['title'])}", "", f"- ID: {escape_markdown(issue['id'])}", f"- Type: {escape_markdown(issue['type'])}", f"- Severity: {escape_markdown(issue['severity'])}", f"- Status: {escape_markdown(issue['status'])}", f"- Assignee: {escape_markdown(issue['assignee_id'])}", f"- Due: {escape_markdown(issue['due_at'])}", f"- Description: {escape_markdown(issue['description'])}", f"- Resolution criteria: {escape_markdown(issue['resolution_criteria'])}", f"- Resolution: {escape_markdown(issue['resolution_summary']) or 'Pending'}", f"- Evidence count: {issue['evidence_count']}", ""])
    lines.extend(["## Evidence excerpts", ""])
    for item in snapshot["evidence"]:
        lines.append(f"- [{escape_markdown(item['relation'])}] {escape_markdown(item['quote'])} (page {item['page_number']}, {escape_markdown(item['anchor_status'])})")
    lines.extend(["", "## Transition history", ""])
    for item in snapshot["transitions"]:
        lines.append(f"- {escape_markdown(item['created_at'])}: {escape_markdown(item['from_status'])} → {escape_markdown(item['to_status'])} — {escape_markdown(item['note'])}")
    lines.extend(["", "## Unresolved risks", ""])
    lines.extend(f"- {escape_markdown(item['title'])}: {escape_markdown(item['description'])}" for item in snapshot["unresolved_risks"])
    return "\n".join(lines).encode("utf-8")
