import secrets
import string
from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.links.models import Link
from src.links.schemas import LinkOut


def generate_code(length: int = 6) -> str:
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))


def make_link_out(link: Link, base_url: str) -> LinkOut:
    return LinkOut(
        short_code=link.short_code,
        short_url=f"{base_url}/{link.short_code}",
        original_url=link.original_url,
        created_at=link.created_at,
        expires_at=link.expires_at,
        click_count=link.click_count,
        last_used_at=link.last_used_at,
    )


async def create_link(
    db: AsyncSession,
    original_url: str,
    custom_alias: str | None,
    expires_at: datetime | None,
    user_id: int | None = None,
) -> Link:
    if custom_alias:
        existing = await db.execute(select(Link).where(Link.short_code == custom_alias))
        if existing.scalar_one_or_none():
            raise HTTPException(status_code=400, detail="Alias already in use")
        short_code = custom_alias
    else:
        while True:
            short_code = generate_code()
            existing = await db.execute(select(Link).where(Link.short_code == short_code))
            if not existing.scalar_one_or_none():
                break

    link = Link(
        original_url=original_url,
        short_code=short_code,
        expires_at=expires_at,
        user_id=user_id,
    )
    db.add(link)
    await db.commit()
    await db.refresh(link)
    return link


async def increment_click(short_code: str, db: AsyncSession):
    result = await db.execute(select(Link).where(Link.short_code == short_code))
    link = result.scalar_one_or_none()
    if link:
        link.click_count += 1
        link.last_used_at = datetime.now(UTC)
        await db.commit()


async def search_links(db: AsyncSession, original_url: str) -> list[Link]:
    now = datetime.now(UTC)
    result = await db.execute(
        select(Link).where(
            Link.original_url == original_url,
            Link.is_deleted.is_(False),
            (Link.expires_at.is_(None)) | (Link.expires_at > now),
        )
    )
    return list(result.scalars().all())
