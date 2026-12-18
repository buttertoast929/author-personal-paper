"""输出中文环境检查信息并调用 Node.js/npm 版本检查。"""

from __future__ import annotations

import platform

import check_versions


def main() -> int:
    print()
    print("=" * 50)
    print("  回声机制 · 基础环境检查")
    print("=" * 50)
    print()
    print(f"[正常] Python：{platform.python_version()}")

    if check_versions.main() != 0:
        print()
        print(
            "[未通过] 请先解决上面的问题，再重新运行 scripts\\check_environment.bat。"
        )
        print()
        return 1

    print()
    print("[通过] 基础环境符合要求。")
    print("下一步：运行 scripts\\setup_windows.bat 完成安装与数据库初始化。")
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
