from pydantic import field_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    APP_BASE_URL: str = "http://localhost:8080"
    DATABASE_URL: str = "sqlite+aiosqlite:///./shortener.db"
    REDIS_URL: str | None = None
    LOG_SQL: bool = False

    @field_validator("DATABASE_URL")
    @classmethod
    def fix_postgres_scheme(cls, v: str) -> str:
        # Render отдаёт postgresql:// — asyncpg требует postgresql+asyncpg://
        if v.startswith("postgresql://"):
            return v.replace("postgresql://", "postgresql+asyncpg://", 1)
        return v

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
