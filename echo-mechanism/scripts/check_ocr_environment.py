"""Windows 本地 OCR 配置检查（不识别真实档案、不调用任何 API、不读取 Key 值）。"""

from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
worker = BACKEND / "app" / "services" / "ocr" / "local_worker.py"
configured_python = os.environ.get("ECHO_OCR_LOCAL_PYTHON", "").strip()
python_path = (
    Path(configured_python).expanduser()
    if configured_python
    else BACKEND
    / ".ocr-venv"
    / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
)


def main() -> int:
    print("操作系统：", platform.platform())
    print("检查用 Python：", sys.version.split()[0], sys.executable)
    print("固定 OCR worker：", "存在" if worker.is_file() else "缺失")
    print("独立 OCR Python：", python_path, "存在" if python_path.is_file() else "缺失")
    print(
        "独立环境由 ECHO_OCR_LOCAL_PYTHON 指定"
        if configured_python
        else "独立环境位置：backend/.ocr-venv（默认）"
    )
    ok = worker.is_file() and python_path.is_file()
    if python_path.is_file():
        probe = subprocess.run(
            [
                str(python_path),
                "-c",
                "import rapidocr,onnxruntime,importlib.metadata as m; print('rapidocr='+m.version('rapidocr')); print('onnxruntime='+m.version('onnxruntime')); print('providers='+','.join(onnxruntime.get_available_providers())); print('numpy='+__import__('numpy').__version__); print('cv2='+__import__('cv2').__version__)",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
            check=False,
        )
        print(probe.stdout.strip() or "（OCR 依赖导入无输出）")
        if probe.returncode != 0:
            print(
                "OCR 依赖检查失败：请重新运行 scripts\\setup_ocr_windows.bat",
                file=sys.stderr,
            )
            ok = False
        models = (
            python_path.parent.parent / "Lib" / "site-packages" / "rapidocr" / "models"
        )
        if models.is_dir():
            print(
                "内置 ONNX 模型：",
                ", ".join(
                    f"{item.name} ({item.stat().st_size / 1024 / 1024:.1f} MiB)"
                    for item in sorted(models.glob("*.onnx"))
                )
                or "未找到",
            )
    print(
        "外部 OCR 开关 ECHO_OCR_ENABLE_EXTERNAL：",
        os.environ.get("ECHO_OCR_ENABLE_EXTERNAL", "false"),
    )
    for name in ("ECHO_OCR_QWEN_API_KEY", "ECHO_OCR_GLM_API_KEY"):
        print(f"{name}：", "已设置（值不显示）" if os.environ.get(name) else "未设置")
    # 补充：仅检查本机 Ollama 是否存在/已有哪些模型名；不执行 pull，不下载任何模型。
    ollama = shutil.which("ollama")
    print(
        "Ollama CLI：",
        ollama or "未找到（R4-OCR-1A 补充推荐，尚未安装时本地视觉模型不可用）",
    )
    if ollama:
        version = subprocess.run(
            [ollama, "--version"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
            check=False,
        )
        print(
            "Ollama 版本：", (version.stdout or version.stderr).strip()[:200] or "未知"
        )
    ollama_base = os.environ.get(
        "ECHO_OCR_OLLAMA_BASE_URL", "http://127.0.0.1:11434"
    ).rstrip("/")
    target_model = os.environ.get(
        "ECHO_OCR_OLLAMA_MODEL", "qwen3-vl:4b-instruct-q4_K_M"
    )
    try:
        with urllib.request.urlopen(ollama_base + "/api/tags", timeout=1.0) as response:
            tags = json.loads(response.read().decode("utf-8", errors="replace"))
        names = [
            str(item.get("name") or item.get("model") or "")
            for item in tags.get("models", [])
            if isinstance(item, dict)
        ]
        print(
            f"Ollama 本机服务：可访问；已列出 {len(names)} 个模型；目标模型 {target_model}：{'已安装' if target_model in names else '未安装'}"
        )
    except (
        OSError,
        TimeoutError,
        ValueError,
        json.JSONDecodeError,
        urllib.error.URLError,
    ):
        print(f"Ollama 本机服务：未检测到（只探测 {ollama_base}，不自动下载模型）")
    print(
        "结论：",
        "本地 OCR worker 依赖可用；仍未验证手写效果。"
        if ok
        else "本地 OCR 未完整就绪，请阅读 docs\\R4-OCR-Windows安装教程.md。",
    )
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
