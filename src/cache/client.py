import redis.asyncio as aioredis

from src.config import settings

redis_client: aioredis.Redis | None = None


async def init_redis():
    global redis_client
    if not settings.REDIS_URL:
        return
    try:
        client = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
        await client.ping()
        redis_client = client
    except Exception as e:
        print(f"Redis unavailable ({e}) — cache disabled")


async def close_redis():
    if redis_client:
        await redis_client.aclose()


async def cache_get(key: str) -> str | None:
    if redis_client is None:
        return None
    return await redis_client.get(key)


async def cache_set(key: str, value: str, ttl: int = 3600):
    if redis_client is None:
        return
    await redis_client.set(key, value, ex=ttl)


async def cache_delete(key: str):
    if redis_client is None:
        return
    await redis_client.delete(key)
