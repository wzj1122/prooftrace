from fastapi.testclient import TestClient


def test_create_matrix_and_update_cell(
    client: TestClient, auth_headers: dict, project_id: str, paper_id: str
):
    response = client.post(
        f"/v1/projects/{project_id}/matrices",
        headers=auth_headers,
        json={"name": "Literature matrix", "paper_ids": [paper_id]},
    )
    assert response.status_code == 201
    matrix = response.json()
    assert len(matrix["cells"]) == 5
    cell = matrix["cells"][0]

    response = client.patch(
        f"/v1/matrices/{matrix['id']}/cells/{cell['id']}",
        headers={**auth_headers, "If-Match": f'"{cell["version"]}"'},
        json={"value": "Updated", "status": "draft"},
    )
    assert response.status_code == 200
    assert response.json()["value"] == "Updated"
    assert response.json()["version"] == 2


def test_matrix_cell_rejects_stale_version(
    client: TestClient, auth_headers: dict, project_id: str, paper_id: str
):
    matrix = client.post(
        f"/v1/projects/{project_id}/matrices",
        headers=auth_headers,
        json={"name": "Literature matrix", "paper_ids": [paper_id]},
    ).json()
    cell = matrix["cells"][0]
    url = f"/v1/matrices/{matrix['id']}/cells/{cell['id']}"

    assert client.patch(
        url,
        headers={**auth_headers, "If-Match": "1"},
        json={"value": "first"},
    ).status_code == 200

    response = client.patch(
        url,
        headers={**auth_headers, "If-Match": "1"},
        json={"value": "stale"},
    )
    assert response.status_code == 409
    assert response.json()["code"] == "VERSION_CONFLICT"
