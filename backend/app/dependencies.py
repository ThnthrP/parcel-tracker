"""Wiring for FastAPI's Depends(), like providers in a NestJS module.

Tests replace get_db and get_redis with app.dependency_overrides.
"""

from functools import lru_cache

import redis
from fastapi import Depends
from sqlalchemy.orm import Session

from app.cache.parcel_cache import ParcelCache
from app.core.config import get_settings
from app.db.session import get_db
from app.repositories.parcel_repository import ParcelRepository
from app.services.parcel_service import ParcelService


@lru_cache
def get_redis() -> redis.Redis:
    # Short timeouts: if Redis is down, fall back to the DB quickly.
    return redis.Redis.from_url(get_settings().redis_url, socket_connect_timeout=1, socket_timeout=1)


def get_parcel_cache(client: redis.Redis = Depends(get_redis)) -> ParcelCache:
    return ParcelCache(client, get_settings().cache_ttl_seconds)


def get_parcel_service(
    db: Session = Depends(get_db), cache: ParcelCache = Depends(get_parcel_cache)
) -> ParcelService:
    return ParcelService(ParcelRepository(db), cache)
