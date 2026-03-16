import json
from datetime import UTC, datetime

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.dependencies import get_current_user, get_optional_user
from src.auth.models import User
from src.cache.client import cache_delete, cache_get, cache_set
from src.config import settings
from src.database import get_db
from src.links.dependencies import valid_link
from src.links.models import Link
from src.links.schemas import LinkCreate, LinkOut, LinkStats, LinkUpdate
from src.links.service import create_link, increment_click, make_link_out, search_links

router = APIRouter(tags=["links"])


@router.post("/links/shorten", response_model=LinkOut, status_code=201, summary="Сократить ссылку")
async def shorten_link(
    body: LinkCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
):
    link = await create_link(
        db=db,
        original_url=str(body.original_url),
        custom_alias=body.custom_alias,
        expires_at=body.expires_at,
        user_id=current_user.id if current_user else None,
    )
    return make_link_out(link, settings.APP_BASE_URL)


@router.get("/links/search", response_model=list[LinkOut], summary="Поиск по оригинальному URL")
async def search_links_endpoint(
    original_url: str = Query(...),
    db: AsyncSession = Depends(get_db),
):
    links = await search_links(db, original_url)
    return [make_link_out(l, settings.APP_BASE_URL) for l in links]


@router.get(
    "/links/{short_code}/stats",
    response_model=LinkStats,
    summary="Статистика по ссылке",
    description="Кэшируется в Redis на 5 минут.",
)
async def get_stats(link: Link = Depends(valid_link)):
    cached = await cache_get(f"stats:{link.short_code}")
    if cached:
        return json.loads(cached)

    stats = LinkStats.model_validate(link)
    await cache_set(f"stats:{link.short_code}", stats.model_dump_json(), ttl=300)
    return stats


@router.put("/links/{short_code}", response_model=LinkOut, summary="Обновить оригинальный URL")
async def update_link(
    body: LinkUpdate,
    link: Link = Depends(valid_link),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if link.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not your link")

    link.original_url = str(body.original_url)
    await db.commit()
    await db.refresh(link)
    await cache_delete(f"link:{link.short_code}")
    await cache_delete(f"stats:{link.short_code}")
    return make_link_out(link, settings.APP_BASE_URL)


@router.delete("/links/{short_code}", status_code=204, summary="Удалить ссылку")
async def delete_link(
    link: Link = Depends(valid_link),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if link.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not your link")

    link.is_deleted = True
    await db.commit()
    await cache_delete(f"link:{link.short_code}")
    await cache_delete(f"stats:{link.short_code}")


@router.get(
    "/{short_code}",
    response_class=RedirectResponse,
    summary="Редирект по короткой ссылке",
    description="Перенаправляет на оригинальный URL. Кэшируется в Redis на 1 час.",
)
async def redirect(
    background_tasks: BackgroundTasks,
    link: Link = Depends(valid_link),
    db: AsyncSession = Depends(get_db),
):
    if link.expires_at and link.expires_at.replace(tzinfo=UTC) < datetime.now(UTC):
        await cache_delete(f"link:{link.short_code}")
        raise HTTPException(status_code=410, detail="Link has expired")

    cached_url = await cache_get(f"link:{link.short_code}")
    if cached_url:
        background_tasks.add_task(increment_click, link.short_code, db)
        return RedirectResponse(url=cached_url, status_code=302)

    link.click_count += 1
    link.last_used_at = datetime.now(UTC)
    await db.commit()
    await cache_set(f"link:{link.short_code}", link.original_url, ttl=3600)
    return RedirectResponse(url=link.original_url, status_code=302)
