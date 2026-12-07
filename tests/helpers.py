def register(client, email="dev@example.com", password="S3curePassword123", **extra):
    payload = {"email": email, "password": password, **extra}
    return client.post("/api/v1/auth/register", json=payload)


def login(client, email="dev@example.com", password="S3curePassword123"):
    return client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )


def authenticated_headers(client, email="dev@example.com"):
    created = register(client, email=email)
    assert created.status_code == 201
    token_response = login(client, email=email)
    assert token_response.status_code == 200
    return {"Authorization": f"Bearer {token_response.json()['access_token']}"}
