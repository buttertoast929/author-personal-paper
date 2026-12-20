"""本地 RapidOCR Provider：调用固定 worker 脚本的独立 .ocr-venv Python。"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

from app.core.config import BACKEND_ROOT, Settings
from app.services.ocr.base import OcrProvider, OcrProviderError, OcrProviderTimeout
from app.services.ocr.normalization import extract_uncertain_marks, normalize_text
from app.services.ocr.schemas import OcrProviderOutput

WORKER_SCRIPT = BACKEND_ROOT / "app" / "services" / "ocr" / "local_worker.py"


def default_local_python(settings: Settings) -> Path:
    if settings.ocr_local_python.strip():
        return Path(settings.ocr_local_python).expanduser()
    if os.name == "nt":
        return BACKEND_ROOT / ".ocr-venv" / "Scripts" / "python.exe"
    return BACKEND_ROOT / ".ocr-venv" / "bin" / "python"


class LocalOcrProvider(OcrProvider):
    key = "local"
    label = "本地 OCR（RapidOCR / onnxruntime）"
    is_external = False
    costs_may_apply = False

    def __init__(self, settings: Settings) -> None:
        super().__init__(settings)
        self.python = default_local_python(settings)

    def model_info(self) -> tuple[str, str | None]:
        return (
            "PP-OCRv6_det_small + PP-OCRv6_rec_small + cls",
            "rapidocr 3.10.1 / onnxruntime 1.32.0",
        )

    def _is_configured(self) -> bool:
        return self.python.exists() and WORKER_SCRIPT.exists()

    def check_availability(self) -> tuple[bool, str | None]:
        if not WORKER_SCRIPT.exists():
            return False, "本地 OCR worker 脚本缺失。"
        if not self.python.exists():
            return (
                False,
                "未安装独立本地 OCR 环境，请运行 scripts\\setup_ocr_windows.bat。",
            )
        return True, None

    def recognize(
        self,
        image_path: Path,
        *,
        media_type: str,
        page_id: str,
        region_id: str | None,
        region_ordinal: int | None,
        prompt: str,
        prompt_version: str,
    ) -> OcrProviderOutput:
        available, reason = self.check_availability()
        if not available:
            raise OcrProviderError(
                "provider_unavailable", reason or "本地 OCR 未配置。"
            )
        environment = os.environ.copy()
        environment["PYTHONUTF8"] = "1"
        try:
            completed = subprocess.run(
                [str(self.python), str(WORKER_SCRIPT), "--image", str(image_path)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=self.settings.ocr_local_timeout_seconds,
                env=environment,
                check=False,
            )
        except subprocess.TimeoutExpired as error:
            raise OcrProviderTimeout() from error
        except OSError as error:
            raise OcrProviderError(
                "local_environment_error",
                "无法启动本地 OCR 环境；请检查 scripts\\check_ocr_environment.bat。",
            ) from error
        if completed.returncode != 0:
            # 只保留简短错误尾部，不把可能含私人内容的中间结果/stderr 全文写进记录。
            tail = (completed.stderr or "").strip().splitlines()[-1:] or ["未知错误"]
            raise OcrProviderError(
                "local_worker_failed",
                f"本地 OCR worker 退出码 {completed.returncode}：{tail[0][:240]}",
            )
        try:
            payload = json.loads(completed.stdout or "{}")
        except json.JSONDecodeError as error:
            raise OcrProviderError(
                "invalid_provider_response", "本地 OCR 返回了无法解析的结果。"
            ) from error
        if not isinstance(payload, dict) or not isinstance(
            payload.get("raw_text"), str
        ):
            raise OcrProviderError(
                "invalid_provider_response", "本地 OCR 结果缺少 raw_text。"
            )
        raw_text = normalize_text(payload["raw_text"])
        blocks = (
            payload.get("blocks") if isinstance(payload.get("blocks"), list) else None
        )
        confidence = payload.get("confidence")
        if not isinstance(confidence, (int, float)) or not 0 <= confidence <= 1:
            confidence = None
        return OcrProviderOutput(
            provider=self.key,
            model=str(payload.get("model") or "RapidOCR"),
            model_version=str(payload.get("model_version") or "rapidocr 3.10.1"),
            prompt_version=None,
            raw_text=raw_text,
            raw_response=json.dumps(payload, ensure_ascii=False),
            blocks=blocks,
            uncertain_marks=extract_uncertain_marks(raw_text),
            confidence=confidence,
        )
