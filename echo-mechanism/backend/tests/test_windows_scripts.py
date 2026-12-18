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
