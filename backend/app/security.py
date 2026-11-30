import hashlib
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt

from .config import get_settings

DEFAULT_JWT_SECRET = "dev-only-change-me-32-bytes-minimum-secret"


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_access_token(subject: str) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=settings.access_token_expire_minutes)
    return jwt.encode(
        {"sub": subject, "jti": str(uuid4()), "iat": now, "exp": expire},
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )


def decode_access_token(token: str) -> str:
    settings = get_settings()
    payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    subject = payload.get("sub")
    if not subject:
        raise ValueError("Missing subject")
    return str(subject)
