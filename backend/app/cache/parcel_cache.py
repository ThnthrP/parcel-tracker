"""Redis cache for GET /parcels/{id} (cache-aside).

Read:  try Redis -> on miss read the DB and store the result with a TTL.
Write: after a status change, delete the key so the next read gets fresh data.

If Redis is down, every method logs a warning and the API keeps working
straight from PostgreSQL: the cache must never break a request.
"""

import logging

import redis

from app.schemas.parcel import ParcelOut

logger = logging.getLogger(__name__)


def parcel_key(parcel_id: int) -> str:
    return f"parcel:{parcel_id}"


class ParcelCache:
    def __init__(self, client: redis.Redis, ttl_seconds: int):
        self.client = client
        self.ttl_seconds = ttl_seconds

    def get(self, parcel_id: int) -> ParcelOut | None:
        try:
            raw = self.client.get(parcel_key(parcel_id))
        except redis.RedisError as exc:
            logger.warning("Redis GET failed, reading from DB: %s", exc)
            return None
        return ParcelOut.model_validate_json(raw) if raw else None

    def set(self, parcel: ParcelOut) -> None:
        try:
            self.client.set(parcel_key(parcel.id), parcel.model_dump_json(), ex=self.ttl_seconds)
        except redis.RedisError as exc:
            logger.warning("Redis SET failed: %s", exc)

    def invalidate(self, parcel_id: int) -> None:
        try:
            self.client.delete(parcel_key(parcel_id))
        except redis.RedisError as exc:
            # The TTL still expires the stale entry later.
            logger.warning("Redis DELETE failed: %s", exc)

    def ping(self) -> bool:
        try:
            return bool(self.client.ping())
        except redis.RedisError:
            return False
