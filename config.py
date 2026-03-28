from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Database
    database_url: str = "sqlite:///./expenses.db"

    # Security / JWT
    secret_key: str = "change-me-in-production"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 1440  # 24 hours

    # OpenAI
    openai_api_key: str | None = None
    openai_model: str = "gpt-4o"

    # Twilio WhatsApp
    twilio_account_sid: str | None = None
    twilio_auth_token: str | None = None
    twilio_whatsapp_from: str = "whatsapp:+14155238886"  # Twilio sandbox default

    # Scheduler (America/Toronto timezone)
    daily_check_hour: int = 9
    daily_check_minute: int = 0

    # File uploads
    max_upload_mb: int = 20
    upload_dir: str = "./uploads"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
