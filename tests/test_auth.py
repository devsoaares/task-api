from tests.helpers import login, register


def test_register_login_and_read_current_user(client):
    created = register(client)

    assert created.status_code == 201
    assert created.json()["email"] == "dev@example.com"
    assert "password_hash" not in created.json()

    token_response = login(client)
    assert token_response.status_code == 200
    token = token_response.json()["access_token"]
    assert token_response.json()["token_type"] == "bearer"
    assert token_response.json()["expires_in"] > 0

    current = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert current.status_code == 200
    assert current.json()["id"] == created.json()["id"]


def test_duplicate_email_returns_problem_details(client):
    assert register(client).status_code == 201
    response = register(client, email="DEV@example.com")

    assert response.status_code == 409
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.json()["status"] == 409


def test_invalid_credentials_and_missing_bearer_are_401(client):
    register(client)
    bad_login = login(client, password="wrong-password")
    missing_token = client.get("/api/v1/auth/me")

    assert bad_login.status_code == 401
    assert missing_token.status_code == 401
    assert missing_token.headers["www-authenticate"] == "Bearer"


def test_register_validates_email_and_password(client):
    response = client.post(
        "/api/v1/auth/register",
        json={"email": "nao-e-email", "password": "curta"},
    )

    assert response.status_code == 422
    body = response.json()
    assert body["type"] == "about:blank"
    assert body["status"] == 422
    assert "errors" in body
    assert "curta" not in response.text

    extra_field = register(client, email="other@example.com", is_admin=True)
    assert extra_field.status_code == 422


def test_invalid_token_is_401(client):
    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer invalid-token"},
    )

    assert response.status_code == 401


def test_expired_and_wrong_issuer_tokens_are_401(client):
    from datetime import UTC, datetime, timedelta
    from uuid import uuid4

    import jwt

    from app.core.config import get_settings

    settings = get_settings()
    secret = settings.jwt_secret_key.get_secret_value()
    now = datetime.now(UTC)
    tokens = [
        jwt.encode(
            {
                "sub": str(uuid4()),
                "iss": settings.jwt_issuer,
                "iat": now - timedelta(minutes=2),
                "exp": now - timedelta(minutes=1),
            },
            secret,
            algorithm="HS256",
        ),
        jwt.encode(
            {
                "sub": str(uuid4()),
                "iss": "other-issuer",
                "iat": now,
                "exp": now + timedelta(minutes=1),
            },
            secret,
            algorithm="HS256",
        ),
    ]

    for token in tokens:
        response = client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 401
