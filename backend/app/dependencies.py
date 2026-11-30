from uuid import UUID, uuid4

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWTError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Project, ProjectMember, ProjectRole, User

from .services.auth_service import validate_session

bearer_scheme = HTTPBearer(auto_error=False)


def _trace_id() -> str:
    from .middleware import request_id_context

    return request_id_context.get() or str(uuid4())


def api_error(status_code: int, code: str, message: str, details: dict | None = None) -> HTTPException:
    return HTTPException(
        status_code=status_code,
        detail={"code": code, "message": message, "details": details or {}, "trace_id": _trace_id()},
    )


def error_response(code: str, message: str, details: dict | None = None) -> dict:
    return {"code": code, "message": message, "details": details or {}, "trace_id": _trace_id()}


def parse_if_match(value: str) -> int:
    normalized = value.strip()
    if normalized.startswith("W/"):
        normalized = normalized[2:].strip()
    if len(normalized) >= 2 and normalized.startswith('"') and normalized.endswith('"'):
        normalized = normalized[1:-1]
    try:
        version = int(normalized)
    except ValueError as exc:
        raise api_error(400, "INVALID_VERSION", "If-Match must contain an integer version") from exc
    if version < 1 or str(version) != normalized:
        raise api_error(400, "INVALID_VERSION", "If-Match must contain a positive integer version")
    return version


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None:
        raise api_error(401, "UNAUTHORIZED", "Authentication required")
    try:
        user = validate_session(db, credentials.credentials)
    except (ValueError, PyJWTError) as exc:
        raise api_error(401, "UNAUTHORIZED", "Invalid or expired token") from exc
    return user


def require_project_role(*allowed_roles: ProjectRole):
    def dependency(
        project_id: UUID,
        request: Request,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_user),
    ):
        membership = (
            db.query(ProjectMember)
            .filter(ProjectMember.project_id == project_id, ProjectMember.user_id == current_user.id)
            .one_or_none()
        )
        project = db.get(Project, project_id)
        if membership is None or project is None or project.status == "deleted":
            raise api_error(404, "NOT_FOUND", "Project not found")
        if project.status == "archived" and request.method not in {"GET", "HEAD", "OPTIONS"}:
            raise api_error(403, "PROJECT_ARCHIVED", "Archived projects are read-only")
        if ProjectRole(membership.role) not in allowed_roles:
            raise api_error(403, "FORBIDDEN", "Insufficient project permissions")
        request.state.project = project
        request.state.membership = membership
        return membership

    return dependency


ALL_ROLES = (ProjectRole.owner, ProjectRole.editor, ProjectRole.reviewer, ProjectRole.viewer)
WRITE_ROLES = (ProjectRole.owner, ProjectRole.editor)
