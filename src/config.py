from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    APP_BASE_URL: str = "http://localhost:8080"
    DATABASE_URL: str = "sqlite+aiosqlite:///./shortener.db"
    REDIS_URL: str | None = None
    LOG_SQL: bool = False

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
