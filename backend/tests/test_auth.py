from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import AuthSession, User
from app.security import create_access_token


def login(client: TestClient, member_id: str = "user_lin") -> dict[str, str]:
    response = client.post("/v1/auth/demo-login", json={"member_id": member_id})
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    assert response.json()["expires_in"] == 3600
    expires_at = datetime.fromisoformat(response.json()["expires_at"].replace("Z", "+00:00"))
    assert expires_at > datetime.now(timezone.utc)
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.mark.parametrize(
    ("member_id", "name"),
    [("user_lin", "林岚"), ("user_zhou", "周予"), ("user_chen", "陈老师")],
)
def test_fixed_members_can_login(client: TestClient, member_id: str, name: str):
    response = client.post("/v1/auth/demo-login", json={"member_id": member_id})
    assert response.status_code == 200
    assert response.json()["user"]["name"] == name
    assert response.json()["user"]["member_id"] == member_id
    expires_at = datetime.fromisoformat(response.json()["expires_at"].replace("Z", "+00:00"))
    assert expires_at > datetime.now(timezone.utc)
    claims = jwt.decode(response.json()["access_token"], options={"verify_signature": False})
    assert claims["jti"]
    assert claims["exp"] - claims["iat"] == 3600


def test_demo_login_rejects_arbitrary_identity(client: TestClient):
    assert client.post("/v1/auth/demo-login", json={"email": "evil@example.com", "name": "Evil"}).status_code == 400
    assert client.post("/v1/auth/demo-login", json={"member_id": "attacker"}).status_code == 400


def test_logout_revokes_server_session(client: TestClient, db_session: Session):
    headers = login(client)
    token = headers["Authorization"].removeprefix("Bearer ")
    assert client.get("/v1/projects", headers=headers).status_code == 200
    assert client.post("/v1/auth/logout", headers=headers).status_code == 204
    assert client.get("/v1/projects", headers=headers).status_code == 401
    session = db_session.query(AuthSession).filter(AuthSession.jti == jwt.decode(token, options={"verify_signature": False})["jti"]).one()
    assert session.revoked_at is not None


@pytest.mark.parametrize("token", ["garbage", "a.b.c", ""])
def test_malformed_bearer_is_401(client: TestClient, token: str):
    assert client.get("/v1/projects", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_expired_or_revoked_token_is_401(client: TestClient):
    headers = login(client)
    settings = get_settings()
    expired = jwt.encode(
        {"sub": "00000000-0000-0000-0000-000000000001", "jti": "expired", "iat": datetime.now(timezone.utc) - timedelta(hours=2), "exp": datetime.now(timezone.utc) - timedelta(hours=1)},
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    assert client.get("/v1/projects", headers={"Authorization": f"Bearer {expired}"}).status_code == 401
    token = headers["Authorization"].removeprefix("Bearer ")
    claims = jwt.decode(token, options={"verify_signature": False})
    assert claims["jti"]
    forged = jwt.encode({**claims, "sub": "99999999-9999-4999-8999-999999999999"}, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    assert client.get("/v1/projects", headers={"Authorization": f"Bearer {forged}"}).status_code == 401


def test_access_token_helper_includes_jti():
    token = create_access_token("00000000-0000-0000-0000-000000000001")
    assert jwt.decode(token, options={"verify_signature": False})["jti"]


def test_production_requires_non_default_jwt_secret(monkeypatch):
    from app.config import Settings

    with pytest.raises(ValueError, match="JWT_SECRET"):
        Settings(environment="production", jwt_secret="dev-only-change-me-32-bytes-minimum-secret")
