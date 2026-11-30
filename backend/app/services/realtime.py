from collections import defaultdict
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

import anyio
from fastapi import WebSocket


def event_envelope(session_id: str, event_type: str, payload: dict[str, Any], *, actor_id: str | None = None, sequence: int = 0, event_id: str | None = None) -> dict:
    return {
        "event_id": event_id or str(uuid4()), "type": event_type, "session_id": str(session_id),
        "sequence": sequence, "occurred_at": datetime.now(timezone.utc).isoformat(),
        "actor_id": str(actor_id) if actor_id else None, "payload": payload,
    }


class ConnectionManager:
    def __init__(self) -> None:
        self._connections: dict[str, set[WebSocket]] = defaultdict(set)

    async def connect(self, session_id: str, websocket: WebSocket) -> None:
        self._connections[session_id].add(websocket)

    async def disconnect(self, session_id: str, websocket: WebSocket) -> None:
        self._connections[session_id].discard(websocket)
        if not self._connections[session_id]:
            self._connections.pop(session_id, None)

    async def broadcast(self, session_id: str, event: dict[str, Any], exclude: WebSocket | None = None) -> None:
        disconnected: list[WebSocket] = []
        for websocket in list(self._connections.get(session_id, set())):
            if websocket is exclude:
                continue
            try:
                await websocket.send_json(event)
            except RuntimeError:
                disconnected.append(websocket)
        for websocket in disconnected:
            await self.disconnect(session_id, websocket)

    def presence(self, session_id: str) -> list[dict]:
        return [dict(socket.state) for socket in self._connections.get(session_id, set()) if hasattr(socket, "state")]


manager = ConnectionManager()


async def send_presence(session_id: str, websocket: WebSocket, event: dict[str, Any]) -> None:
    await websocket.send_json(event)


def broadcast_sync(session_id: str | None, event_type: str, payload: dict[str, Any], *, actor_id=None) -> None:
    if session_id is None:
        return
    event = event_envelope(str(session_id), event_type, payload, actor_id=actor_id)
    try:
        anyio.from_thread.run(manager.broadcast, str(session_id), event)
    except RuntimeError:
        # No ASGI loop (e.g. CLI worker); the durable outbox remains authoritative.
        return
