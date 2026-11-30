import hashlib
import json
from datetime import datetime
from uuid import UUID

from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from app.dependencies import api_error
from app.models import Claim, Evidence, IssueTransition, Paper, Project, Report, ReviewIssue, ReviewSession, User
from app.models.types import utcnow


def build_snapshot(report: Report, db: Session) -> dict:
    project = db.get(Project, report.project_id)
    if project is None:
        raise ValueError("Report project no longer exists")
    session = db.get(ReviewSession, report.session_id) if report.session_id else None
    if session is not None and session.project_id != project.id:
        raise api_error(400, "INVALID_SESSION", "Review session must belong to the report project")
    selected_claim = None
    if report.filter_snapshot.get("claim_id"):
        selected_claim = db.get(Claim, UUID(report.filter_snapshot["claim_id"]))
        if selected_claim is None or selected_claim.project_id != project.id:
            raise api_error(400, "INVALID_CLAIM", "Claim must belong to the report project")
    paper_query = db.query(Paper).filter(Paper.project_id == project.id)
    if session:
        paper_query = paper_query.filter(Paper.id.in_([UUID(item) for item in session.paper_ids]))
    papers = paper_query.order_by(Paper.created_at, Paper.id).all()
    issue_query = db.query(ReviewIssue).filter(ReviewIssue.project_id == project.id)
    if session:
        issue_query = issue_query.filter(ReviewIssue.session_id == session.id)
    if selected_claim:
        issue_query = issue_query.filter(ReviewIssue.claim_id == selected_claim.id)
    if not report.include_resolved:
        issue_query = issue_query.filter(ReviewIssue.status.notin_(["resolved", "dismissed"]))
    issues = issue_query.order_by(ReviewIssue.created_at, ReviewIssue.id).all()
    issue_ids = [item.id for item in issues]
    claim_ids = {item.claim_id for item in issues if item.claim_id}
    if session:
        claim_ids.update(UUID(item) for item in session.claim_ids)
    if selected_claim:
        claim_ids = {selected_claim.id}
    claims = db.query(Claim).filter(Claim.project_id == project.id, Claim.id.in_(claim_ids)).order_by(Claim.created_at, Claim.id).all() if claim_ids else []
    evidence_query = db.query(Evidence).filter(Evidence.project_id == project.id)
    if session:
        evidence_query = evidence_query.filter(or_(
            Evidence.issue_id.in_(issue_ids),
            and_(Evidence.issue_id.is_(None), Evidence.claim_id.in_(claim_ids), Evidence.paper_id.in_([item.id for item in papers])),
        ))
    elif issue_ids:
        evidence_query = evidence_query.filter(or_(Evidence.issue_id.in_(issue_ids), Evidence.issue_id.is_(None)))
    if selected_claim:
        evidence_query = evidence_query.filter(Evidence.claim_id == selected_claim.id)
    evidence = evidence_query.order_by(Evidence.created_at, Evidence.id).all()
    if selected_claim:
        paper_ids = {item.paper_id for item in evidence}
        papers = [item for item in papers if item.id in paper_ids]
    transitions = db.query(IssueTransition).filter(IssueTransition.issue_id.in_(issue_ids)).order_by(IssueTransition.created_at, IssueTransition.id).all() if issue_ids else []
    unresolved = [item for item in issues if item.status not in {"resolved", "dismissed"}]
    assignee_ids = {item.assignee_id for item in issues if item.assignee_id}
    assignee_names = {item.id: item.name for item in (db.query(User).filter(User.id.in_(assignee_ids)).all() if assignee_ids else [])}

    def linked_evidence_ids(issue: ReviewIssue) -> list[str]:
        explicit = {str(value) for value in (issue.evidence_ids or [])}
        return [
            str(item.id) for item in evidence
            if str(item.id) in explicit
            or item.issue_id == issue.id
            or (item.issue_id is None and issue.claim_id is not None and item.claim_id == issue.claim_id)
        ]

    evidence_by_issue = {item.id: linked_evidence_ids(item) for item in issues}
    return {
        "generated_at": utcnow().isoformat(),
        "project": {"id": str(project.id), "name": project.name, "research_question": project.research_question},
        "session": {"id": str(session.id), "title": session.title} if session else None,
        "papers": [{"id": str(item.id), "title": item.title, "file_name": item.file_name, "page_count": item.page_count} for item in papers],
        "claims": [{"id": str(item.id), "text": item.text, "claim_type": item.claim_type, "sufficiency": item.sufficiency} for item in claims],
        "issues": [{
            "id": str(item.id),
            "session_id": str(item.session_id),
            "claim_id": str(item.claim_id) if item.claim_id else None,
            "title": item.title,
            "description": item.description,
            "type": item.issue_type,
            "severity": item.severity,
            "status": item.status,
            "source": item.source,
            "assignee_id": str(item.assignee_id) if item.assignee_id else None,
            "assignee_name": assignee_names.get(item.assignee_id) if item.assignee_id else None,
            "due_at": item.due_at.isoformat() if item.due_at else None,
            "evidence_ids": evidence_by_issue[item.id],
            "evidence_count": len(evidence_by_issue[item.id]),
            "resolution_criteria": item.resolution_criteria,
            "resolution_summary": item.resolution_summary,
        } for item in issues],
        "evidence": [{"id": str(item.id), "issue_id": str(item.issue_id) if item.issue_id else None, "claim_id": str(item.claim_id), "paper_id": str(item.paper_id), "relation": item.relation, "quote": item.quote, "page_number": item.page_number, "bbox": item.bbox, "anchor_status": item.anchor_status, "needs_recheck": item.anchor_status == "needs_recheck", "stale": item.anchor_status == "stale", "version": item.version, "verified": item.verified, "extraction_version": item.extraction_version} for item in evidence],
        "transitions": [{"id": str(item.id), "issue_id": str(item.issue_id), "from_status": item.from_status, "to_status": item.to_status, "actor_id": str(item.actor_id) if item.actor_id else None, "note": item.note, "created_at": item.created_at.isoformat()} for item in transitions],
        "statistics": {
            "papers": len(papers), "claims": len(claims), "issues": len(issues), "evidence": len(evidence),
            "resolved": sum(item.status == "resolved" for item in issues),
            "blockers": sum(item.severity == "blocker" and item.status not in {"resolved", "dismissed"} for item in issues),
            "valid_anchors": sum(item.anchor_status == "valid" for item in evidence),
            "unresolved": len(unresolved),
        },
        "unresolved_risks": [{"id": str(item.id), "title": item.title, "severity": item.severity, "status": item.status, "description": item.description} for item in unresolved],
    }


