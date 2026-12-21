from datetime import timedelta
from zoneinfo import ZoneInfo

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Core
    environment: str = "development"  # "production" turns on strict checks
    database_url: str = "sqlite:///./rbi.db"
    jwt_secret: str = "change-me"
    access_token_minutes: int = 30
    refresh_token_days: int = 30
    cors_origins: str = "http://localhost:8081,http://localhost:19006"

    # AI
    anthropic_api_key: str = ""
    ai_model: str = "claude-sonnet-5-5"
    web_search_tool: str = "web_search_20250305"
    daily_ai_upload_limit: int = 5  # PDFs per user per day (admin unlimited)

    # Uploads
    max_upload_mb: int = 15

    # Jobs
    enable_jobs: bool = True
    timezone: str = "Asia/Kolkata"

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.timezone)

    @property
    def access_ttl(self) -> timedelta:
        return timedelta(minutes=self.access_token_minutes)

    @property
    def refresh_ttl(self) -> timedelta:
        return timedelta(days=self.refresh_token_days)


settings = Settings()

if settings.environment == "production":
    if settings.jwt_secret == "change-me" or len(settings.jwt_secret) < 32:
        raise RuntimeError("Set a strong JWT_SECRET (32+ random characters) in production.")
    if settings.database_url.startswith("sqlite"):
        raise RuntimeError("Use Postgres (DATABASE_URL) in production.")
