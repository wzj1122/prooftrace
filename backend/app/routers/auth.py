from datetime import timezone

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.project import DemoLoginRequest, DemoLoginResponse, UserOut

from ..dependencies import api_error
from ..services.auth_service import demo_login, logout

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/demo-login", response_model=DemoLoginResponse)
def demo_login_endpoint(payload: DemoLoginRequest, request: Request, db: Session = Depends(get_db)):
    try:
        user, token, session = demo_login(db, payload.member_id or "", request.headers.get("user-agent"))
    except ValueError as exc:
        raise api_error(400, "INVALID_DEMO_MEMBER", "Only the three fixed demo members may sign in") from exc
    return DemoLoginResponse(
        access_token=token,
        expires_at=session.expires_at.replace(tzinfo=session.expires_at.tzinfo or timezone.utc),
        user=UserOut.model_validate(user).model_copy(update={"member_id": payload.member_id}),
    )


@router.post("/logout", status_code=204)
def logout_endpoint(request: Request, response: Response, db: Session = Depends(get_db)):
    authorization = request.headers.get("authorization", "")
    if not authorization.lower().startswith("bearer "):
        raise api_error(401, "UNAUTHORIZED", "Authentication required")
    try:
        logout(db, authorization.split(" ", 1)[1])
    except Exception as exc:
        raise api_error(401, "UNAUTHORIZED", "Invalid or expired token") from exc
    return Response(status_code=204)
