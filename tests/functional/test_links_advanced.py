"""
Функциональные тесты: cache hit, истёкшие ссылки, OpenAPI.

В conftest redis_client = None, поэтому cache_get всегда возвращает None.
Для тестирования cache-hit пути подменяем cache_get через mocker.patch (pytest-mock).
"""

import json
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

from httpx import AsyncClient


async def test_redirect_from_cache(client: AsyncClient, test_link: dict, mocker):
    """Cache hit: роутер возвращает 302 из Redis, не обращаясь к БД за URL."""
    mocker.patch(
        "src.links.router.cache_get",
        new=AsyncMock(return_value="https://example.com/"),
    )
    resp = await client.get(f"/{test_link['short_code']}")
    assert resp.status_code == 302
    assert resp.headers["location"] == "https://example.com/"


async def test_stats_from_cache(client: AsyncClient, test_link: dict, mocker):
    """Cache hit для статистики: click_count берётся из Redis (5), а не из БД (0)."""
    cached = json.dumps({
        "original_url": "https://example.com/",
        "short_code": test_link["short_code"],
        "created_at": "2025-01-01T00:00:00",
        "click_count": 5,
        "last_used_at": None,
        "expires_at": None,
    })
    mocker.patch("src.links.router.cache_get", new=AsyncMock(return_value=cached))

    resp = await client.get(f"/links/{test_link['short_code']}/stats")
    assert resp.status_code == 200
    assert resp.json()["click_count"] == 5


async def test_redirect_expired_link_returns_410(client: AsyncClient, auth_headers: dict):
    """410 Gone — ресурс существовал, но срок действия истёк."""
    past = (datetime.now(UTC) - timedelta(hours=2)).isoformat()
    resp = await client.post("/links/shorten", json={
        "original_url": "https://expired.example.com",
        "expires_at": past,
    }, headers=auth_headers)
    assert resp.status_code == 201

    assert (await client.get(f"/{resp.json()['short_code']}")).status_code == 410


async def test_openapi_schema(client: AsyncClient):
    resp = await client.get("/openapi.json")
    assert resp.status_code == 200
    assert "paths" in resp.json()


async def test_openapi_schema_is_cached(client: AsyncClient):
    """Второй вызов возвращает app.openapi_schema без пересборки."""
    resp1 = await client.get("/openapi.json")
    resp2 = await client.get("/openapi.json")
    assert resp1.json() == resp2.json()
