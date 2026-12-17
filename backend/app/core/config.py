from functools import lru_cache
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = (
        "postgresql+psycopg://stillroom:stillroom_dev_password@localhost:5433/stillroom"
    )
    cors_origins: str = "http://localhost:5173"
    environment: str = "development"
    hotel_timezone: str = "UTC"
    llm_provider: str = "none"
    llm_api_key: str = ""
    llm_model: str = "gemini-2.5-flash"
    llm_timeout_seconds: float = 15.0
    llm_confidence_threshold: float = 0.7
    llm_gemini_base_url: str = "https://generativelanguage.googleapis.com/v1beta"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @field_validator("hotel_timezone")
    @classmethod
    def validate_hotel_timezone(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("HOTEL_TIMEZONE must not be empty.")
        try:
            ZoneInfo(cleaned)
        except ZoneInfoNotFoundError as exc:
            raise ValueError(f"Unknown IANA timezone: {cleaned}") from exc
        return cleaned

    @property
    def parsed_cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
