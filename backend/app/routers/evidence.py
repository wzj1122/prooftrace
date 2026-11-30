from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Response
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import api_error, get_current_user, parse_if_match
from app.models import Claim, Evidence, Paper, ProjectMember, ReviewIssue, ReviewSession, TextBlock, User
from app.schemas.evidence import EvidenceCreate, EvidenceListOut, EvidenceOut, EvidenceUpdate
from app.services.authorization import authorize_claim, authorize_evidence
from app.services.evidence_anchor import compute_anchor
from app.services.idempotency import remember, replay
from app.services.issue_service import transition_issue
from app.services.realtime import broadcast_sync
from app.services.realtime_service import publish_after_commit
from app.services.storage import LocalStorage

router = APIRouter(tags=["Evidence"])


def refresh_claim_sufficiency(claim: Claim, db: Session) -> None:
    relations = {item[0] for item in db.query(Evidence.relation).filter(Evidence.claim_id == claim.id).all()}
    if "supports" in relations and "contradicts" in relations:
        claim.sufficiency = "conflicting"
    elif "qualifies" in relations:
        claim.sufficiency = "partial"
    elif "supports" in relations:
        claim.sufficiency = "sufficient"
    elif relations:
        claim.sufficiency = "partial"
    else:
        claim.sufficiency = "insufficient"


def _validate_relations(payload: EvidenceCreate, claim: Claim, issue: ReviewIssue | None, session: ReviewSession | None, db: Session) -> tuple[Paper, TextBlock | None]:
    paper = db.get(Paper, payload.paper_id)
    if paper is None or paper.project_id != claim.project_id:
        raise api_error(400, "INVALID_PAPER", "Paper must belong to the claim project")
    if issue is not None and issue.project_id != paper.project_id:
        raise api_error(400, "INVALID_PAPER", "Paper must belong to the issue project")
    if session is not None and str(paper.id) not in session.paper_ids:
        raise api_error(400, "INVALID_PAPER", "Paper must belong to the review session")
    if paper.parse_status != "ready" or payload.page_number > paper.page_count:
        raise api_error(400, "INVALID_ANCHOR", "The source page is not available")
    block = None
    if payload.text_block_id is not None:
        block = db.get(TextBlock, payload.text_block_id)
        if block is None or block.paper_id != paper.id or block.page_number != payload.page_number or block.parse_version != paper.parse_version:
            raise api_error(400, "INVALID_ANCHOR", "Text block does not match the current source page")
    if payload.claim_id is not None and payload.claim_id != claim.id:
        raise api_error(400, "INVALID_CLAIM", "Evidence claim does not match the URL")
    return paper, block


def create_evidence_record(payload: EvidenceCreate, claim: Claim, db: Session, user: User, *, issue: ReviewIssue | None = None, session: ReviewSession | None = None, commit: bool = True) -> Evidence:
    paper, block = _validate_relations(payload, claim, issue, session, db)
    path = LocalStorage().path_for(paper)
    if path is None:
        raise api_error(400, "INVALID_ANCHOR", "Source PDF is unavailable")
    bbox = compute_anchor(path, payload.page_number, payload.quote, payload.bbox)
    extraction_version = paper.parse_version
    evidence = Evidence(
        claim_id=claim.id, issue_id=issue.id if issue else None, project_id=claim.project_id,
        paper_id=paper.id, relation=payload.relation, quote=payload.quote,
        page_number=payload.page_number, bbox=bbox, text_block_id=block.id if block else None,
        extraction_version=extraction_version, method_note=payload.method_note, confidence=payload.confidence,
        verified=bool(payload.verified), verified_by=user.id if payload.verified else None,
        verified_at=None, anchor_status="valid",
    )
    if payload.verified:
        from app.models.types import utcnow
        evidence.verified_at = utcnow()
    db.add(evidence)
    db.flush()
    refresh_claim_sufficiency(claim, db)
    if commit:
        db.commit()
        db.refresh(evidence)
    return evidence


