"""配置读取与安全默认值测试。"""

from pathlib import Path

import pytest
from pydantic import ValidationError

from app.core.config import PROJECT_ROOT, Settings
from app.db.session import create_db_engine


def test_default_database_is_independent_of_working_directory(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)
    settings = Settings(_env_file=None)

    assert settings.environment == "development"
    assert (
        settings.database_url
        == f"sqlite:///{(PROJECT_ROOT / 'data' / 'echo-mechanism.db').as_posix()}"
    )
    assert settings.database_url.startswith("sqlite:///")


def test_cors_origins_are_explicit_and_wildcards_are_rejected() -> None:
    valid = Settings(
        _env_file=None,
        cors_origins=["http://127.0.0.1:5173/", "https://echo.example.test"],
    )
    assert valid.cors_origins == ["http://127.0.0.1:5173", "https://echo.example.test"]

    with pytest.raises(ValidationError):
        Settings(_env_file=None, cors_origins=["*"])
    with pytest.raises(ValidationError):
        Settings(_env_file=None, database_url="   ")


def test_sqlite_foreign_keys_are_enabled_on_every_connection(tmp_path: Path) -> None:
    url = f"sqlite:///{(tmp_path / 'foreign keys.db').as_posix()}"
    db_engine = create_db_engine(url)
    try:
        with db_engine.connect() as first:
            assert first.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
        with db_engine.connect() as second:
            assert second.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
    finally:
        db_engine.dispose()
