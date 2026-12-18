"""Windows 批处理入口的编码回归测试。"""

from pathlib import Path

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