def snapshot_hash(snapshot: dict) -> str:
    canonical = json.dumps(snapshot, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str).encode()
    return hashlib.sha256(canonical).hexdigest()


def create_report_record(db: Session, project_id: UUID, session_id: UUID | None, format: str, include_resolved: bool, user_id: UUID, idempotency_key: str | None = None, claim_id: UUID | None = None) -> Report:
    from app.models import IdempotencyRecord
    scope = f"report:{project_id}:{user_id}"
    request = {"format": format, "session_id": str(session_id), "include_resolved": include_resolved}
    if claim_id is not None:
        request["claim_id"] = str(claim_id)
    digest = hashlib.sha256(json.dumps(request, sort_keys=True).encode()).hexdigest()
    if idempotency_key:
        existing = db.query(IdempotencyRecord).filter(IdempotencyRecord.scope == scope, IdempotencyRecord.key == idempotency_key).one_or_none()
        if existing:
            if existing.request_hash != digest:
                raise api_error(409, "IDEMPOTENCY_CONFLICT", "Idempotency key was already used")
            return db.get(Report, UUID(existing.resource_id))
    latest = db.query(Report).filter(Report.project_id == project_id).order_by(Report.version.desc()).first()
    report = Report(project_id=project_id, session_id=session_id, format=format, include_resolved=include_resolved, created_by=user_id, status="queued", version=(latest.version + 1) if latest else 1, supersedes_id=latest.id if latest else None, filter_snapshot=request)
    db.add(report)
    db.flush()
    report.snapshot = build_snapshot(report, db)
    report.snapshot_hash = snapshot_hash(report.snapshot)
    if idempotency_key:
        db.add(IdempotencyRecord(scope=scope, key=idempotency_key, user_id=user_id, request_hash=digest, response_status=202, response_body={"report_id": str(report.id)}, resource_id=str(report.id), expires_at=utcnow().replace(year=utcnow().year + 1)))
    return report
