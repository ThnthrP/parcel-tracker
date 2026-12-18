from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """App settings, read from environment variables (see .env.example)."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://parcel:parcel@localhost:5432/parcel_db"
    redis_url: str = "redis://localhost:6379/0"

    # How long GET /parcels/{id} stays in Redis. PATCH removes the key right away,
    # so this TTL is only a safety net.
    cache_ttl_seconds: int = 300

    # Comma-separated list of origins allowed by CORS (the Vite dev server).
    cors_origins: str = "http://localhost:5173,http://localhost:3000"

    default_page_size: int = 10
    max_page_size: int = 100

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