@router.get("/claims/{claim_id}/evidence", response_model=EvidenceListOut)
def list_claim_evidence(claim_id: UUID, cursor: str | None = None, limit: int = Query(default=50, ge=1, le=100), current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    claim = authorize_claim(db, current_user, claim_id)
    query = db.query(Evidence).filter(Evidence.claim_id == claim.id).order_by(Evidence.created_at, Evidence.id)
    if cursor:
        query = query.filter(Evidence.id < UUID(cursor))
    items = query.limit(limit + 1).all()
    return EvidenceListOut(items=items[:limit], next_cursor=str(items[-1].id) if len(items) > limit else None)


@router.post("/claims/{claim_id}/evidence", response_model=EvidenceOut, status_code=201)
def create_evidence(claim_id: UUID, payload: EvidenceCreate, idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"), current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    claim = authorize_claim(db, current_user, claim_id, action="evidence")
    request = payload.model_dump(mode="json")
    scope = f"claim-evidence:{current_user.id}:{claim_id}"
    previous = replay(db, scope, idempotency_key, request)
    if previous is not None:
        return previous[1]
    evidence = create_evidence_record(payload, claim, db, current_user, commit=False)
    sessions = db.query(ReviewSession).filter(ReviewSession.project_id == claim.project_id, ReviewSession.status == "active").all()
    matched_sessions = [session for session in sessions if str(claim.id) in session.claim_ids and evidence.issue_id is None]
    for session in matched_sessions:
        publish_after_commit(db, session.id, "evidence.added", current_user.id, {"evidence_id": str(evidence.id), "claim_id": str(claim.id)})
    remember(db, scope, idempotency_key, request, current_user.id, 201, evidence, str(evidence.id))
    db.commit()
    db.refresh(evidence)
    for session in matched_sessions:
        broadcast_sync(session.id, "evidence.added", {"evidence_id": str(evidence.id), "claim_id": str(claim.id)}, actor_id=current_user.id)
    return evidence


@router.patch("/evidence/{evidence_id}", response_model=EvidenceOut)
def update_evidence(evidence_id: UUID, payload: EvidenceUpdate, if_match: str = Header(alias="If-Match"), current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    evidence = authorize_evidence(db, current_user, evidence_id, action="evidence")
    expected = parse_if_match(if_match)
    values = {}
    if "quote" in payload.model_fields_set and payload.quote is not None:
        paper = db.get(Paper, evidence.paper_id)
        values["bbox"] = compute_anchor(LocalStorage().path_for(paper), evidence.page_number, payload.quote)
        values["quote"] = payload.quote
    if "relation" in payload.model_fields_set and payload.relation is not None:
        values["relation"] = payload.relation
    if "method_note" in payload.model_fields_set:
        values["method_note"] = payload.method_note
    if "verified" in payload.model_fields_set:
        values["verified"] = bool(payload.verified)
        values["verified_by"] = current_user.id if payload.verified else None
        from app.models.types import utcnow
        values["verified_at"] = utcnow() if payload.verified else None
    values["version"] = expected + 1
    result = db.execute(update(Evidence).where(Evidence.id == evidence.id, Evidence.version == expected).values(**values))
    if result.rowcount != 1:
        raise api_error(409, "VERSION_CONFLICT", "Evidence has been updated by another user")
    refresh_claim_sufficiency(db.get(Claim, evidence.claim_id), db)
    publish_after_commit(db, db.get(ReviewIssue, evidence.issue_id).session_id if evidence.issue_id else None, "evidence.updated", current_user.id, {"evidence_id": str(evidence.id)})
    db.commit()
    db.refresh(evidence)
    return evidence


@router.delete("/evidence/{evidence_id}", status_code=204)
def delete_evidence(evidence_id: UUID, if_match: str = Header(alias="If-Match"), current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    evidence = authorize_evidence(db, current_user, evidence_id, action="evidence")
    result = db.execute(update(Evidence).where(Evidence.id == evidence.id, Evidence.version == parse_if_match(if_match)).values(version=Evidence.version + 1))
    if result.rowcount != 1:
        raise api_error(409, "VERSION_CONFLICT", "Evidence has been updated by another user")
    db.refresh(evidence)
    claim = db.get(Claim, evidence.claim_id)
    issue = db.get(ReviewIssue, evidence.issue_id) if evidence.issue_id else None
    db.delete(evidence)
    db.flush()
    if issue and str(evidence.id) in issue.evidence_ids:
        issue.evidence_ids = [item for item in issue.evidence_ids if item != str(evidence.id)]
    refresh_claim_sufficiency(claim, db)
    publish_after_commit(db, issue.session_id if issue else None, "evidence.deleted", current_user.id, {"evidence_id": str(evidence_id)})
    db.commit()
    return Response(status_code=204)
