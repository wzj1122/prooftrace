import re

from .common import (
    anchor_status_label,
    assignee_display,
    format_datetime,
    issue_evidence,
    relation_label,
    severity_label,
    source_label,
    status_label,
    type_label,
)


def escape_markdown(value) -> str:
    text = "" if value is None else str(value)
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    text = re.sub(r"([\\`*_{}\[\]()#+!|>])", r"\\\1", text)
    return text.replace("\r", " ").replace("\n", " ")


def render_markdown(snapshot: dict) -> bytes:
    project = snapshot["project"]
    stats = snapshot["statistics"]
    lines = [f"# ProofTrace Review Report: {escape_markdown(project['name'])}", "", f"- 研究问题：{escape_markdown(project['research_question'])}"]
    if snapshot["session"]:
        lines.append(f"- 审稿场次：{escape_markdown(snapshot['session']['title'])}")
    lines.extend([
        "", "## 摘要", "",
        f"- 论文：{stats['papers']}",
        f"- 主张：{stats['claims']}",
        f"- 证据：{stats['evidence']}",
        f"- 问题：{stats['issues']}",
        f"- 未解决风险：{stats['unresolved']}",
        "", "## 论文", "",
    ])
    lines.extend(f"- {escape_markdown(item['title'])}（{escape_markdown(item['file_name'])}）" for item in snapshot["papers"])
    lines.extend(["", "## 问题", ""])
    evidence = snapshot.get("evidence") or []
    for issue in snapshot["issues"]:
        related = issue_evidence(issue, evidence)
        lines.extend([
            f"### {escape_markdown(issue['title'])}", "",
            f"- 类型：{escape_markdown(type_label(issue['type']))}",
            f"- 严重度：{escape_markdown(severity_label(issue['severity']))}",
            f"- 状态：{escape_markdown(status_label(issue['status']))}",
            f"- 来源：{escape_markdown(source_label(issue.get('source')))}",
            f"- 负责人：{escape_markdown(assignee_display(issue))}",
            f"- 截止时间：{escape_markdown(format_datetime(issue['due_at'])) or '未设置'}",
            f"- 说明：{escape_markdown(issue['description'])}",
            f"- 关闭条件：{escape_markdown(issue['resolution_criteria'])}",
            f"- 处理说明：{escape_markdown(issue['resolution_summary']) or '待处理'}",
            f"- 证据数：{len(related)}",
            "",
        ])
    lines.extend(["## 证据摘录", ""])
    for item in evidence:
        lines.append(f"- [{escape_markdown(relation_label(item['relation']))}] {escape_markdown(item['quote'])}（第 {item['page_number']} 页，{escape_markdown(anchor_status_label(item['anchor_status']))}）")
    lines.extend(["", "## 状态流转", ""])
    for item in snapshot["transitions"]:
        note = escape_markdown(item.get("note"))
        suffix = f" — {note}" if note else ""
        lines.append(f"- {escape_markdown(format_datetime(item['created_at']))}：{escape_markdown(status_label(item['from_status']))} → {escape_markdown(status_label(item['to_status']))}{suffix}")
    lines.extend(["", "## 未解决风险", ""])
    lines.extend(f"- {escape_markdown(item['title'])}：{escape_markdown(item['description'])}" for item in snapshot["unresolved_risks"])
    return "\n".join(lines).encode("utf-8")
