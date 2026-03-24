"""
Функциональные тесты для работы со ссылками.

Покрываем все CRUD-операции и ключевые сценарии:
  POST   /links/shorten          — создание
  GET    /{short_code}           — редирект
  GET    /links/{code}/stats     — статистика
  GET    /links/search           — поиск
  PUT    /links/{short_code}     — обновление
  DELETE /links/{short_code}     — удаление

Также проверяем:
  - поведение при невалидных данных (400, 404, 422)
  - проверку прав доступа (401 — нет токена, 403 — чужая ссылка)
  - механизм редиректа (302 + заголовок Location)

Мокирование Redis:
  В conftest.py init_redis замокирован через unittest.mock.patch,
  так что redis_client остаётся None. Функции cache_get/cache_set/cache_delete
  при None просто ничего не делают — код продолжает работать, но без кэша.
  Это позволяет тестировать без запущенного Redis-сервера.
"""

from httpx import AsyncClient


# ── Создание ссылок ───────────────────────────────────────────────────────────

async def test_shorten_anonymous(client: AsyncClient):
    """Анонимный пользователь может сокращать ссылки → 201."""
    resp = await client.post("/links/shorten", json={
        "original_url": "https://google.com",
    })
    assert resp.status_code == 201
    data = resp.json()
    assert "short_code" in data
    assert "short_url" in data
    assert len(data["short_code"]) == 6
    assert data["click_count"] == 0


async def test_shorten_authenticated(client: AsyncClient, auth_headers: dict):
    """Авторизованный пользователь создаёт ссылку — она привязана к его аккаунту."""
    resp = await client.post("/links/shorten", json={
        "original_url": "https://python.org",
    }, headers=auth_headers)
    assert resp.status_code == 201
    assert resp.json()["short_code"]


async def test_shorten_custom_alias(client: AsyncClient):
    """Можно задать собственный short_code через custom_alias."""
    resp = await client.post("/links/shorten", json={
        "original_url": "https://fastapi.tiangolo.com",
        "custom_alias": "fastapi",
    })
    assert resp.status_code == 201
    assert resp.json()["short_code"] == "fastapi"


async def test_shorten_duplicate_alias(client: AsyncClient):
    """Повторный custom_alias → 400."""
    payload = {"original_url": "https://example.com", "custom_alias": "myalias"}
    await client.post("/links/shorten", json=payload)
    resp = await client.post("/links/shorten", json=payload)
    assert resp.status_code == 400


async def test_shorten_invalid_url(client: AsyncClient):
    """Невалидный URL → 422 (Pydantic AnyHttpUrl не принимает произвольные строки)."""
    resp = await client.post("/links/shorten", json={
        "original_url": "not-a-url",
    })
    assert resp.status_code == 422


# ── Редирект ─────────────────────────────────────────────────────────────────

async def test_redirect_returns_302(client: AsyncClient, test_link: dict):
    """
    GET /{short_code} должен вернуть 302 и заголовок Location.

    follow_redirects=False в клиенте (conftest) означает, что мы видим
    сам ответ 302, а не конечную страницу — это нужно для проверки редиректа.
    """
    code = test_link["short_code"]
    resp = await client.get(f"/{code}")
    assert resp.status_code == 302
    assert "example.com" in resp.headers["location"]


async def test_redirect_not_found(client: AsyncClient):
    """Несуществующий short_code → 404."""
    resp = await client.get("/nonexistent_code")
    assert resp.status_code == 404


async def test_redirect_increments_click_count(client: AsyncClient, test_link: dict):
    """
    После редиректа счётчик кликов должен увеличиться.

    Это интеграционная проверка: убеждаемся, что redirect → increment_click
    → commit → stats читают обновлённое значение из той же БД.
    """
    code = test_link["short_code"]
    assert test_link["click_count"] == 0

    await client.get(f"/{code}")

    stats = await client.get(f"/links/{code}/stats")
    assert stats.json()["click_count"] == 1


# ── Статистика ────────────────────────────────────────────────────────────────

async def test_stats_returns_correct_fields(client: AsyncClient, test_link: dict):
    """Статистика содержит все ожидаемые поля."""
    code = test_link["short_code"]
    resp = await client.get(f"/links/{code}/stats")
    assert resp.status_code == 200
    data = resp.json()
    assert "short_code" in data
    assert "click_count" in data
    assert "original_url" in data
    assert "created_at" in data


