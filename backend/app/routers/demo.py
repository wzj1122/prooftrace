import secrets

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db

from ..dependencies import error_response
from ..services.demo.reset import reset_demo

router = APIRouter(prefix="/demo", tags=["Demo"])


@router.post("/reset")
def demo_reset(
    authorization: str = Header(default=""),
    idempotency_key: str = Header(alias="Idempotency-Key", min_length=1, max_length=128),
    db: Session = Depends(get_db),
):
    expected = f"Bearer {get_settings().demo_reset_token}"
    if not secrets.compare_digest(authorization, expected):
        raise HTTPException(status_code=401, detail=error_response("UNAUTHORIZED", "Invalid demo reset token"))
    generation = reset_demo(db, idempotency_key)
    return {"status": "reset", "generation": generation}
