"""后端测试公共夹具。

所有夹具只使用临时 SQLite 文件与虚构数据，不读取正式数据、不调用外部服务。
"""

from __future__ import annotations

import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from alembic import command

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.config import Settings
from app.db.session import create_db_engine
from app.main import create_app


def alembic_config(database_url: str) -> Config:
    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    # ConfigParser 会把 % 当作插值符号，这里按 Alembic 约定转义。
    config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
    return config


@pytest.fixture
def database_url(tmp_path: Path) -> str:
    """包含中文和空格的临时 SQLite 路径，验证 Windows 路径兼容。"""

    database_path = tmp_path / "中文 路径" / "回声 测试.db"
    database_path.parent.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{database_path.as_posix()}"


@pytest.fixture
def migrated_database_url(database_url: str) -> str:
    command.upgrade(alembic_config(database_url), "head")
    return database_url


@pytest.fixture
def test_settings(migrated_database_url: str, tmp_path: Path) -> Settings:
    return Settings(
        environment="test",
        database_url=migrated_database_url,
        archive_storage_dir=str(tmp_path / "档案 存储"),
        cors_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    )


@pytest.fixture
def client(test_settings: Settings) -> Iterator[TestClient]:
    app = create_app(test_settings)
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def engine(migrated_database_url: str) -> Iterator[Engine]:
    db_engine = create_db_engine(migrated_database_url)
    try:
        yield db_engine
    finally:
        db_engine.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    with Session(engine) as db_session:
        yield db_session
