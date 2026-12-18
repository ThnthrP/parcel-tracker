import logging

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.cache.parcel_cache import ParcelCache
from app.core.config import get_settings
from app.core.errors import register_error_handlers
from app.db.session import get_db
from app.dependencies import get_parcel_cache
from app.routers import parcels

logging.basicConfig(level=logging.INFO)

app = FastAPI(
    title="Mini Parcel & Status Tracker API",
    version="1.0.0",
    description="Create parcels, list them with paging and a status filter, and move them through "
    "PENDING → PACKED → SHIPPED → DELIVERED (or CANCELLED).",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origin_list,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Cache"],
)

register_error_handlers(app)
app.include_router(parcels.router)


@app.get("/health", tags=["health"], summary="Check the API, PostgreSQL and Redis")
def health(db: Session = Depends(get_db), cache: ParcelCache = Depends(get_parcel_cache)) -> dict:
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "ok", "redis": "ok" if cache.ping() else "unavailable"}
