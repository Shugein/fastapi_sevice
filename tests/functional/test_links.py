"""Функциональные тесты: CRUD ссылок, редирект, поиск, права доступа."""

from httpx import AsyncClient


# ── Создание ──────────────────────────────────────────────────────────────────

async def test_shorten_anonymous(client: AsyncClient):
    resp = await client.post("/links/shorten", json={"original_url": "https://google.com"})
    assert resp.status_code == 201
    data = resp.json()
    assert len(data["short_code"]) == 6
    assert data["click_count"] == 0


async def test_shorten_authenticated(client: AsyncClient, auth_headers: dict):
    resp = await client.post("/links/shorten", json={
        "original_url": "https://python.org",
    }, headers=auth_headers)
    assert resp.status_code == 201


async def test_shorten_custom_alias(client: AsyncClient):
    resp = await client.post("/links/shorten", json={
        "original_url": "https://fastapi.tiangolo.com",
        "custom_alias": "fastapi",
    })
    assert resp.status_code == 201
    assert resp.json()["short_code"] == "fastapi"


async def test_shorten_duplicate_alias(client: AsyncClient):
    payload = {"original_url": "https://example.com", "custom_alias": "myalias"}
    await client.post("/links/shorten", json=payload)
    assert (await client.post("/links/shorten", json=payload)).status_code == 400


async def test_shorten_invalid_url(client: AsyncClient):
    resp = await client.post("/links/shorten", json={"original_url": "not-a-url"})
    assert resp.status_code == 422


# ── Редирект ──────────────────────────────────────────────────────────────────

async def test_redirect_returns_302(client: AsyncClient, test_link: dict):
    """follow_redirects=False в клиенте позволяет проверить сам 302 и Location."""
    resp = await client.get(f"/{test_link['short_code']}")
    assert resp.status_code == 302
    assert "example.com" in resp.headers["location"]


async def test_redirect_not_found(client: AsyncClient):
    assert (await client.get("/nonexistent_code")).status_code == 404


async def test_redirect_increments_click_count(client: AsyncClient, test_link: dict):
    code = test_link["short_code"]
    await client.get(f"/{code}")
    stats = await client.get(f"/links/{code}/stats")
    assert stats.json()["click_count"] == 1


# ── Статистика ────────────────────────────────────────────────────────────────

async def test_stats_returns_correct_fields(client: AsyncClient, test_link: dict):
    resp = await client.get(f"/links/{test_link['short_code']}/stats")
    assert resp.status_code == 200
    for field in ("short_code", "click_count", "original_url", "created_at"):
        assert field in resp.json()


async def test_stats_not_found(client: AsyncClient):
    assert (await client.get("/links/zzz_fake/stats")).status_code == 404


# ── Поиск ─────────────────────────────────────────────────────────────────────

async def test_search_finds_existing_link(client: AsyncClient):
    """
    Pydantic нормализует URL: "https://search-test.com" → "https://search-test.com/"
    Поэтому берём сохранённый URL из ответа, а не передаём исходный.
    """
    create_resp = await client.post("/links/shorten", json={"original_url": "https://search-test.com"})
    saved_url = create_resp.json()["original_url"]
    resp = await client.get("/links/search", params={"original_url": saved_url})
    assert resp.status_code == 200
    assert len(resp.json()) >= 1


async def test_search_returns_empty_list_for_unknown_url(client: AsyncClient):
    resp = await client.get(
        "/links/search",
        params={"original_url": "https://totally-unknown-url.example.com"},
    )
    assert resp.status_code == 200
    assert resp.json() == []


# ── Обновление ────────────────────────────────────────────────────────────────

async def test_update_link_by_owner(client: AsyncClient, auth_headers: dict, test_link: dict):
    resp = await client.put(
        f"/links/{test_link['short_code']}",
        json={"original_url": "https://updated.example.com"},
        headers=auth_headers,
    )
    assert resp.status_code == 200
    assert "updated.example.com" in resp.json()["original_url"]


async def test_update_link_unauthenticated(client: AsyncClient, test_link: dict):
    resp = await client.put(
        f"/links/{test_link['short_code']}",
        json={"original_url": "https://new.example.com"},
    )
    assert resp.status_code == 401


async def test_update_link_by_another_user(client: AsyncClient, test_link: dict):
    """401 — не авторизован, 403 — авторизован, но нет прав на чужой ресурс."""
    await client.post("/register", json={
        "username": "other_user", "email": "other@example.com", "password": "otherpass123",
    })
    login = await client.post("/login", data={"username": "other_user", "password": "otherpass123"})
    other_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    resp = await client.put(
        f"/links/{test_link['short_code']}",
        json={"original_url": "https://hacked.com"},
        headers=other_headers,
    )
    assert resp.status_code == 403


# ── Удаление ──────────────────────────────────────────────────────────────────

async def test_delete_link_by_owner(client: AsyncClient, auth_headers: dict, test_link: dict):
    code = test_link["short_code"]
    assert (await client.delete(f"/links/{code}", headers=auth_headers)).status_code == 204
    # Soft delete: is_deleted=True — редирект возвращает 404
    assert (await client.get(f"/{code}")).status_code == 404


async def test_delete_link_unauthenticated(client: AsyncClient, test_link: dict):
    assert (await client.delete(f"/links/{test_link['short_code']}")).status_code == 401


async def test_delete_link_by_another_user(client: AsyncClient, test_link: dict):
    await client.post("/register", json={
        "username": "deleter", "email": "deleter@example.com", "password": "deletepass123",
    })
    login = await client.post("/login", data={"username": "deleter", "password": "deletepass123"})
    other_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert (await client.delete(f"/links/{test_link['short_code']}", headers=other_headers)).status_code == 403
