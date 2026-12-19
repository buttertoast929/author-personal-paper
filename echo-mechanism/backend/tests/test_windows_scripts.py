"""Windows 批处理入口的编码回归测试。"""

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = PROJECT_ROOT / "scripts"


def test_batch_files_are_ascii_only_with_crlf_line_endings() -> None:
    """cmd.exe 在中文代码页下解析 UTF-8 批处理会错位；入口必须纯 ASCII + CRLF。"""

    batch_files = sorted(SCRIPTS_DIR.glob("*.bat"))
    assert len(batch_files) == 7
    for batch_file in batch_files:
        content = batch_file.read_bytes()
        assert not content.startswith(b"\xef\xbb\xbf"), (
            f"{batch_file.name} 不能带 UTF-8 BOM"
        )
        assert content.isascii(), (
            f"{batch_file.name} 含有非 ASCII 字节，请把中文输出移到 Python 脚本"
        )
        assert b"\r\n" in content, f"{batch_file.name} 应使用 CRLF 行尾"
        assert b"\n" not in content.replace(b"\r\n", b""), (
            f"{batch_file.name} 含有孤立 LF"
        )


def test_chinese_messages_live_in_utf8_python_scripts() -> None:
    for filename in (
        "check_environment.py",
        "setup_windows.py",
        "start_windows.py",
        "backup_entry.py",
    ):
        content = (SCRIPTS_DIR / filename).read_bytes()
        assert not content.startswith(b"\xef\xbb\xbf")
        assert "回声机制".encode() in content


def test_requirements_lock_is_ascii_and_fully_pinned() -> None:
    """Fresh Python 3.11 venvs bundle pip 22.3.1, which reads requirements with cp936 on zh-CN Windows."""

    lock_file = PROJECT_ROOT / "backend" / "requirements.lock"
    content = lock_file.read_bytes()
    assert content.isascii(), (
        "requirements.lock 必须仅含 ASCII，避免旧 pip 在 GBK 下解码失败"
    )
    assert not content.startswith(b"\xef\xbb\xbf"), "requirements.lock 不能带 UTF-8 BOM"
    pins = [
        line
        for line in content.decode("ascii").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    assert len(pins) == 37
    assert all("==" in line and " " not in line for line in pins)


def test_windows_entry_scripts_enable_local_python_utf8_mode() -> None:
    """安装/启动/检查/备份入口必须在本进程 setlocal 内设置 UTF-8，不改系统环境。"""

    for filename in (
        "check_environment.bat",
        "setup_windows.bat",
        "start_windows.bat",
        "backup.bat",
        "_run_backend.bat",
        "_run_frontend.bat",
    ):
        text = (SCRIPTS_DIR / filename).read_text(encoding="ascii")
        normalized = text.lower()
        assert "setlocal" in normalized, filename
        assert 'set "pythonutf8=1"' in normalized, filename
        assert "setx " not in normalized, filename
        assert normalized.index("setlocal") < normalized.index('set "pythonutf8=1"')
        invocation = "%python_cmd%" if "%python_cmd%" in normalized else "%venv_py%"
        assert normalized.index('set "pythonutf8=1"') < normalized.index(invocation)


def test_setup_child_env_enables_utf8_without_changing_parent(monkeypatch) -> None:
    if str(SCRIPTS_DIR) not in sys.path:
        sys.path.insert(0, str(SCRIPTS_DIR))
    import os

    import setup_windows

    monkeypatch.delenv("PYTHONUTF8", raising=False)
    supplied = {
        key: value for key, value in os.environ.items() if key.upper() != "PYTHONUTF8"
    }
    supplied["CUSTOM"] = "1"
    result = setup_windows.run(
        [
            sys.executable,
            "-c",
            "import os,sys; assert os.environ.get('PYTHONUTF8')=='1'; assert os.environ.get('CUSTOM')=='1'",
        ],
        env=supplied,
    )
    assert result == 0
    assert supplied.get("CUSTOM") == "1"
    assert "PYTHONUTF8" not in supplied
    assert "PYTHONUTF8" not in os.environ


@pytest.mark.parametrize(
    ("command", "version", "supported"),
    [
        ("node", (24, 15, 0), True),
        ("node", (24, 40, 1), True),
        ("node", (26, 0, 0), True),
        ("node", (27, 1, 0), True),
        ("node", (24, 14, 9), False),
        ("node", (25, 0, 0), False),
        ("node", (23, 9, 0), False),
        ("npm", (12, 2, 3), True),
        ("npm", (12, 2, 2), False),
    ],
)
def test_node_version_gate_excludes_unsupported_node_25(
    command: str, version: tuple[int, int, int], supported: bool
) -> None:
    if str(SCRIPTS_DIR) not in sys.path:
        sys.path.insert(0, str(SCRIPTS_DIR))
    import check_versions

    assert check_versions.version_supported(command, version) is supported
