"""
Функциональные тесты аутентификации.
Эндпоинты: POST /register  |  POST /login  |  GET /users/me

Чем функциональный тест отличается от юнит-теста?
────────────────────────────────────────────────
Юнит-тест: вызываем функцию hash_password("x") и проверяем результат.
           Никаких HTTP, никакой БД — только изолированная логика.

Функциональный: отправляем HTTP-запрос к реальному эндпоинту.
                Задействована вся цепочка: роутер → зависимости → БД.
                Тестируем поведение API "глазами пользователя".

Как мокируются зависимости?
───────────────────────────
В conftest.py через FastAPI dependency_overrides подменяем get_db
на тестовую SQLite-сессию. Redis мокируем через unittest.mock.patch.
Таким образом тесты изолированы от боевой инфраструктуры.
"""

from httpx import AsyncClient


# ── Регистрация ───────────────────────────────────────────────────────────────

async def test_register_success(client: AsyncClient):
    """Успешная регистрация → 201 и данные пользователя (без пароля)."""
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
    # Пароль не должен возвращаться — это уязвимость безопасности
    assert "password" not in data
    assert "hashed_password" not in data


async def test_register_duplicate_username(client: AsyncClient):
    """Повторная регистрация с тем же username → 400."""
    await client.post("/register", json={
        "username": "bob",
        "email": "bob@example.com",
        "password": "password123",
    })
    resp = await client.post("/register", json={
        "username": "bob",
        "email": "bob_other@example.com",
        "password": "password123",
    })
    assert resp.status_code == 400
    assert "Username already taken" in resp.json()["detail"]


async def test_register_duplicate_email(client: AsyncClient):
    """Повторная регистрация с тем же email → 400."""
    await client.post("/register", json={
        "username": "carol",
        "email": "carol@example.com",
        "password": "password123",
    })
    resp = await client.post("/register", json={
        "username": "carol2",
        "email": "carol@example.com",
        "password": "password123",
    })
    assert resp.status_code == 400
    assert "Email already registered" in resp.json()["detail"]


async def test_register_invalid_data_short_password(client: AsyncClient):
    """
    Пароль < 8 символов → 422 Unprocessable Entity.

    422 — FastAPI возвращает этот код, когда тело запроса не проходит
    валидацию Pydantic-схемы (ещё до попадания в роутер).
    """
    resp = await client.post("/register", json={
        "username": "dave",
        "email": "dave@example.com",
        "password": "short",
    })
    assert resp.status_code == 422


async def test_register_invalid_data_bad_email(client: AsyncClient):
    """Невалидный email → 422."""
    resp = await client.post("/register", json={
        "username": "eve",
        "email": "not-an-email",
        "password": "password123",
    })
    assert resp.status_code == 422


# ── Логин ─────────────────────────────────────────────────────────────────────

async def test_login_success(client: AsyncClient, registered_user: dict):
    """Успешный логин → 200 и JWT-токен."""
    resp = await client.post("/login", data={
        "username": "testuser",
        "password": "secret123",
    })
    assert resp.status_code == 200
    data = resp.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"


async def test_login_wrong_password(client: AsyncClient, registered_user: dict):
    """Неверный пароль → 401."""
    resp = await client.post("/login", data={
        "username": "testuser",
        "password": "wrong_password",
    })
    assert resp.status_code == 401


async def test_login_nonexistent_user(client: AsyncClient):
    """
    Несуществующий пользователь → 401, а не 404.

    Это намеренное поведение: не раскрываем, существует ли такой username
    (защита от перебора пользователей).
    """
    resp = await client.post("/login", data={
        "username": "ghost",
        "password": "somepassword",
    })
    assert resp.status_code == 401


# ── /users/me ─────────────────────────────────────────────────────────────────

async def test_get_me_authenticated(client: AsyncClient, auth_headers: dict):
    """Авторизованный запрос → 200 и профиль пользователя."""
    resp = await client.get("/users/me", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json()["username"] == "testuser"


async def test_get_me_unauthenticated(client: AsyncClient):
    """Без заголовка Authorization → 401."""
    resp = await client.get("/users/me")
    assert resp.status_code == 401


async def test_get_me_invalid_token(client: AsyncClient):
    """Невалидный токен → 401."""
    resp = await client.get(
        "/users/me",
        headers={"Authorization": "Bearer invalid.token.value"},
    )
    assert resp.status_code == 401
