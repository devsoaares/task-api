from fastapi.testclient import TestClient

from app.db.session import get_db
from app.main import create_app


def test_unknown_route_and_method_use_problem_details(client):
    missing = client.get("/route-that-does-not-exist")
    wrong_method = client.put("/api/v1/tasks")

    assert missing.status_code == 404
    assert wrong_method.status_code == 405
    for response in (missing, wrong_method):
        assert response.headers["content-type"].startswith("application/problem+json")
        assert response.json()["status"] == response.status_code
        assert response.json()["instance"]
    assert missing.json()["detail"] == "Rota não encontrada."
    assert wrong_method.json()["detail"] == "Método HTTP não permitido para esta rota."


def test_unexpected_exception_hides_internal_details():
    application = create_app()

    def broken_database():
        raise RuntimeError("private database credentials")

    application.dependency_overrides[get_db] = broken_database
    with TestClient(application, raise_server_exceptions=False) as client:
        response = client.get("/health")

    assert response.status_code == 500
    assert response.headers["content-type"].startswith("application/problem+json")
    assert "private database credentials" not in response.text
    assert "Traceback" not in response.text


def test_openapi_lists_expected_paths(client):
    schema = client.get("/openapi.json").json()
    expected = {
        "/health",
        "/api/v1/auth/register",
        "/api/v1/auth/login",
        "/api/v1/auth/me",
        "/api/v1/tasks",
        "/api/v1/tasks/{task_id}",
    }

    assert expected.issubset(schema["paths"])
