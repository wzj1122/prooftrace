import asyncio
import logging

from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import SessionLocal

from .reset import ActiveConnectionsError, reset_demo

logger = logging.getLogger("prooftrace.demo.scheduler")


class DemoScheduler:
    def __init__(self, session_factory=SessionLocal):
        self.session_factory = session_factory
        self._stop = asyncio.Event()

    def stop(self) -> None:
        self._stop.set()

    async def run_forever(self) -> None:
        while not self._stop.is_set():
            try:
                await asyncio.wait_for(self._stop.wait(), timeout=get_settings().demo_reset_interval_seconds)
                break
            except asyncio.TimeoutError:
                pass
            try:
                await asyncio.to_thread(self.reset_once)
            except Exception:
                logger.exception("Scheduled demo reset failed")

    def reset_once(self) -> int | None:
        from app.models.types import utcnow

        key = f"scheduled-{int(utcnow().timestamp())}"
        with self.session_factory() as db:
            try:
                return reset_demo(db, key)
            except ActiveConnectionsError:
                logger.info("Skipping scheduled reset while WebSocket connections are active")
                return None


if __name__ == "__main__":
    try:
        asyncio.run(DemoScheduler().run_forever())
    except KeyboardInterrupt:
        pass
