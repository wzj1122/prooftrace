from datetime import datetime, timedelta, timezone
from uuid import UUID

import jwt

from ..config import get_settings


def create_report_token(report_id: UUID) -> str:
    settings = get_settings()
    expire = datetime.now(timezone.utc) + timedelta(minutes=5)
    return jwt.encode(
        {"sub": str(report_id), "purpose": "report_download", "exp": expire},
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )


def decode_report_token(token: str) -> UUID:
    settings = get_settings()
    payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    if payload.get("purpose") != "report_download":
        raise ValueError("Invalid token purpose")
    return UUID(payload["sub"])
