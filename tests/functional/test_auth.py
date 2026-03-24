"""Функциональные тесты: POST /register | POST /login | GET /users/me"""

from httpx import AsyncClient


async def test_register_success(client: AsyncClient):
    resp = await client.post("/register", json={
        "username": "alice",
        "email": "alice@example.com",
        "password": "password123",
    })
    assert resp.status_code == 201
    data = resp.json()
    assert data["username"] == "alice"
    assert data["email"] == "alice@example.com"
    assert "id" in data
    assert "password" not in data and "hashed_password" not in data


async def test_register_duplicate_username(client: AsyncClient):
    await client.post("/register", json={
        "username": "bob", "email": "bob@example.com", "password": "password123",
    })
    resp = await client.post("/register", json={
        "username": "bob", "email": "bob2@example.com", "password": "password123",
    })
    assert resp.status_code == 400
    assert "Username already taken" in resp.json()["detail"]


async def test_register_duplicate_email(client: AsyncClient):
    await client.post("/register", json={
        "username": "carol", "email": "carol@example.com", "password": "password123",
    })
    resp = await client.post("/register", json={
        "username": "carol2", "email": "carol@example.com", "password": "password123",
    })
    assert resp.status_code == 400
    assert "Email already registered" in resp.json()["detail"]


async def test_register_invalid_short_password(client: AsyncClient):
    """422 — тело запроса не проходит валидацию Pydantic до попадания в роутер."""
    resp = await client.post("/register", json={
        "username": "dave", "email": "dave@example.com", "password": "short",
    })
    assert resp.status_code == 422


async def test_register_invalid_email(client: AsyncClient):
    resp = await client.post("/register", json={
        "username": "eve", "email": "not-an-email", "password": "password123",
    })
    assert resp.status_code == 422


async def test_login_success(client: AsyncClient, registered_user: dict):
    resp = await client.post("/login", data={
        "username": "testuser", "password": "secret123",
    })
    assert resp.status_code == 200
    assert "access_token" in resp.json()
    assert resp.json()["token_type"] == "bearer"


async def test_login_wrong_password(client: AsyncClient, registered_user: dict):
    resp = await client.post("/login", data={
        "username": "testuser", "password": "wrong",
    })
    assert resp.status_code == 401


async def test_login_nonexistent_user(client: AsyncClient):
    """401, а не 404 — не раскрываем существование пользователя."""
    resp = await client.post("/login", data={"username": "ghost", "password": "pass"})
    assert resp.status_code == 401


async def test_get_me_authenticated(client: AsyncClient, auth_headers: dict):
    resp = await client.get("/users/me", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json()["username"] == "testuser"


async def test_get_me_unauthenticated(client: AsyncClient):
    assert (await client.get("/users/me")).status_code == 401


async def test_get_me_invalid_token(client: AsyncClient):
    resp = await client.get(
        "/users/me",
        headers={"Authorization": "Bearer invalid.token.value"},
    )
    assert resp.status_code == 401
