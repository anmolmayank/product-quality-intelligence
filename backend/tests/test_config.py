from pathlib import Path

import pytest

from app.core.config import PROJECT_ROOT, Settings, get_settings


def test_settings_defaults() -> None:
    settings = Settings(_env_file=None)

    assert settings.APP_NAME == "Product Quality Intelligence API"
    assert settings.APP_VERSION == "1.0.0"
    assert settings.APP_ENV == "development"
    assert settings.API_V1_PREFIX == "/api/v1"
    assert settings.DATABASE_URL == f"sqlite:///{PROJECT_ROOT / 'data' / 'pqi.db'}"
    assert settings.CORS_ORIGINS == ["http://localhost:5173"]


def test_settings_loads_environment_values(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")

    get_settings.cache_clear()
    settings = get_settings()

    assert settings.APP_ENV == "test"
    assert settings.CORS_ORIGINS == [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    get_settings.cache_clear()


def test_settings_loads_dotenv_file(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "APP_NAME=PQI Test API\n"
        "APP_VERSION=2.0.0\n"
        "APP_ENV=testing\n",
        encoding="utf-8",
    )

    settings = Settings(_env_file=env_file)

    assert settings.APP_NAME == "PQI Test API"
    assert settings.APP_VERSION == "2.0.0"
    assert settings.APP_ENV == "testing"


def test_get_settings_is_cached() -> None:
    get_settings.cache_clear()

    first = get_settings()
    second = get_settings()

    assert first is second

    get_settings.cache_clear()