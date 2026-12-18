"""Test setup: SQLite in memory instead of PostgreSQL, fakeredis instead of Redis.

The tests need no running services, so they run anywhere with `pytest`.
"""

import fakeredis
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.session import Base, get_db
from app.dependencies import get_redis
from app.main import app


@pytest.fixture
def db_session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)()
    yield session
    session.close()
    engine.dispose()


@pytest.fixture
def redis_client():
    return fakeredis.FakeRedis()


@pytest.fixture
def client(db_session, redis_client):
    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_redis] = lambda: redis_client
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def create_parcel(client):
    counter = {"n": 0}

    def _create(**overrides):
        counter["n"] += 1
        body = {
            "tracking_number": f"TH{counter['n']:010d}",
            "sender_name": "Somchai Jaidee",
            "receiver_name": "Suda Rakdee",
            "destination": "Bangkok 10110",
            **overrides,
        }
        res = client.post("/parcels", json=body)
        assert res.status_code == 201, res.text
        return res.json()

    return _create


@pytest.fixture
def set_status(client):
    def _set(parcel_id: int, status: str):
        return client.patch(f"/parcels/{parcel_id}/status", json={"status": status})

    return _set
