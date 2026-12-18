"""检查 Node.js 与 npm 的最低版本，输出适合初学者阅读的中文结果。"""

from __future__ import annotations

import re
import shutil
import subprocess

MINIMUM = {
    "node": ((24, 15, 0), "24.15.0"),
    "npm": ((12, 2, 3), "12.2.3"),
}


def version_supported(command: str, version: tuple[int, int, int]) -> bool:
    """Node 25 不在前端依赖（jsdom/vitest/npm）的支持范围内，不能只比大小。"""

    minimum, _ = MINIMUM[command]
    if command == "node":
        return (version[0] == 24 and version >= minimum) or version[0] >= 26
    return version >= minimum


def version_of(command: str, display: str) -> tuple[int, int, int] | None:
    if shutil.which(command) is None:
        print(f"[错误] 没有找到 {display}。")
        return None
    try:
        completed = subprocess.run(
            [command, "--version"],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
            shell=False,
        )
    except OSError:
        # 在 Windows 上 .cmd 文件有时需要由 cmd.exe 解释。
        completed = subprocess.run(
            f"{command} --version",
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
            shell=True,
        )
    match = re.search(r"(\d+)\.(\d+)\.(\d+)", completed.stdout or "")
    if completed.returncode != 0 or match is None:
        print(f"[错误] 无法读取 {display} 的版本号，请重新安装。")
        return None
    return tuple(int(part) for part in match.groups())  # type: ignore[return-value]


def main() -> int:
    failed = False
    for command, display in (("node", "Node.js"), ("npm", "npm")):
        _, minimum_label = MINIMUM[command]
        version = version_of(command, display)
        if version is None:
            failed = True
            if command == "node":
                print(
                    "[提示] 请到 https://nodejs.org/ 安装 Node.js 24 LTS 或更新版本，"
                    "然后重新打开本窗口。"
                )
            else:
                print(
                    "[提示] 请重新安装 Node.js 24 LTS（会同时安装 npm），然后重新打开本窗口。"
                )
            continue
        label = ".".join(str(part) for part in version)
        if not version_supported(command, version):
            failed = True
            if command == "node":
                print(
                    f"[错误] Node.js 当前版本为 {label}；需要 Node.js 24 LTS（至少 {minimum_label}）"
                    "或 Node.js 26 及以上（Node.js 25 不在依赖支持范围）。"
                )
                print(
                    "[提示] 请到 https://nodejs.org/ 安装 Node.js 24 LTS 或 26+ 后重新打开本窗口。"
                )
            else:
                print(
                    f"[错误] {display} 当前版本为 {label}，需要 {minimum_label} 或更高版本。"
                )
                print("[提示] 请到 https://nodejs.org/ 安装新版后重新打开本窗口。")
        else:
            print(f"[正常] {display}：{label}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
