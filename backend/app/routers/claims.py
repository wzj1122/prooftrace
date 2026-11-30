from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import WRITE_ROLES, get_current_user, require_project_role
from app.models import Activity, Claim, ProjectRole, User
from app.schemas.evidence import ClaimCreate, ClaimListOut, ClaimOut

router = APIRouter(tags=["Claims"])


@router.post("/projects/{project_id}/claims", response_model=ClaimOut, status_code=201)
def create_claim(project_id: UUID, payload: ClaimCreate, current_user: User = Depends(get_current_user), membership=Depends(require_project_role(*WRITE_ROLES)), db: Session = Depends(get_db)):
    claim = Claim(project_id=project_id, text=payload.text, claim_type=payload.claim_type, created_by=current_user.id)
    db.add(claim)
    db.flush()
    db.add(Activity(project_id=project_id, actor_id=current_user.id, action="claim.created", target_type="claim", target_id=str(claim.id)))
    db.commit()
    db.refresh(claim)
    return claim


@router.get("/projects/{project_id}/claims", response_model=ClaimListOut)
def list_claims(project_id: UUID, cursor: str | None = None, limit: int = Query(default=50, ge=1, le=100), membership=Depends(require_project_role(ProjectRole.owner, ProjectRole.editor, ProjectRole.reviewer, ProjectRole.viewer)), db: Session = Depends(get_db)):
    query = db.query(Claim).filter(Claim.project_id == project_id).order_by(Claim.created_at, Claim.id)
    if cursor:
        query = query.filter(Claim.id < UUID(cursor))
    items = query.limit(limit + 1).all()
    return ClaimListOut(items=items[:limit], next_cursor=str(items[-1].id) if len(items) > limit else None)
