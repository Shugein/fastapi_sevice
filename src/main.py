from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi

from src.auth.router import router as auth_router
from src.cache.client import close_redis, init_redis
from src.links.router import router as links_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_redis()
    yield
    await close_redis()


app = FastAPI(
    title="URL Shortener",
    description=(
        "Сервис сокращения ссылок на FastAPI + PostgreSQL + Redis.\n\n"
        "## Авторизация\n"
        "Получите токен через **POST /login**, затем нажмите **Authorize** и вставьте токен.\n\n"
        "## Кэширование\n"
        "- `GET /{short_code}` — кэш в Redis на **1 час**\n"
        "- `GET /links/{short_code}/stats` — кэш на **5 минут**\n"
        "- При `DELETE` / `PUT` кэш инвалидируется автоматически"
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(auth_router)
app.include_router(links_router)


def custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema
    schema = get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        routes=app.routes,
    )
    schema.setdefault("components", {}).setdefault("securitySchemes", {})["BearerAuth"] = {
        "type": "http",
        "scheme": "bearer",
        "bearerFormat": "JWT",
    }
    app.openapi_schema = schema
    return schema


app.openapi = custom_openapi
