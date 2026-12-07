from tests.helpers import authenticated_headers


def test_task_crud_filter_and_pagination(client):
    headers = authenticated_headers(client)
    first = client.post(
        "/api/v1/tasks",
        headers=headers,
        json={
            "title": "  Estudar FastAPI  ",
            "description": "Ler documentação",
            "due_at": "2030-01-01T12:00:00Z",
        },
    )
    second = client.post(
        "/api/v1/tasks",
        headers=headers,
        json={"title": "Revisar testes"},
    )

    assert first.status_code == 201
    assert first.json()["title"] == "Estudar FastAPI"
    assert first.json()["completed"] is False
    assert first.json()["due_at"].endswith(("Z", "+00:00"))
    assert second.status_code == 201

    task_id = first.json()["id"]
    fetched = client.get(f"/api/v1/tasks/{task_id}", headers=headers)
    updated = client.patch(
        f"/api/v1/tasks/{task_id}",
        headers=headers,
        json={"completed": True, "description": None, "due_at": None},
    )
    completed = client.get("/api/v1/tasks?completed=true&limit=1&offset=0", headers=headers)
    uncompleted = client.get("/api/v1/tasks?completed=false", headers=headers)

    assert fetched.status_code == 200
    assert updated.status_code == 200
    assert updated.json()["completed"] is True
    assert updated.json()["description"] is None
    assert updated.json()["due_at"] is None
    assert completed.json()["total"] == 1
    assert len(completed.json()["items"]) == 1
    assert uncompleted.json()["total"] == 1
    second_page = client.get("/api/v1/tasks?limit=1&offset=1", headers=headers)
    assert second_page.json()["total"] == 2
    assert second_page.json()["items"][0]["id"] == first.json()["id"]
    assert client.get("/api/v1/tasks?limit=101", headers=headers).status_code == 422
    assert client.get("/api/v1/tasks?offset=-1", headers=headers).status_code == 422

    deleted = client.delete(f"/api/v1/tasks/{task_id}", headers=headers)
    missing = client.get(f"/api/v1/tasks/{task_id}", headers=headers)
    assert deleted.status_code == 204
    assert missing.status_code == 404


def test_task_endpoints_require_authentication(client):
    response = client.get("/api/v1/tasks")
    assert response.status_code == 401


def test_users_cannot_access_each_others_tasks(client):
    first_headers = authenticated_headers(client, email="one@example.com")
    second_headers = authenticated_headers(client, email="two@example.com")
    created = client.post(
        "/api/v1/tasks",
        headers=first_headers,
        json={"title": "Privada"},
    )
    task_id = created.json()["id"]

    assert client.get(f"/api/v1/tasks/{task_id}", headers=second_headers).status_code == 404
    assert client.patch(
        f"/api/v1/tasks/{task_id}",
        headers=second_headers,
        json={"completed": True},
    ).status_code == 404
    assert client.delete(f"/api/v1/tasks/{task_id}", headers=second_headers).status_code == 404
    assert client.get("/api/v1/tasks", headers=second_headers).json()["total"] == 0


def test_task_validation_and_empty_patch(client):
    headers = authenticated_headers(client)
    invalid_create = client.post(
        "/api/v1/tasks",
        headers=headers,
        json={"title": "   ", "due_at": "2030-01-01T12:00:00"},
    )
    created = client.post(
        "/api/v1/tasks",
        headers=headers,
        json={"title": "Validação"},
    )
    empty_patch = client.patch(
        f"/api/v1/tasks/{created.json()['id']}",
        headers=headers,
        json={},
    )

    assert invalid_create.status_code == 422
    assert client.post(
        "/api/v1/tasks",
        headers=headers,
        json={"title": "Ok", "completed": True},
    ).status_code == 422
    assert empty_patch.status_code == 422
    assert "input" not in invalid_create.json()
