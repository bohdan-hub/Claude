from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Налаштування застосунку. Значення читаються зі змінних оточення з префіксом DG_."""

    model_config = SettingsConfigDict(env_prefix="DG_", env_file=".env", extra="ignore")

    app_name: str = "Data Governance API"
    database_url: str = "postgresql+psycopg://dg:dg@localhost:5432/dg"
    cors_origins: list[str] = ["http://localhost:5173"]


@lru_cache
def get_settings() -> Settings:
    return Settings()
