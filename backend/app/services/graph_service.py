from uuid import UUID

from sqlalchemy.orm import Session

from app.dependencies import api_error
from app.models import Claim, Evidence, Paper


def project_graph(db: Session, project_id: UUID, claim_id: UUID | None = None) -> dict:
    query = db.query(Claim).filter(Claim.project_id == project_id)
    if claim_id is not None:
        query = query.filter(Claim.id == claim_id)
    claims = query.order_by(Claim.created_at, Claim.id).all()
    if claim_id is not None and not claims:
        raise api_error(404, "NOT_FOUND", "Claim not found")
    claim_ids = [claim.id for claim in claims]
    evidence = db.query(Evidence).filter(Evidence.project_id == project_id, Evidence.claim_id.in_(claim_ids)).all() if claim_ids else []
    paper_ids = {item.paper_id for item in evidence}
    papers = db.query(Paper).filter(Paper.project_id == project_id, Paper.id.in_(paper_ids)).all() if paper_ids else []
    nodes = [{"id": str(item.id), "type": "claim", "label": item.text, "data": {"sufficiency": item.sufficiency}} for item in claims]
    nodes.extend({"id": str(item.id), "type": "evidence", "label": item.quote, "data": {"relation": item.relation, "paper_id": str(item.paper_id), "claim_id": str(item.claim_id), "anchor_status": item.anchor_status}} for item in evidence)
    nodes.extend({"id": str(item.id), "type": "paper", "label": item.title, "data": {"file_name": item.file_name}} for item in papers)
    edges = [{"id": f"claim-evidence-{item.id}", "source": str(item.claim_id), "target": str(item.id), "type": item.relation} for item in evidence]
    edges.extend({"id": f"evidence-paper-{item.id}", "source": str(item.id), "target": str(item.paper_id), "type": "anchored_in"} for item in evidence)
    return {"nodes": nodes, "edges": edges}
