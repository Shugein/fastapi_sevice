from datetime import datetime

from pydantic import AnyHttpUrl, Field

from src.models import AppModel


class LinkCreate(AppModel):
    original_url: AnyHttpUrl
    custom_alias: str | None = Field(
        default=None,
        min_length=3,
        max_length=20,
        pattern=r"^[A-Za-z0-9_-]+$",
    )
    expires_at: datetime | None = Field(
        default=None,
        description="Срок действия (UTC). Если не указан — ссылка живёт вечно.",
        examples=["2026-12-31T23:59:00Z"],
    )


class LinkUpdate(AppModel):
    original_url: AnyHttpUrl


class LinkOut(AppModel):
    short_code: str
    short_url: str
    original_url: str
    created_at: datetime
    expires_at: datetime | None
    click_count: int
    last_used_at: datetime | None


class LinkStats(AppModel):
    original_url: str
    short_code: str
    created_at: datetime
    click_count: int
    last_used_at: datetime | None
    expires_at: datetime | None
