from fastapi.testclient import TestClient

from app.main import app


def test_graph_and_activity_routes_are_registered_once():
    def flatten(routes, prefix=""):
        result = []
        for route in routes:
            context = getattr(route, "include_context", None)
            if context is not None:
                result.extend(flatten(route.original_router.routes, prefix + context.prefix))
            else:
                result.append((prefix + route.path, getattr(route, "methods", set())))
        return result

    registered = flatten(app.routes)
    for path in ("/v1/projects/{project_id}/graph", "/v1/projects/{project_id}/activity"):
        matches = [item for item in registered if item[0] == path and "GET" in item[1]]
        assert len(matches) == 1, path


def test_project_discovery_lists_members_matrices_and_sessions(
    client: TestClient,
    auth_headers: dict,
    project_id: str,
    paper_id: str,
):
    matrix = client.post(
        f"/v1/projects/{project_id}/matrices",
        headers=auth_headers,
        json={"name": "Evidence matrix", "paper_ids": [paper_id]},
    ).json()
    session = client.post(
        f"/v1/projects/{project_id}/review-sessions",
        headers=auth_headers,
        json={"title": "Review", "mode": "single_paper", "paper_ids": [paper_id]},
    ).json()

    members = client.get(f"/v1/projects/{project_id}/members", headers=auth_headers)
    matrices = client.get(f"/v1/projects/{project_id}/matrices", headers=auth_headers)
    sessions = client.get(f"/v1/projects/{project_id}/review-sessions", headers=auth_headers)

    assert members.status_code == 200, members.text
    assert matrices.status_code == 200, matrices.text
    assert sessions.status_code == 200, sessions.text
    assert members.json()["items"][0]["role"] == "owner"
    assert [item["id"] for item in matrices.json()["items"]] == [matrix["id"]]
    assert matrices.json()["items"][0]["cells"]
    assert [item["id"] for item in sessions.json()["items"]] == [session["id"]]


def test_activity_filters_by_target_and_graph_route_is_registered(
    client: TestClient,
    auth_headers: dict,
    project_id: str,
    paper_id: str,
):
    matrix = client.post(
        f"/v1/projects/{project_id}/matrices",
        headers=auth_headers,
        json={"name": "Evidence matrix", "paper_ids": [paper_id]},
    ).json()

    activity = client.get(
        f"/v1/projects/{project_id}/activity",
        headers=auth_headers,
        params={"target_id": matrix["id"]},
    )
    graph = client.get(f"/v1/projects/{project_id}/graph", headers=auth_headers)

    assert activity.status_code == 200, activity.text
    assert [item["action"] for item in activity.json()["items"]] == ["matrix.created"]
    assert graph.status_code == 200, graph.text
    assert graph.json() == {"nodes": [], "edges": []}


def test_discovery_hides_resources_from_non_members(
    client: TestClient,
    auth_headers: dict,
    project_id: str,
):
    outsider = client.post(
        "/v1/auth/demo-login", json={"member_id": "user_zhou"}
    ).json()
    headers = {"Authorization": f"Bearer {outsider['access_token']}"}

    for suffix in ("members", "matrices", "review-sessions", "activity", "graph"):
        response = client.get(f"/v1/projects/{project_id}/{suffix}", headers=headers)
        assert response.status_code == 404, (suffix, response.text)
