import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen
from uuid import UUID

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Claim, Evidence, ReviewIssue, ReviewSession

from .realtime import broadcast_sync
from .task_service import sync_task_from_issue


def _issue_exists(session_id: UUID, claim_id: UUID, issue_type: str, db: Session) -> bool:
    return (
        db.query(ReviewIssue)
        .filter(
            ReviewIssue.session_id == session_id,
            ReviewIssue.claim_id == claim_id,
            ReviewIssue.issue_type == issue_type,
        )
        .first()
        is not None
    )


def _create_issue(session: ReviewSession, claim: Claim, issue_type: str, severity: str, title: str, description: str, action: str, criteria: str, evidence_ids: list[UUID], created_by: UUID, db: Session) -> ReviewIssue | None:
    if _issue_exists(session.id, claim.id, issue_type, db):
        return None
    issue = ReviewIssue(
        session_id=session.id,
        project_id=session.project_id,
        claim_id=claim.id,
        title=title,
        description=description,
        issue_type=issue_type,
        severity=severity,
        evidence_ids=[str(item) for item in evidence_ids],
        suggested_action=action,
        resolution_criteria=criteria,
        source="ai",
        created_by=created_by,
    )
    db.add(issue)
    return issue


class ReviewGenerationError(RuntimeError):
    """An explicitly configured LLM review failed; deterministic fallback is forbidden."""


ISSUE_TYPES = {"insufficient_evidence", "conflicting_evidence", "overstated_claim", "citation_mismatch", "method_mismatch", "missing_comparison", "other"}
SEVERITIES = {"blocker", "major", "minor", "suggestion"}


def _llm_text(value, field: str, maximum: int) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ReviewGenerationError(f"LLM_REVIEW_FAILED: invalid response field {field}")
    return value.strip()[:maximum]


def _request_llm_review(session: ReviewSession, claims: list[Claim], evidence: list[Evidence]) -> dict:
    settings = get_settings()
    if not settings.llm_api_key or not settings.llm_api_key.strip():
        raise ReviewGenerationError("LLM_REVIEW_FAILED: API key is missing")
    if not settings.llm_model or not settings.llm_model.strip():
        raise ReviewGenerationError("LLM_REVIEW_FAILED: model is missing")
    parsed = urlparse(settings.llm_base_url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ReviewGenerationError("LLM_REVIEW_FAILED: endpoint is invalid")
    claim_ids = {str(claim.id) for claim in claims}
    prompt = {
        "session_id": str(session.id),
        "claims": [{"id": str(claim.id), "text": claim.text} for claim in claims],
        "evidence": [{"id": str(item.id), "claim_id": str(item.claim_id), "relation": item.relation, "quote": item.quote} for item in evidence if str(item.claim_id) in claim_ids],
        "response_format": {"issues": [{"claim_id": "UUID", "issue_type": sorted(ISSUE_TYPES), "severity": sorted(SEVERITIES), "title": "string", "description": "string", "suggested_action": "string", "resolution_criteria": "string", "evidence_ids": ["UUID"]}]},
    }
    body = json.dumps({
        "model": settings.llm_model,
        "temperature": 0,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": "Review only the supplied claims and evidence. Return JSON with an issues array. Never resolve, dismiss, assign, or transition issues. Use only supplied claim_id and evidence_ids values."},
            {"role": "user", "content": json.dumps(prompt)},
        ],
    }).encode()
    request = Request(
        settings.llm_base_url.rstrip("/") + "/chat/completions", data=body,
        headers={"Authorization": f"Bearer {settings.llm_api_key}", "Content-Type": "application/json"}, method="POST",
    )
    try:
        with urlopen(request, timeout=settings.llm_timeout_seconds) as response:
            raw = response.read(2 * 1024 * 1024 + 1)
    except HTTPError as exc:
        raise ReviewGenerationError(f"LLM_REVIEW_FAILED: endpoint returned HTTP {exc.code}") from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise ReviewGenerationError("LLM_REVIEW_FAILED: network request failed") from exc
    if len(raw) > 2 * 1024 * 1024:
        raise ReviewGenerationError("LLM_REVIEW_FAILED: response is too large")
    try:
        envelope = json.loads(raw)
        content = envelope["choices"][0]["message"]["content"]
        result = json.loads(content)
    except (ValueError, TypeError, KeyError, IndexError) as exc:
        raise ReviewGenerationError("LLM_REVIEW_FAILED: invalid response") from exc
    if not isinstance(result, dict) or not isinstance(result.get("issues"), list) or len(result["issues"]) > 100:
        raise ReviewGenerationError("LLM_REVIEW_FAILED: invalid response issues")
    return result


