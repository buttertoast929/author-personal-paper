"""在独立 backend/.ocr-venv 安装固定版本 RapidOCR/onnxruntime，不改系统 PATH。"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
VENV = BACKEND / ".ocr-venv"
VENV_PYTHON = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
PINS = ("rapidocr==3.10.1", "onnxruntime==1.32.0")


def run(command: list[str]) -> int:
    print("运行：", subprocess.list2cmdline(command))
    return subprocess.run(command, check=False).returncode


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--index-url", default=os.environ.get("ECHO_OCR_PIP_INDEX_URL", "")
    )
    parser.add_argument(
        "--skip-install", action="store_true", help="只创建/检查环境，不执行 pip"
    )
    parser.add_argument(
        "--no-pause", action="store_true", help="由 .bat 传入，脚本本身无操作"
    )
    args = parser.parse_args()
    print("OCR 独立环境：", VENV)
    print(
        "说明：不修改系统 PATH、不安装到 Echo backend/.venv、不打包/提交模型或 venv。"
    )
    print("首次下载：RapidOCR 3.10.1 + onnxruntime 1.32.0 及其小型依赖。")
    print(
        "量级：约 150–300 MB 下载、约 320–500 MB 磁盘（依依赖版本略有差异）；模型随 wheel 提供，CPU 推理，建议可用内存 ≥ 1 GB。"
    )
    print("可设置 ECHO_OCR_PIP_INDEX_URL 使用自己的 PyPI 镜像；不会修改全局 pip 配置。")
    if not VENV_PYTHON.exists():
        VENV.parent.mkdir(parents=True, exist_ok=True)
        command = [sys.executable, "-m", "venv", str(VENV)]
        code = run(command)
        if code != 0:
            print("创建独立 OCR venv 失败。", file=sys.stderr)
            return code
    if not VENV_PYTHON.exists():
        print("未找到新建 OCR venv 的 Python。", file=sys.stderr)
        return 1
    if args.skip_install:
        return 0
    # 固定完全独立的依赖，避免系统/后端 venv 版本差异影响本地 OCR。
    requirement_args = list(PINS)
    command = [
        str(VENV_PYTHON),
        "-m",
        "pip",
        "install",
        "--disable-pip-version-check",
        "--no-warn-script-location",
        "--progress-bar",
        "off",
        "--timeout",
        "90",
        "--retries",
        "2",
    ]
    if args.index_url:
        command += ["--index-url", args.index_url]
    code = run([*command, *requirement_args])
    if code != 0:
        print(
            "OCR 依赖安装未完成；可重试本脚本或设置 ECHO_OCR_PIP_INDEX_URL。",
            file=sys.stderr,
        )
        return code
    return run([str(VENV_PYTHON), str(ROOT / "scripts" / "check_ocr_environment.py")])


if __name__ == "__main__":
    raise SystemExit(main())
