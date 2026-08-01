from functools import lru_cache
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    environment: Literal["development", "test", "production"] = "development"
    database_url: str = "postgresql+asyncpg://reliefpulse:change-me@localhost:5432/reliefpulse"
    redis_url: str = "redis://localhost:6379/0"
    secret_key: str = "development-only-secret-change-me-now"
    access_token_minutes: int = 30
    cors_origins: str = "http://localhost:3000"
    ai_provider: Literal["mock"] = "mock"

    @model_validator(mode="after")
    def validate_production(self) -> "Settings":
        if self.environment == "production":
            if len(self.secret_key) < 32 or "change-me" in self.secret_key:
                raise ValueError("Production SECRET_KEY must be a strong secret")
            if "change-me" in self.database_url:
                raise ValueError("Production DATABASE_URL cannot use example credentials")
        return self

    @property
    def allowed_origins(self) -> list[str]:
        return [value.strip() for value in self.cors_origins.split(",") if value.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
