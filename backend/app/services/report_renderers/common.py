"""Shared display helpers for delivery report renderers.

Report snapshots store raw enum values and internal identifiers so that they
stay useful for audit. Delivery documents (Markdown/CSV/PNG) must instead use
the same Chinese labels as the UI and human readable member names/time values.
"""

from datetime import datetime

ISSUE_TYPE_LABELS = {
    "insufficient_evidence": "证据不足",
    "conflicting_evidence": "证据冲突",
    "overstated_claim": "结论过强",
    "citation_mismatch": "引用不符",
    "method_mismatch": "方法不符",
    "missing_comparison": "缺少比较",
    "other": "其他",
}

STATUS_LABELS = {
    "open": "待处理",
    "triage": "分诊中",
    "assigned": "处理中",
    "evidence_added": "已补证据",
    "pending_recheck": "待复核",
    "resolved": "已解决",
    "dismissed": "已忽略",
}

SEVERITY_LABELS = {
    "blocker": "阻塞",
    "major": "重要",
    "minor": "次要",
    "suggestion": "建议",
}

SOURCE_LABELS = {
    "human": "人工创建",
    "ai": "AI 建议",
}

RELATION_LABELS = {
    "supports": "支持",
    "contradicts": "反驳",
    "qualifies": "限定",
    "context": "背景",
}

ANCHOR_STATUS_LABELS = {
    "valid": "有效",
    "needs_recheck": "待复核",
    "stale": "已过期",
}


def localized_label(labels: dict, value) -> str:
    if value is None or value == "":
        return ""
    return labels.get(str(value), str(value))


def type_label(value) -> str:
    return localized_label(ISSUE_TYPE_LABELS, value)


def status_label(value) -> str:
    return localized_label(STATUS_LABELS, value)


def severity_label(value) -> str:
    return localized_label(SEVERITY_LABELS, value)


def source_label(value) -> str:
    return localized_label(SOURCE_LABELS, value)


def relation_label(value) -> str:
    return localized_label(RELATION_LABELS, value)


def anchor_status_label(value) -> str:
    return localized_label(ANCHOR_STATUS_LABELS, value)


def format_datetime(value) -> str:
    """Render an ISO timestamp as a readable local wall-clock string."""
    if not value:
        return ""
    text = str(value)
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return text
    return parsed.strftime("%Y-%m-%d %H:%M")


def short_text(value, limit: int = 24) -> str:
    text = " ".join(str(value or "").split())
    if len(text) <= limit:
        return text
    return text[:limit] + "…"


def assignee_display(issue: dict) -> str:
    name = issue.get("assignee_name")
    if name:
        return str(name)
    if issue.get("assignee_id"):
        return "未知成员"
    return "未分配"


def issue_evidence(issue: dict, evidence: list[dict]) -> list[dict]:
    """Evidence related to an issue, including claim-linked evidence.

    Evidence rows may be attached directly through ``issue_id`` or listed in
    the issue's ``evidence_ids`` array; most legacy rows only carry a
    ``claim_id`` and therefore need the claim -> issue association.
    """
    explicit = {str(item) for item in (issue.get("evidence_ids") or [])}
    issue_id = issue.get("id")
    claim_id = issue.get("claim_id")
    related = set(explicit)
    for item in evidence:
        evidence_id = str(item.get("id"))
        if item.get("issue_id") == issue_id:
            related.add(evidence_id)
        elif item.get("issue_id") is None and claim_id and item.get("claim_id") == claim_id:
            related.add(evidence_id)
    return [item for item in evidence if str(item.get("id")) in related]


def paper_title(snapshot: dict, paper_id) -> str:
    for paper in snapshot.get("papers") or []:
        if paper.get("id") == paper_id:
            return str(paper.get("title") or paper.get("file_name") or "论文")
    return "论文"


def claim_text(snapshot: dict, claim_id) -> str:
    if not claim_id:
        return ""
    for claim in snapshot.get("claims") or []:
        if claim.get("id") == claim_id:
            return str(claim.get("text") or "")
    return "未收录主张"


def session_title(snapshot: dict, issue: dict) -> str:
    session = snapshot.get("session")
    if not session:
        return ""
    if issue.get("session_id") and session.get("id") != issue.get("session_id"):
        return ""
    return str(session.get("title") or "")


def anchor_summary(snapshot: dict, evidence: dict) -> str:
    title = short_text(paper_title(snapshot, evidence.get("paper_id")), 30)
    page = evidence.get("page_number")
    relation = relation_label(evidence.get("relation"))
    status = anchor_status_label(evidence.get("anchor_status"))
    quote = short_text(evidence.get("quote"), 50)
    details = "，".join(item for item in (relation, status) if item)
    location = f"{title} 第 {page} 页" if page is not None else title
    return f"{location}（{details}）：{quote}" if details else f"{location}：{quote}"
