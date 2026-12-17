from pathlib import Path
from unittest.mock import MagicMock

import pytest
import sqlalchemy
from alembic import command
from alembic.config import Config

from app.core.config import get_settings


@pytest.mark.parametrize(
    ("raw_url", "expected_url"),
    [
        (
            "postgres://stillroom_user:s3cr3t@pg.render.internal:5432/stillroom_db?sslmode=require",
            "postgresql+psycopg://stillroom_user:s3cr3t@pg.render.internal:5432/stillroom_db?sslmode=require",
        ),
        (
            "postgresql://stillroom_user:s3cr3t@pg.render.internal:5432/stillroom_db?sslmode=require&connect_timeout=10",
            "postgresql+psycopg://stillroom_user:s3cr3t@pg.render.internal:5432/stillroom_db?sslmode=require&connect_timeout=10",
        ),
        (
            "postgresql+psycopg://stillroom_user:s3cr3t@localhost:5433/stillroom?sslmode=disable",
            "postgresql+psycopg://stillroom_user:s3cr3t@localhost:5433/stillroom?sslmode=disable",
        ),
    ],
)
def test_alembic_online_migrations_use_psycopg3_for_managed_urls(
    monkeypatch: pytest.MonkeyPatch,
    raw_url: str,
    expected_url: str,
):
    captured_engines = []
    real_engine_from_config = sqlalchemy.engine_from_config

    def spy_engine_from_config(configuration, prefix="sqlalchemy.", **kwargs):
        engine = real_engine_from_config(configuration, prefix=prefix, **kwargs)
        captured_engines.append(engine)
        fake_connectable = MagicMock()
        fake_connectable.connect.return_value.__enter__.return_value = MagicMock()
        fake_connectable.connect.return_value.__exit__.return_value = False
        return fake_connectable

    monkeypatch.setenv("DATABASE_URL", raw_url)
    get_settings.cache_clear()
    monkeypatch.setattr(sqlalchemy, "engine_from_config", spy_engine_from_config)

    alembic_ini = Path(__file__).resolve().parents[2] / "alembic.ini"
    cfg = Config(str(alembic_ini))
    cfg.set_main_option("script_location", str(alembic_ini.parent / "alembic"))

    try:
        with monkeypatch.context() as inner:
            inner.setattr("alembic.context.configure", MagicMock())
            inner.setattr("alembic.context.begin_transaction", MagicMock())
            inner.setattr("alembic.context.run_migrations", MagicMock())
            command.upgrade(cfg, "head")
    finally:
        get_settings.cache_clear()

    assert len(captured_engines) == 1
    engine = captured_engines[0]
    try:
        assert engine.dialect.driver == "psycopg"
        assert engine.url.render_as_string(hide_password=False) == expected_url
    finally:
        engine.dispose()
