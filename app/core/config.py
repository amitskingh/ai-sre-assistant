"""
Application settings.

This is the ONLY place that reads environment variables. Every other module
calls get_settings() instead of touching os.environ directly, so all config
lives in one place.

Where values come from:
    .env  --(docker compose `env_file`)-->  container environment  -->  Settings()
Python never opens the .env file itself; Docker injects it as env vars.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # BaseSettings is a Pydantic model that fills its fields from environment
    # variables (case-insensitive): `database_url` <- DATABASE_URL.
    #
    # extra="ignore": the container has many unrelated env vars (PATH, HOSTNAME,
    # POSTGRES_PASSWORD...). Ignore anything that isn't declared below.
    model_config = SettingsConfigDict(extra="ignore")

    # Required (no default). If DATABASE_URL is missing, Settings() raises a
    # ValidationError at startup -> fail fast with a clear message instead of a
    # confusing connection error later inside some request.
    database_url: str


@lru_cache
def get_settings() -> Settings:
    """
    Return the single, cached Settings instance.

    - lru_cache: env is read and validated once, on the first call; later calls
      return the same object.
    - Shared by the FastAPI app AND Alembic's env.py -> one source of truth.
    - Easy to reset in tests: get_settings.cache_clear().
    """
    return Settings()
