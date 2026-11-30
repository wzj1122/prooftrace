from datetime import datetime, timedelta, timezone

import jwt
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import AuthSession, User
from app.security import create_access_token, token_hash

from ..seed import stable_id

DEMO_MEMBERS = {
    "user_lin": {"name": "林岚", "role": "owner"},
    "user_zhou": {"name": "周予", "role": "editor"},
    "user_chen": {"name": "陈老师", "role": "viewer"},
}


def ensure_fixed_members(db: Session) -> dict[str, User]:
    members: dict[str, User] = {}
    for member_id, profile in DEMO_MEMBERS.items():
        user = db.get(User, stable_id(member_id))
        if user is None:
            user = User(id=stable_id(member_id), email=f"{member_id}@demo.prooftrace.local", name=profile["name"])
            db.add(user)
        members[member_id] = user
    db.commit()
    return members


def issue_session(db: Session, user: User, user_agent: str | None = None) -> tuple[str, AuthSession]:
    token = create_access_token(str(user.id))
    claims = jwt.decode(token, options={"verify_signature": False})
    session = AuthSession(
        user_id=user.id,
        jti=claims["jti"],
        token_hash=token_hash(token),
        issued_at=datetime.fromtimestamp(claims["iat"], timezone.utc),
        expires_at=datetime.fromtimestamp(claims["exp"], timezone.utc),
        user_agent=user_agent,
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return token, session


def demo_login(db: Session, member_id: str, user_agent: str | None = None) -> tuple[User, str, AuthSession]:
    if member_id not in DEMO_MEMBERS:
        raise ValueError("Unknown demo member")
    members = ensure_fixed_members(db)
    user = members[member_id]
    token, session = issue_session(db, user, user_agent)
    return user, token, session


def validate_session(db: Session, token: str) -> User:
    claims = jwt.decode(token, get_settings().jwt_secret, algorithms=[get_settings().jwt_algorithm])
    subject = claims.get("sub")
    jti = claims.get("jti")
    if not subject or not jti:
        raise ValueError("Missing token claims")
    user = db.get(User, subject)
    session = db.query(AuthSession).filter(AuthSession.jti == jti, AuthSession.user_id == user.id if user else None).one_or_none()
    now = datetime.now(timezone.utc)
    expires_at = session.expires_at if session else now
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if user is None or session is None or session.revoked_at is not None or expires_at <= now or session.token_hash != token_hash(token):
        raise ValueError("Session is invalid")
    return user


def logout(db: Session, token: str) -> None:
    claims = jwt.decode(token, get_settings().jwt_secret, algorithms=[get_settings().jwt_algorithm])
    session = db.query(AuthSession).filter(AuthSession.jti == claims.get("jti")).one_or_none()
    if session is not None and session.revoked_at is None:
        session.revoked_at = datetime.now(timezone.utc)
        db.commit()
