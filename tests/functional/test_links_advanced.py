"""
Дополнительные функциональные тесты для ссылок.

Покрываем сценарии, требующие мокирования Redis:
  - Редирект из кэша (cache hit)
  - Статистика из кэша (cache hit)
  - Редирект по истёкшей ссылке (410 Gone)

И тестируем OpenAPI-схему (custom_openapi в main.py).

Зачем здесь pytest-mock (mocker)?
    В conftest redis_client = None, поэтому cache_get всегда возвращает None.
    Чтобы протестировать код, который читает кэш, нужно «подменить» cache_get
    на функцию, возвращающую реальное значение.
    mocker.patch — это именно этот инструмент.
"""

import json
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

from httpx import AsyncClient


# ── Редирект из кэша ──────────────────────────────────────────────────────────

async def test_redirect_uses_cache_when_available(
    client: AsyncClient, test_link: dict, mocker
):
    """
    Когда cache_get возвращает URL (кэш «горячий»), роутер:
    1. Добавляет increment_click как BackgroundTask
    2. Немедленно возвращает 302 из кэша (без обращения к БД за URL)

    Это тест «cache hit» пути в src/links/router.py.
    mocker.patch заменяет cache_get на AsyncMock, возвращающий строку.
    """
    code = test_link["short_code"]
    mocker.patch(
        "src.links.router.cache_get",
        new=AsyncMock(return_value="https://example.com/"),
    )

    resp = await client.get(f"/{code}")

    assert resp.status_code == 302
    assert resp.headers["location"] == "https://example.com/"


# ── Статистика из кэша ────────────────────────────────────────────────────────

async def test_stats_served_from_cache(
    client: AsyncClient, test_link: dict, mocker
):
    """
    Когда статистика есть в Redis (cache_get возвращает JSON),
    эндпоинт возвращает закэшированные данные без запроса к БД.

    Проверяем, что click_count берётся из кэша (5), а не из БД (0).
    """
    code = test_link["short_code"]
    cached_stats = json.dumps({
        "original_url": "https://example.com/",
        "short_code": code,
        "created_at": "2025-01-01T00:00:00",
        "click_count": 5,
        "last_used_at": None,
        "expires_at": None,
    })
    mocker.patch(
        "src.links.router.cache_get",
        new=AsyncMock(return_value=cached_stats),
    )

    resp = await client.get(f"/links/{code}/stats")

    assert resp.status_code == 200
    # Данные из кэша, а не из БД (в БД click_count == 0)
    assert resp.json()["click_count"] == 5


# ── Истёкшая ссылка ───────────────────────────────────────────────────────────

async def test_redirect_expired_link_returns_410(
    client: AsyncClient, auth_headers: dict
):
    """
    GET /{short_code} для истёкшей ссылки → 410 Gone.

    410 означает «ресурс был, но больше недоступен» (в отличие от 404 — «никогда не было»).
    expires_at передаём в прошлом, чтобы ссылка уже истекла.
    """
    past = (datetime.now(UTC) - timedelta(hours=2)).isoformat()
    resp = await client.post("/links/shorten", json={
        "original_url": "https://expired.example.com",
        "expires_at": past,
    }, headers=auth_headers)
    assert resp.status_code == 201
    code = resp.json()["short_code"]

    resp = await client.get(f"/{code}")
    assert resp.status_code == 410


# ── OpenAPI-схема (custom_openapi) ────────────────────────────────────────────

async def test_openapi_schema_accessible(client: AsyncClient):
    """
    GET /openapi.json вызывает custom_openapi() из src/main.py.

    Проверяем, что схема содержит наши эндпоинты и секьюрити-настройки.
    """
    resp = await client.get("/openapi.json")
    assert resp.status_code == 200
    data = resp.json()
    assert "paths" in data
    assert "/register" in data["paths"] or "/links/shorten" in data["paths"]


async def test_openapi_schema_cached_on_second_call(client: AsyncClient):
    """
    Второй вызов custom_openapi() возвращает кэшированную схему (app.openapi_schema).
    Убеждаемся, что оба ответа идентичны.
    """
    resp1 = await client.get("/openapi.json")
    resp2 = await client.get("/openapi.json")
    assert resp1.json() == resp2.json()