async def test_stats_not_found(client: AsyncClient):
    """Статистика несуществующего кода → 404."""
    resp = await client.get("/links/zzz_fake/stats")
    assert resp.status_code == 404


# ── Поиск ─────────────────────────────────────────────────────────────────────

async def test_search_finds_existing_link(client: AsyncClient):
    """
    Поиск по original_url возвращает ранее созданную ссылку.

    Важно: Pydantic (AnyHttpUrl) нормализует URL при создании ссылки,
    добавляя завершающий слэш: "https://search-test.com" → "https://search-test.com/"
    Поэтому ищем уже нормализованный вариант.
    """
    create_resp = await client.post("/links/shorten", json={"original_url": "https://search-test.com"})
    saved_url = create_resp.json()["original_url"]  # берём нормализованный URL из ответа

    resp = await client.get("/links/search", params={"original_url": saved_url})
    assert resp.status_code == 200
    assert len(resp.json()) >= 1


async def test_search_returns_empty_list_for_unknown_url(client: AsyncClient):
    """Поиск несуществующего URL возвращает пустой список (не 404)."""
    resp = await client.get(
        "/links/search",
        params={"original_url": "https://totally-unknown-url.example.com"},
    )
    assert resp.status_code == 200
    assert resp.json() == []


# ── Обновление ────────────────────────────────────────────────────────────────

async def test_update_link_by_owner(client: AsyncClient, auth_headers: dict, test_link: dict):
    """Владелец может изменить original_url → 200."""
    code = test_link["short_code"]
    resp = await client.put(
        f"/links/{code}",
        json={"original_url": "https://updated.example.com"},
        headers=auth_headers,
    )
    assert resp.status_code == 200
    assert "updated.example.com" in resp.json()["original_url"]


async def test_update_link_unauthenticated(client: AsyncClient, test_link: dict):
    """Попытка обновить ссылку без токена → 401."""
    code = test_link["short_code"]
    resp = await client.put(
        f"/links/{code}",
        json={"original_url": "https://new.example.com"},
    )
    assert resp.status_code == 401


async def test_update_link_by_another_user(client: AsyncClient, test_link: dict):
    """
    Попытка обновить чужую ссылку → 403 Forbidden.

    401 vs 403: 401 — «вы не авторизованы», 403 — «вы авторизованы, но прав нет».
    """
    # Регистрируем второго пользователя и логинимся под ним
    await client.post("/register", json={
        "username": "other_user",
        "email": "other@example.com",
        "password": "otherpass123",
    })
    login = await client.post("/login", data={
        "username": "other_user",
        "password": "otherpass123",
    })
    other_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    code = test_link["short_code"]
    resp = await client.put(
        f"/links/{code}",
        json={"original_url": "https://hacked.com"},
        headers=other_headers,
    )
    assert resp.status_code == 403


# ── Удаление ──────────────────────────────────────────────────────────────────

async def test_delete_link_by_owner(client: AsyncClient, auth_headers: dict, test_link: dict):
    """Владелец может удалить ссылку → 204. После удаления ссылка недоступна."""
    code = test_link["short_code"]

    resp = await client.delete(f"/links/{code}", headers=auth_headers)
    assert resp.status_code == 204

    # Soft delete: is_deleted=True, поэтому valid_link вернёт 404
    resp2 = await client.get(f"/{code}")
    assert resp2.status_code == 404


async def test_delete_link_unauthenticated(client: AsyncClient, test_link: dict):
    """Удаление без токена → 401."""
    code = test_link["short_code"]
    resp = await client.delete(f"/links/{code}")
    assert resp.status_code == 401


async def test_delete_link_by_another_user(client: AsyncClient, test_link: dict):
    """Удаление чужой ссылки → 403."""
    await client.post("/register", json={
        "username": "deleter",
        "email": "deleter@example.com",
        "password": "deletepass123",
    })
    login = await client.post("/login", data={
        "username": "deleter",
        "password": "deletepass123",
    })
    other_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    code = test_link["short_code"]
    resp = await client.delete(f"/links/{code}", headers=other_headers)
    assert resp.status_code == 403
