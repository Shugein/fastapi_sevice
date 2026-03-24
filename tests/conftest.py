import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool
from unittest.mock import patch

from src.database import Base, get_db
from src.main import app

# Импорт моделей необходим, чтобы они зарегистрировались в Base.metadata
from src.auth.models import User  # noqa: F401
from src.links.models import Link  # noqa: F401


@pytest_asyncio.fixture
async def async_engine():
    """
    In-memory SQLite с StaticPool.
    StaticPool обязателен: без него каждое соединение создаёт новую БД,
    и данные теряются между запросами внутри одного теста.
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


@pytest_asyncio.fixture
async def client(async_engine):
    """
    HTTP-клиент для тестирования API через ASGI transport (без реального сервера).

    - get_db переопределяется через dependency_overrides → тестовая SQLite-сессия.
    - init_redis / close_redis подменяются no-op, чтобы не требовался Redis.
    - follow_redirects=False: тесты редиректа проверяют сам 302, а не конечный ответ.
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


@pytest_asyncio.fixture
async def registered_user(client: AsyncClient) -> dict:
    resp = await client.post("/register", json={
        "username": "testuser",
        "email": "test@example.com",
        "password": "secret123",
    })
    assert resp.status_code == 201
    return resp.json()


@pytest_asyncio.fixture
async def auth_headers(client: AsyncClient, registered_user: dict) -> dict:
    resp = await client.post("/login", data={
        "username": "testuser",
        "password": "secret123",
    })
    assert resp.status_code == 200
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest_asyncio.fixture
async def test_link(client: AsyncClient, auth_headers: dict) -> dict:
    resp = await client.post("/links/shorten", json={
        "original_url": "https://example.com",
    }, headers=auth_headers)
    assert resp.status_code == 201
    return resp.json()
