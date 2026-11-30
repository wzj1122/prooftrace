import asyncio
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import api_error, get_current_user
from app.models import User
from app.schemas.realtime import TypingRequest, WsTicketOut
from app.services.authorization import authorize_session
from app.services.realtime import event_envelope, manager
from app.services.realtime_service import build_snapshot, consume_ticket, issue_ticket, publish_after_commit, validate_origin

router = APIRouter(tags=["Realtime"])


@router.post("/review-sessions/{session_id}/ws-ticket", response_model=WsTicketOut)
def create_ws_ticket(session_id: UUID, origin: str | None = Header(default=None), current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not validate_origin(origin):
        raise api_error(403, "INVALID_ORIGIN", "WebSocket origin is not allowed")
    authorize_session(db, current_user, session_id)
    raw = issue_ticket(db, session_id=session_id, user_id=current_user.id)
    from app.models import IdempotencyRecord
    import hashlib
    record = db.query(IdempotencyRecord).filter(IdempotencyRecord.scope == "ws_ticket", IdempotencyRecord.key == hashlib.sha256(raw.encode()).hexdigest()).one()
    return WsTicketOut(ticket=raw, expires_at=record.expires_at)


@router.get("/review-sessions/{session_id}/snapshot")
def review_snapshot(session_id: UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    session = authorize_session(db, current_user, session_id)
    return build_snapshot(db, session)


@router.websocket("/ws/review/{session_id}")
async def review_socket(websocket: WebSocket, session_id: UUID, ticket: str = Query(...), db: Session = Depends(get_db)):
    if not validate_origin(websocket.headers.get("origin")):
        await websocket.close(code=1008, reason="Invalid Origin")
        return
    user_id = consume_ticket(db, ticket, session_id)
    user = db.get(User, user_id) if user_id else None
    try:
        session = authorize_session(db, user, session_id) if user else None
    except Exception:
        session = None
    if session is None:
        await websocket.close(code=1008, reason="Invalid or consumed ticket")
        return
    await websocket.accept()
    websocket.scope.setdefault("state", {}).update({"user_id": str(user.id), "name": user.name})
    await manager.connect(str(session.id), websocket)
    joined = event_envelope(str(session.id), "presence.joined", {"user_id": str(user.id), "name": user.name}, actor_id=user.id)
    await websocket.send_json(joined)
    publish_after_commit(db, session.id, "presence.joined", user.id, joined["payload"])
    db.commit()
    await manager.broadcast(str(session.id), joined, exclude=websocket)
    try:
        while True:
            try:
                message = await asyncio.wait_for(websocket.receive_json(), timeout=5.0)
            except asyncio.TimeoutError:
                await websocket.send_json(event_envelope(str(session.id), "heartbeat", {"status": "alive"}))
                continue
            try:
                typing = TypingRequest.model_validate(message)
            except Exception:
                continue
            event = event_envelope(str(session.id), typing.type, {"issue_id": str(typing.issue_id), "user_id": str(user.id), "name": user.name}, actor_id=user.id)
            await manager.broadcast(str(session.id), event)
    except WebSocketDisconnect:
        await manager.disconnect(str(session.id), websocket)
        left = event_envelope(str(session.id), "presence.left", {"user_id": str(user.id), "name": user.name}, actor_id=user.id)
        publish_after_commit(db, session.id, "presence.left", user.id, left["payload"])
        db.commit()
        await manager.broadcast(str(session.id), left)
