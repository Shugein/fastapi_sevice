"""
conftest.py — общие фикстуры для всех тестов.

Что такое фикстура?
    Фикстура (fixture) — переиспользуемый «строительный блок» теста.
    pytest автоматически передаёт их в тесты по имени параметра.
    Например, если тест принимает параметр `client` — pytest найдёт
    фикстуру с таким именем и вызовет её.

Почему отдельная тестовая БД?
    Тесты не должны трогать боевые данные. Мы заменяем PostgreSQL
    на SQLite в памяти (in-memory): она быстрая, не требует сервера,
    и автоматически исчезает после теста.

Почему мокируем Redis?
    Redis тоже внешний сервис. Но наш код уже умеет работать без него
    (cache_get / cache_set просто ничего не делают, если redis_client is None).
    Поэтому достаточно не инициализировать Redis при запуске приложения.
"""

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool
from unittest.mock import patch

from src.database import Base, get_db
from src.main import app

# Импортируем модели, чтобы они зарегистрировались в Base.metadata
# (SQLAlchemy узнаёт о таблицах только после импорта моделей)
from src.auth.models import User  # noqa: F401
from src.links.models import Link  # noqa: F401


# ── Инфраструктура: БД ────────────────────────────────────────────────────────

@pytest_asyncio.fixture
async def async_engine():
    """
    Создаёт чистую in-memory SQLite БД перед каждым тестом.

    StaticPool — пул с единственным постоянным соединением.
    Это критично для SQLite in-memory: без StaticPool каждое новое соединение
    создаёт НОВУЮ пустую БД, и данные теряются между запросами.
    """
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield engine

    await engine.dispose()


# ── Инфраструктура: HTTP-клиент ───────────────────────────────────────────────

@pytest_asyncio.fixture
async def client(async_engine):
    """
    Асинхронный HTTP-клиент для тестирования API.

    Как это работает:
    1. Создаём тестовую сессию SQLite.
    2. Переопределяем зависимость get_db через dependency_overrides —
       FastAPI вместо реального PostgreSQL будет использовать нашу SQLite.
    3. Патчим init_redis / close_redis, чтобы приложение не пыталось
       подключиться к Redis при старте.
    4. follow_redirects=False — важно для тестов редиректа:
       хотим видеть 302 и заголовок Location, а не конечный ответ.
    """
    TestSession = async_sessionmaker(async_engine, expire_on_commit=False)

    async def override_get_db():
        async with TestSession() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db

    async def noop():
        pass

    with patch("src.main.init_redis", noop), patch("src.main.close_redis", noop):
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
            follow_redirects=False,
        ) as ac:
            yield ac

    app.dependency_overrides.clear()


# ── Вспомогательные фикстуры ──────────────────────────────────────────────────

@pytest_asyncio.fixture
async def registered_user(client: AsyncClient) -> dict:
    """Регистрирует тестового пользователя и возвращает его данные."""
    resp = await client.post("/register", json={
        "username": "testuser",
        "email": "test@example.com",
        "password": "secret123",
    })
    assert resp.status_code == 201
    return resp.json()


@pytest_asyncio.fixture
async def auth_headers(client: AsyncClient, registered_user: dict) -> dict:
    """Логинится как testuser и возвращает заголовки Authorization."""
    resp = await client.post("/login", data={
        "username": "testuser",
        "password": "secret123",
    })
    assert resp.status_code == 200
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest_asyncio.fixture
async def test_link(client: AsyncClient, auth_headers: dict) -> dict:
    """Создаёт тестовую ссылку от имени авторизованного пользователя."""
    resp = await client.post("/links/shorten", json={
        "original_url": "https://example.com",
    }, headers=auth_headers)
    assert resp.status_code == 201
    return resp.json()
