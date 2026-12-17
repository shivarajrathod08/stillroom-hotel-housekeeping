import pytest
from pydantic import ValidationError

from app.core.config import Settings, get_settings
from app.core.database import get_database_url, normalize_database_url


def test_settings_defaults_hotel_timezone_to_utc_and_validates_iana_zones():
    default_settings = Settings()
    assert default_settings.hotel_timezone == "UTC"

    eastern_settings = Settings(hotel_timezone="America/New_York")
    assert eastern_settings.hotel_timezone == "America/New_York"

    with pytest.raises(ValidationError):
        Settings(hotel_timezone="Invalid/Not_A_Timezone")


def test_normalize_database_url_ensures_psycopg_driver():
    assert (
        normalize_database_url(
            "postgres://user:pass@db.example:5432/stillroom?sslmode=require"
        )
        == "postgresql+psycopg://user:pass@db.example:5432/stillroom?sslmode=require"
    )
    assert (
        normalize_database_url(
            "postgresql://user:pass@db.example:5432/stillroom?sslmode=require&connect_timeout=10"
        )
        == "postgresql+psycopg://user:pass@db.example:5432/stillroom?sslmode=require&connect_timeout=10"
    )
    assert (
        normalize_database_url(
            "postgresql+psycopg://user:pass@localhost:5433/stillroom?sslmode=disable"
        )
        == "postgresql+psycopg://user:pass@localhost:5433/stillroom?sslmode=disable"
    )


def test_get_database_url_normalizes_configured_settings(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql://user:pass@db.example:5432/stillroom?sslmode=require",
    )
    get_settings.cache_clear()
    try:
        assert (
            get_database_url()
            == "postgresql+psycopg://user:pass@db.example:5432/stillroom?sslmode=require"
        )
    finally:
        get_settings.cache_clear()
