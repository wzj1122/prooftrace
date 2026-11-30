import base64
from datetime import datetime, timezone
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Paper, Project, ProjectMember, ProjectRole, TextBlock, User
from app.seed import stable_id

FIXED_TIME = datetime(2030, 1, 1, tzinfo=timezone.utc)


def add_project(db: Session, name: str, member_ids: list[str]) -> UUID:
    project_id = stable_id(f"pagination-project-{name}")
    db.add(Project(
        id=project_id,
        name=name,
        research_question="Synthetic pagination question?",
        created_by=stable_id("user_lin"),
        created_at=FIXED_TIME,
        updated_at=FIXED_TIME,
    ))
    for index, member_id in enumerate(member_ids):
        db.add(ProjectMember(
            project_id=project_id,
            user_id=stable_id(member_id),
            role=ProjectRole.owner.value if index == 0 else ProjectRole.viewer.value,
            created_at=FIXED_TIME,
        ))
    return project_id


def add_search_paper(db: Session, project_id: str) -> tuple[str, list[str]]:
    paper_id = stable_id("pagination-search-paper")
    db.add(Paper(
        id=paper_id,
        project_id=UUID(project_id),
        title="Synthetic pagination paper",
        file_name="synthetic.pdf",
        page_count=3,
        parse_status="ready",
        parse_version=1,
        created_at=FIXED_TIME,
    ))
    keys = [(1, 2), (1, 3), (2, 0), (2, 1), (3, 0)]
    block_ids = []
    for index, (page_number, block_index) in enumerate(keys):
        block_id = stable_id(f"pagination-search-block-{index}")
        block_ids.append(str(block_id))
        db.add(TextBlock(
            id=block_id,
            paper_id=paper_id,
            page_number=page_number,
            parse_version=1,
            block_index=block_index,
            block_type="paragraph",
            text=f"Synthetic needle {index}",
            bbox={"x": 1, "y": 1, "width": 10, "height": 10},
        ))
    return str(paper_id), block_ids


def test_projects_limit_cursor_and_page_size_alias(
    client: TestClient, auth_headers: dict, db_session: Session
):
    member_ids = ["user_lin"]
    expected = []
    for index in range(5):
        name = f"Synthetic {index}"
        project_id = add_project(db_session, name, member_ids)
        expected.append(str(project_id))
    db_session.commit()
    expected.sort(reverse=True)

    first = client.get("/v1/projects", headers=auth_headers, params={"limit": 2})
    assert first.status_code == 200
    assert [item["id"] for item in first.json()["items"]] == expected[:2]
    assert first.json()["next_page_token"]
    second = client.get(
        "/v1/projects",
        headers=auth_headers,
        params={"limit": 2, "cursor": first.json()["next_page_token"]},
    )
    assert second.status_code == 200
    assert [item["id"] for item in second.json()["items"]] == expected[2:4]
    assert second.json()["next_page_token"]
    third = client.get(
        "/v1/projects",
        headers=auth_headers,
        params={"limit": 2, "cursor": second.json()["next_page_token"]},
    )
    assert third.status_code == 200
    assert [item["id"] for item in third.json()["items"]] == expected[4:]
    assert third.json()["next_page_token"] is None

    legacy = client.get("/v1/projects", headers=auth_headers, params={"page_size": 1})
    assert legacy.status_code == 200
    assert [item["id"] for item in legacy.json()["items"]] == expected[:1]
    assert legacy.json()["next_page_token"]


def test_members_limit_cursor_uses_stable_user_order(
    client: TestClient, auth_headers: dict, db_session: Session
):
    member_ids = ["user_lin", "page-user-a", "page-user-b", "page-user-c", "page-user-d"]
    for member_id in member_ids[1:]:
        db_session.add(User(
            id=stable_id(member_id),
            email=f"{member_id}@synthetic.example",
            name=member_id,
        ))
    db_session.flush()
    project_id = add_project(db_session, "Synthetic members", member_ids)
    db_session.commit()
    expected = sorted(str(stable_id(member_id)) for member_id in member_ids)

    first = client.get(
        f"/v1/projects/{project_id}/members", headers=auth_headers, params={"limit": 2}
    )
    assert first.status_code == 200
    assert [item["user_id"] for item in first.json()["items"]] == expected[:2]
    assert first.json()["next_cursor"]
    second = client.get(
        f"/v1/projects/{project_id}/members",
        headers=auth_headers,
        params={"limit": 2, "cursor": first.json()["next_cursor"]},
    )
    assert second.status_code == 200
    assert [item["user_id"] for item in second.json()["items"]] == expected[2:4]
    assert second.json()["next_cursor"]
    third = client.get(
        f"/v1/projects/{project_id}/members",
        headers=auth_headers,
        params={"limit": 2, "cursor": second.json()["next_cursor"]},
    )
    assert third.status_code == 200
    assert [item["user_id"] for item in third.json()["items"]] == expected[4:]
    assert third.json()["next_cursor"] is None


def test_paper_search_cursor_pages_without_probe_or_duplicates(
    client: TestClient, auth_headers: dict, db_session: Session, project_id: str
):
    paper_id, expected = add_search_paper(db_session, project_id)
    db_session.commit()
    url = f"/v1/papers/{paper_id}/search"

    first = client.get(url, headers=auth_headers, params={"q": "needle", "limit": 2})
    assert first.status_code == 200
    assert [item["id"] for item in first.json()["items"]] == expected[:2]
    assert first.json()["next_cursor"]
    second = client.get(
        url,
        headers=auth_headers,
        params={"q": "needle", "limit": 2, "cursor": first.json()["next_cursor"]},
    )
    assert second.status_code == 200
    assert [item["id"] for item in second.json()["items"]] == expected[2:4]
    assert second.json()["next_cursor"]
    third = client.get(
        url,
        headers=auth_headers,
        params={"q": "needle", "limit": 2, "cursor": second.json()["next_cursor"]},
    )
    assert third.status_code == 200
    assert [item["id"] for item in third.json()["items"]] == expected[4:]
    assert third.json()["next_cursor"] is None


@pytest.mark.parametrize("endpoint", ["projects", "members", "search"])
@pytest.mark.parametrize(
    "cursor",
    ["not-a-cursor", base64.urlsafe_b64encode(b"[]").decode("ascii")],
)
def test_list_endpoints_reject_invalid_cursor(
    client: TestClient,
    auth_headers: dict,
    db_session: Session,
    project_id: str,
    endpoint: str,
    cursor: str,
):
    paper_id, _ = add_search_paper(db_session, project_id)
    db_session.commit()
    if endpoint == "projects":
        url = "/v1/projects"
        params = {"cursor": cursor, "limit": 2}
    elif endpoint == "members":
        url = f"/v1/projects/{project_id}/members"
        params = {"cursor": cursor, "limit": 2}
    else:
        url = f"/v1/papers/{paper_id}/search"
        params = {"q": "needle", "cursor": cursor, "limit": 2}

    response = client.get(url, headers=auth_headers, params=params)
    assert response.status_code == 400
    assert response.json()["code"] == "INVALID_CURSOR"
