"""
Юнит-тесты для src/cache/client.py

Зачем тестировать кэш изолированно?
    В функциональных тестах Redis отключён (redis_client = None).
    Код при None просто делает early-return — Redis-ветки не исполняются.
    Чтобы покрыть их, мокируем redis_client на AsyncMock-объект.

Что такое AsyncMock?
    Аналог MagicMock, но для async-функций.
    mock_redis.get("key") возвращает корутину, которую можно await.
    Без AsyncMock await mock.get(...) упадёт с ошибкой типа.

Зачем pytest-mock (mocker) вместо unittest.mock.patch?
    mocker.patch.object автоматически восстанавливает оригинал после теста.
    Не нужен try/finally или контекстный менеджер — всё чисто.
"""

from unittest.mock import AsyncMock, patch

import src.cache.client as cache_module


# ── cache_get ─────────────────────────────────────────────────────────────────

async def test_cache_get_returns_none_without_client():
    """Без Redis-клиента cache_get возвращает None — нет исключений."""
    with patch.object(cache_module, "redis_client", None):
        result = await cache_module.cache_get("any_key")
    assert result is None


async def test_cache_get_calls_redis_and_returns_value(mocker):
    """
    С активным клиентом cache_get вызывает redis_client.get(key).

    mocker.patch.object — это pytest-mock обёртка над unittest.mock.patch.
    Чище, чем with patch(...): потому что автоматически откатывается.
    """
    mock_redis = AsyncMock()
    mock_redis.get.return_value = "hello_world"
    mocker.patch.object(cache_module, "redis_client", mock_redis)

    result = await cache_module.cache_get("my_key")

    assert result == "hello_world"
    mock_redis.get.assert_called_once_with("my_key")


# ── cache_set ─────────────────────────────────────────────────────────────────

async def test_cache_set_noop_without_client():
    """Без Redis-клиента cache_set ничего не делает (нет исключений)."""
    with patch.object(cache_module, "redis_client", None):
        await cache_module.cache_set("key", "value", ttl=60)


async def test_cache_set_calls_redis_with_ttl(mocker):
    """cache_set передаёт ttl как параметр ex в redis.set."""
    mock_redis = AsyncMock()
    mocker.patch.object(cache_module, "redis_client", mock_redis)

    await cache_module.cache_set("link:abc", "https://example.com", ttl=3600)

    mock_redis.set.assert_called_once_with("link:abc", "https://example.com", ex=3600)


# ── cache_delete ──────────────────────────────────────────────────────────────

async def test_cache_delete_noop_without_client():
    """Без Redis-клиента cache_delete ничего не делает."""
    with patch.object(cache_module, "redis_client", None):
        await cache_module.cache_delete("key")


async def test_cache_delete_calls_redis_delete(mocker):
    """cache_delete вызывает redis_client.delete(key)."""
    mock_redis = AsyncMock()
    mocker.patch.object(cache_module, "redis_client", mock_redis)

    await cache_module.cache_delete("stats:abc")

    mock_redis.delete.assert_called_once_with("stats:abc")


# ── close_redis ───────────────────────────────────────────────────────────────

async def test_close_redis_noop_without_client():
    """close_redis ничего не делает, если клиент не инициализирован."""
    with patch.object(cache_module, "redis_client", None):
        await cache_module.close_redis()


async def test_close_redis_calls_aclose(mocker):
    """close_redis вызывает aclose() на клиенте — корректно закрывает соединение."""
    mock_redis = AsyncMock()
    mocker.patch.object(cache_module, "redis_client", mock_redis)

    await cache_module.close_redis()

    mock_redis.aclose.assert_called_once()


# ── init_redis ────────────────────────────────────────────────────────────────

async def test_init_redis_success():
    """
    init_redis подключается к Redis и устанавливает глобальный redis_client.

    Мокируем aioredis.from_url, чтобы не нужен был реальный Redis-сервер.
    Восстанавливаем redis_client в finally, чтобы не сломать другие тесты.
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
