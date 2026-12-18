"""Redis cache behaviour for GET /parcels/{id}."""

import redis

from app.cache.parcel_cache import parcel_key
from app.dependencies import get_redis
from app.main import app


def test_first_get_is_miss_then_hit(client, create_parcel, redis_client):
    p = create_parcel()
    first = client.get(f"/parcels/{p['id']}")
    second = client.get(f"/parcels/{p['id']}")
    assert first.headers["X-Cache"] == "MISS"
    assert second.headers["X-Cache"] == "HIT"
    assert second.json() == first.json()
    assert redis_client.ttl(parcel_key(p["id"])) > 0  # stored with a TTL


def test_status_change_clears_cache(client, create_parcel, set_status, redis_client):
    p = create_parcel()
    client.get(f"/parcels/{p['id']}")  # fill the cache
    assert redis_client.exists(parcel_key(p["id"]))

    set_status(p["id"], "PACKED")
    assert not redis_client.exists(parcel_key(p["id"]))

    res = client.get(f"/parcels/{p['id']}")
    assert res.headers["X-Cache"] == "MISS"
    assert res.json()["status"] == "PACKED"  # never the stale PENDING


def test_rejected_status_change_keeps_cache(client, create_parcel, set_status, redis_client):
    p = create_parcel()
    client.get(f"/parcels/{p['id']}")
    assert set_status(p["id"], "DELIVERED").status_code == 409
    assert client.get(f"/parcels/{p['id']}").headers["X-Cache"] == "HIT"


def test_not_found_is_not_cached(client, redis_client):
    client.get("/parcels/12345")
    assert not redis_client.exists(parcel_key(12345))


class BrokenRedis:
    """Acts like a Redis server that is down."""

    def __getattr__(self, _name):
        def fail(*_args, **_kwargs):
            raise redis.ConnectionError("Redis is down")

        return fail


def test_api_still_works_when_redis_is_down(client, create_parcel, set_status):
    p = create_parcel()
    app.dependency_overrides[get_redis] = lambda: BrokenRedis()

    res = client.get(f"/parcels/{p['id']}")
    assert res.status_code == 200
    assert res.headers["X-Cache"] == "MISS"
    assert set_status(p["id"], "PACKED").status_code == 200
    assert client.get("/health").json()["redis"] == "unavailable"
