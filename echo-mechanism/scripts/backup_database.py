"""用 SQLite 在线备份 API 创建一致性备份，并复制、校验档案图片副本。

只支持项目当前使用的 SQLite。PostgreSQL 正式部署请使用 pg_dump。
"""

from __future__ import annotations

import hashlib
import shutil
import sqlite3
import sys
import tempfile
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path, PurePosixPath

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parent
BACKEND_ROOT = ROOT / "backend"
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from sqlalchemy.engine import make_url


@dataclass(frozen=True)
class BackupResult:
    database: Path
    archive_files: Path | None


def _next_destination(backup_dir: Path) -> Path:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    destination = backup_dir / f"echo-mechanism-{stamp}.db"
    counter = 2
    while destination.exists():
        destination = backup_dir / f"echo-mechanism-{stamp}-{counter}.db"
        counter += 1
    return destination


def sqlite_path_from_url(database_url: str) -> Path:
    url = make_url(database_url)
    if url.get_backend_name() != "sqlite":
        raise ValueError(
            "backup.bat 当前只支持本地 SQLite；PostgreSQL 请按部署教程使用 pg_dump。"
        )
    if not url.database or url.database == ":memory:":
        raise ValueError("内存数据库无法用此脚本备份。")
    database_path = Path(url.database)
    if not database_path.is_absolute():
        database_path = (BACKEND_ROOT / database_path).resolve()
    return database_path


def backup_sqlite(database_url: str, backup_dir: Path) -> Path:
    source_path = sqlite_path_from_url(database_url)
    if not source_path.exists():
        raise FileNotFoundError(
            f"没有找到数据库文件：{source_path}。请先运行 setup_windows.bat 或 start_windows.bat。"
        )
    backup_dir.mkdir(parents=True, exist_ok=True)
    destination = _next_destination(backup_dir)

    try:
        with (
            closing(
                sqlite3.connect(f"{source_path.as_uri()}?mode=ro", uri=True, timeout=15)
            ) as source,
            closing(sqlite3.connect(destination)) as target,
        ):
            source.backup(target)
            integrity = target.execute("PRAGMA integrity_check").fetchone()
            if not integrity or integrity[0] != "ok":
                raise sqlite3.DatabaseError("备份文件未通过完整性校验")
            tables = target.execute(
                "SELECT count(*) FROM sqlite_master WHERE type = 'table' AND name = 'origins'"
            ).fetchone()
            if not tables or tables[0] != 1:
                raise sqlite3.DatabaseError("备份中缺少预期的核心数据表")
    except Exception:
        if destination.exists():
            destination.unlink()
        raise
    return destination


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def _backup_archive_assets(
    backup_file: Path, archive_storage_dir: Path, backup_dir: Path
) -> Path | None:
    """按备份库内的 archive_files 关联复制并校验受保护图片。

    没有档案图片时返回 None（兼容尚未使用阶段 4 的数据库）。只要有一行关联，
    任一图片缺失、越界、大小/SHA 不一致都会让整个备份失败，不留下“只有数据库”
    的半套备份误导恢复。复制到临时目录成功后再整目录改名。
    """

    with closing(sqlite3.connect(backup_file)) as connection:
        try:
            rows = connection.execute(
                "SELECT DISTINCT storage_key, sha256, size_bytes FROM archive_files"
            ).fetchall()
        except sqlite3.OperationalError as error:
            if "no such table" in str(error).lower():
                return None
            raise
    if not rows:
        return None

    root = archive_storage_dir.expanduser().resolve()
    if not root.is_dir():
        raise FileNotFoundError(
            f"数据库包含档案图片，但找不到档案存储目录：{root}。"
            "请确认 ECHO_ARCHIVE_STORAGE_DIR 与运行服务时一致。"
        )

    destination = backup_dir / f"{backup_file.stem}-archive_files"
    counter = 2
    while destination.exists():
        destination = backup_dir / f"{backup_file.stem}-archive_files-{counter}"
        counter += 1
    temp_dir = Path(tempfile.mkdtemp(prefix=".archive-backup-", dir=backup_dir))
    try:
        seen: set[str] = set()
        for storage_key, expected_sha, expected_size in rows:
            if not isinstance(storage_key, str) or not isinstance(expected_sha, str):
                raise TypeError("档案文件索引格式不正确，无法备份。")
            relative = PurePosixPath(storage_key)
            if (
                relative.is_absolute()
                or not relative.parts
                or any(
                    part in {"", ".", ".."} or ":" in part or "\\" in part
                    for part in relative.parts
                )
            ):
                raise ValueError("档案文件索引包含不安全的存储路径，备份已停止。")
            if storage_key in seen:
                continue
            seen.add(storage_key)
            source = (root / Path(*relative.parts)).resolve()
            if not source.is_relative_to(root) or not source.is_file():
                raise FileNotFoundError(
                    f"档案图片副本缺失或越出受保护目录：{storage_key}。备份已停止。"
                )
            if (
                source.stat().st_size != int(expected_size)
                or _sha256_file(source) != expected_sha
            ):
                raise ValueError(
                    f"档案图片副本与数据库记录不一致（大小或 SHA-256）：{storage_key}。备份已停止。"
                )
            target = temp_dir.joinpath(*relative.parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
            if (
                target.stat().st_size != int(expected_size)
                or _sha256_file(target) != expected_sha
            ):
                raise OSError(f"档案图片副本写入后校验失败：{storage_key}")
        temp_dir.replace(destination)
    finally:
        if temp_dir.exists():
            shutil.rmtree(temp_dir, ignore_errors=True)
    return destination


def create_backup(
    database_url: str, backup_dir: Path, archive_storage_dir: Path
) -> BackupResult:
    """创建自洽的数据库 + 受保护档案图片副本；任一步失败不留下半套备份。"""

    database_file = backup_sqlite(database_url, backup_dir)
    try:
        archive_files = _backup_archive_assets(
            database_file, archive_storage_dir, backup_dir
        )
    except Exception:
        database_file.unlink(missing_ok=True)
        raise
    return BackupResult(database=database_file, archive_files=archive_files)


def main() -> int:
    from app.core.config import get_settings

    backup_dir = ROOT / "backups"
    if len(sys.argv) >= 2:
        backup_dir = Path(sys.argv[1])
    try:
        settings = get_settings()
        result = create_backup(
            settings.database_url, backup_dir, Path(settings.archive_storage_dir)
        )
    except Exception as error:  # noqa: BLE001 - 命令行入口把备份异常转成中文提示和非零退出码
        print(f"[错误] 备份未完成：{error}", file=sys.stderr)
        return 1
    size_kib = result.database.stat().st_size / 1024
    print("[完成] 备份已保存并通过完整性校验。")
    print(f"数据库备份：{result.database}")
    print(f"文件大小：{size_kib:.1f} KiB")
    if result.archive_files is not None:
        print(f"档案图片副本：{result.archive_files}")
        print(
            "恢复时必须把数据库备份和这个图片目录一起恢复；缺一会导致档案图片无法读取。"
        )
    else:
        print("数据库中没有档案图片关联，无需另存图片副本。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
