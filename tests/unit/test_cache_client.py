"""
Юнит-тесты для src/cache/client.py.

В функциональных тестах redis_client = None, поэтому Redis-ветки не исполняются.
Здесь мокируем redis_client через AsyncMock, чтобы покрыть код с активным клиентом.
mocker.patch.object (pytest-mock) автоматически восстанавливает оригинал после теста.
"""

from unittest.mock import AsyncMock, patch

import src.cache.client as cache_module


async def test_cache_get_returns_none_without_client():
    with patch.object(cache_module, "redis_client", None):
        assert await cache_module.cache_get("key") is None


async def test_cache_get_calls_redis(mocker):
    mock_redis = AsyncMock()
    mock_redis.get.return_value = "cached_value"
    mocker.patch.object(cache_module, "redis_client", mock_redis)

    result = await cache_module.cache_get("my_key")

    assert result == "cached_value"
    mock_redis.get.assert_called_once_with("my_key")


async def test_cache_set_noop_without_client():
    with patch.object(cache_module, "redis_client", None):
        await cache_module.cache_set("key", "value", ttl=60)


async def test_cache_set_calls_redis_with_ttl(mocker):
    mock_redis = AsyncMock()
    mocker.patch.object(cache_module, "redis_client", mock_redis)

    await cache_module.cache_set("link:abc", "https://example.com", ttl=3600)

    mock_redis.set.assert_called_once_with("link:abc", "https://example.com", ex=3600)


async def test_cache_delete_noop_without_client():
    with patch.object(cache_module, "redis_client", None):
        await cache_module.cache_delete("key")


async def test_cache_delete_calls_redis(mocker):
    mock_redis = AsyncMock()
    mocker.patch.object(cache_module, "redis_client", mock_redis)

    await cache_module.cache_delete("stats:abc")

    mock_redis.delete.assert_called_once_with("stats:abc")


async def test_close_redis_noop_without_client():
    with patch.object(cache_module, "redis_client", None):
        await cache_module.close_redis()


async def test_close_redis_calls_aclose(mocker):
    mock_redis = AsyncMock()
    mocker.patch.object(cache_module, "redis_client", mock_redis)

    await cache_module.close_redis()

    mock_redis.aclose.assert_called_once()


async def test_init_redis_success():
    """
    Мокируем aioredis.from_url, чтобы не требовался реальный Redis.
    После теста восстанавливаем redis_client в finally, чтобы не сломать другие тесты.
    """
    mock_redis = AsyncMock()
    mock_redis.ping.return_value = True

    original_client = cache_module.redis_client
    try:
        with patch("src.cache.client.aioredis.from_url", return_value=mock_redis):
            await cache_module.init_redis()

        mock_redis.ping.assert_called_once()
        assert cache_module.redis_client is mock_redis
    finally:
        cache_module.redis_client = original_client
