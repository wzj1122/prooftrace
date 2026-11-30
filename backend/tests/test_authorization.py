from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Project, ProjectMember, ProjectRole, User
from app.seed import DEFAULT_DATA, seed_database, stable_id
from app.services.authorization import (
    authorize_claim,
    authorize_evidence,
    authorize_issue,
    authorize_matrix,
    authorize_paper,
    authorize_report,
    authorize_session,
    authorize_task,
)


def user(db: Session, member_id: str) -> User:
    return db.get(User, stable_id(member_id))


def test_all_authorizers_hide_deleted_parent_resources(db_session: Session):
    seed_database(db_session)
    db_session.get(Project, stable_id("project_demo")).status = "deleted"
    db_session.commit()
    cases = [
        (authorize_paper, "paper_a"),
        (authorize_matrix, "matrix_demo"),
        (authorize_claim, "claim_main"),
        (authorize_evidence, "evidence_a_1"),
        (authorize_session, "review_demo"),
        (authorize_issue, "issue_1"),
        (authorize_task, "task_1"),
    ]
    for authorizer, resource_id in cases:
        with pytest.raises(Exception) as caught:
            authorizer(db_session, user(db_session, "user_lin"), stable_id(resource_id))
        assert getattr(caught.value, "status_code", None) == 404


def test_archived_project_is_read_only(db_session: Session):
    seed_database(db_session)
    db_session.get(Project, stable_id("project_demo")).status = "archived"
    db_session.commit()
    owner = user(db_session, "user_lin")
    assert authorize_paper(db_session, owner, stable_id("paper_a")).id == stable_id("paper_a")
    with pytest.raises(Exception) as caught:
        authorize_paper(db_session, owner, stable_id("paper_a"), write=True)
    assert caught.value.status_code == 403


@pytest.mark.parametrize(
    ("member_id", "resource", "allowed"),
    [
        ("user_chen", "upload", False),
        ("user_lin", "upload", True),
        ("user_zhou", "upload", True),
        ("user_chen", "matrix_write", False),
        ("user_lin", "matrix_write", True),
        ("user_zhou", "matrix_write", True),
        ("user_chen", "create_issue", False),
        ("user_chen", "comment", False),
        ("user_chen", "evidence", False),
        ("user_chen", "handle_issue", False),
        ("user_chen", "export", True),
    ],
)
def test_role_matrix(db_session: Session, member_id: str, resource: str, allowed: bool):
    seed_database(db_session)
    member = user(db_session, member_id)
    method, resource_id, kwargs = {
        "upload": (authorize_paper, "paper_a", {"action": "upload"}),
        "matrix_write": (authorize_matrix, "matrix_demo", {"write": True}),
        "create_issue": (authorize_session, "review_demo", {"action": "create_issue"}),
        "comment": (authorize_issue, "issue_1", {"action": "comment"}),
        "evidence": (authorize_issue, "issue_1", {"action": "evidence"}),
        "handle_issue": (authorize_issue, "issue_1", {"action": "handle_issue"}),
        "export": (authorize_issue, "issue_1", {"action": "export"}),
    }[resource]
    if allowed:
        method(db_session, member, stable_id(resource_id), **kwargs)
    else:
        with pytest.raises(Exception) as caught:
            method(db_session, member, stable_id(resource_id), **kwargs)
        assert caught.value.status_code == 403


def test_non_member_gets_404(db_session: Session):
    seed_database(db_session)
    db_session.add(User(id=stable_id("outsider"), email="outsider@example.com", name="Outsider"))
    db_session.commit()
    with pytest.raises(Exception) as caught:
        authorize_claim(db_session, user(db_session, "outsider"), stable_id("claim_main"))
    assert caught.value.status_code == 404


def test_project_role_dependency_enforces_archived_read_only(client: TestClient):
    from app.seed import stable_id

    response = client.post("/v1/auth/demo-login", json={"member_id": "user_lin"})
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    # The seeded demo project is created through the service for this API-level check.
    from app.database import get_db

    override = client.app.dependency_overrides[get_db]
    gen = override()
    db = next(gen)
    try:
        seed_database(db)
        db.get(Project, stable_id("project_demo")).status = "archived"
        db.commit()
    finally:
        gen.close()
    project_id = stable_id("project_demo")
    assert client.get(f"/v1/projects/{project_id}", headers=headers).status_code == 200
    assert client.delete(f"/v1/projects/{project_id}", headers=headers).status_code == 403
