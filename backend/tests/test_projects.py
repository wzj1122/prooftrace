from fastapi.testclient import TestClient


def test_demo_login_returns_token(client: TestClient):
    response = client.post(
        "/v1/auth/demo-login",
        json={"member_id": "user_lin"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["user"]["member_id"] == "user_lin"


def test_create_and_list_project(client: TestClient, auth_headers: dict):
    response = client.post(
        "/v1/projects",
        headers=auth_headers,
        json={
            "name": "Demo",
            "research_question": "Does evidence support the claim?",
        },
    )
    assert response.status_code == 201
    project_id = response.json()["id"]

    response = client.get("/v1/projects", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["items"][0]["id"] == project_id


def test_project_requires_authentication(client: TestClient):
    response = client.get("/v1/projects")
    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHORIZED"


def test_viewer_cannot_create_project_or_add_member(
    client: TestClient, auth_headers: dict
):
    project = client.post(
        "/v1/projects",
        headers=auth_headers,
        json={"name": "Private", "research_question": "Q?"},
    ).json()

    viewer = client.post(
        "/v1/auth/demo-login",
        json={"member_id": "user_chen"},
    ).json()
    viewer_headers = {"Authorization": f"Bearer {viewer['access_token']}"}

    member = client.post(
        f"/v1/projects/{project['id']}/members",
        headers=auth_headers,
        json={"member_id": "user_chen", "role": "viewer"},
    )
    assert member.status_code == 201

    response = client.post(
        f"/v1/projects/{project['id']}/members",
        headers=viewer_headers,
        json={"member_id": "user_zhou", "role": "reviewer"},
    )
    assert response.status_code == 403

    response = client.get(f"/v1/projects/{project['id']}", headers=viewer_headers)
    assert response.status_code == 200


def test_owner_adds_editor_member(client: TestClient, auth_headers: dict):
    project = client.post(
        "/v1/projects",
        headers=auth_headers,
        json={"name": "Team", "research_question": "Q?"},
    ).json()
    editor = client.post(
        "/v1/auth/demo-login",
        json={"member_id": "user_zhou"},
    ).json()

    response = client.post(
        f"/v1/projects/{project['id']}/members",
        headers=auth_headers,
        json={"member_id": "user_zhou", "role": "editor"},
    )
    assert response.status_code == 201
    assert response.json()["role"] == "editor"

    editor_headers = {"Authorization": f"Bearer {editor['access_token']}"}
    assert client.get(f"/v1/projects/{project['id']}", headers=editor_headers).status_code == 200