def _apply_llm_review(session: ReviewSession, db: Session, claims: list[Claim], evidence: list[Evidence]) -> None:
    result = _request_llm_review(session, claims, evidence)
    claims_by_id = {str(claim.id): claim for claim in claims}
    evidence_by_id = {str(item.id): item for item in evidence}
    for raw in result["issues"]:
        if not isinstance(raw, dict):
            raise ReviewGenerationError("LLM_REVIEW_FAILED: invalid issue")
        claim = claims_by_id.get(str(raw.get("claim_id")))
        if claim is None:
            raise ReviewGenerationError("LLM_REVIEW_FAILED: unknown claim")
        issue_type = raw.get("issue_type")
        severity = raw.get("severity")
        if issue_type not in ISSUE_TYPES or severity not in SEVERITIES:
            raise ReviewGenerationError("LLM_REVIEW_FAILED: invalid issue type or severity")
        evidence_ids = raw.get("evidence_ids", [])
        if not isinstance(evidence_ids, list):
            raise ReviewGenerationError("LLM_REVIEW_FAILED: invalid evidence ids")
        for evidence_id in evidence_ids:
            item = evidence_by_id.get(str(evidence_id))
            if item is None or item.claim_id != claim.id or item.project_id != session.project_id:
                raise ReviewGenerationError("LLM_REVIEW_FAILED: invalid evidence id")
        action = raw.get("suggested_action")
        _create_issue(
            session, claim, issue_type, severity,
            _llm_text(raw.get("title"), "title", 200),
            _llm_text(raw.get("description"), "description", 5000),
            _llm_text(action, "suggested_action", 2000) if action is not None else "Review the source evidence.",
            _llm_text(raw.get("resolution_criteria"), "resolution_criteria", 2000),
            [UUID(str(item)) for item in evidence_ids], claim.created_by, db,
        )


def run_review(session_id: UUID, db: Session) -> None:
    session = db.get(ReviewSession, session_id)
    if session is None:
        return
    claim_ids = [UUID(item) for item in session.claim_ids]
    query = db.query(Claim).filter(Claim.project_id == session.project_id)
    if claim_ids:
        query = query.filter(Claim.id.in_(claim_ids))
    claims = query.all()
    if get_settings().llm_api_key:
        existing_issue_ids = {issue_id for (issue_id,) in db.query(ReviewIssue.id).filter(ReviewIssue.session_id == session.id).all()}
        evidence = db.query(Evidence).filter(Evidence.project_id == session.project_id, Evidence.claim_id.in_([claim.id for claim in claims])).all() if claims else []
        _apply_llm_review(session, db, claims, evidence)
        db.flush()
    else:
        run_deterministic_review(session_id, db)
        return
    for issue in db.query(ReviewIssue).filter(ReviewIssue.session_id == session.id).all():
        sync_task_from_issue(issue, db)
        if issue.id not in existing_issue_ids:
            from .realtime_service import publish_after_commit
            publish_after_commit(db, session.id, "issue.created", issue.created_by, {"issue_id": str(issue.id), "source": "ai"})
    db.commit()
    for issue in db.query(ReviewIssue).filter(ReviewIssue.session_id == session.id).all():
        if issue.id not in existing_issue_ids:
            broadcast_sync(session.id, "issue.created", {"issue_id": str(issue.id), "source": "ai"})


def run_deterministic_review(session_id: UUID, db: Session) -> None:
    session = db.get(ReviewSession, session_id)
    if session is None:
        return
    claim_ids = [UUID(item) for item in session.claim_ids]
    query = db.query(Claim).filter(Claim.project_id == session.project_id)
    if claim_ids:
        query = query.filter(Claim.id.in_(claim_ids))
    claims = query.all()
    existing_issue_ids = {
        issue_id for (issue_id,) in db.query(ReviewIssue.id).filter(ReviewIssue.session_id == session.id).all()
    }
    for claim in claims:
        evidence = db.query(Evidence).filter(Evidence.claim_id == claim.id).all()
        relations = {item.relation for item in evidence}
        evidence_ids = [item.id for item in evidence]
        if "supports" in relations and "contradicts" in relations:
            _create_issue(
                session,
                claim,
                "conflicting_evidence",
                "major",
                "Conflicting evidence found",
                f"Claim has both supporting and contradicting evidence: {claim.text}",
                "Compare the source contexts and qualify the claim or explain the difference in populations.",
                "The claim is qualified or the conflicting evidence is addressed with a documented explanation.",
                evidence_ids,
                claim.created_by,
                db,
            )
        if not evidence:
            _create_issue(
                session,
                claim,
                "insufficient_evidence",
                "major",
                "No evidence attached",
                f"No source evidence is attached to the claim: {claim.text}",
                "Add at least one source anchor that directly supports or challenges the claim.",
                "At least one relevant evidence record is attached and reviewed.",
                [],
                claim.created_by,
                db,
            )
        if "supports" in relations and "qualifies" in relations:
            _create_issue(
                session,
                claim,
                "overstated_claim",
                "minor",
                "Claim may be overstated",
                f"Supporting evidence is qualified by other evidence: {claim.text}",
                "Narrow the claim to the population, condition, or outcome covered by the evidence.",
                "The claim wording reflects the qualifications in the attached evidence.",
                evidence_ids,
                claim.created_by,
                db,
            )
    db.flush()
    for issue in db.query(ReviewIssue).filter(ReviewIssue.session_id == session.id).all():
        sync_task_from_issue(issue, db)
        if issue.id not in existing_issue_ids:
            from .realtime_service import publish_after_commit
            publish_after_commit(db, session.id, "issue.created", issue.created_by, {"issue_id": str(issue.id), "source": "ai"})
    db.commit()
    for issue in db.query(ReviewIssue).filter(ReviewIssue.session_id == session.id).all():
        if issue.id not in existing_issue_ids:
            broadcast_sync(session.id, "issue.created", {"issue_id": str(issue.id), "source": "ai"})
