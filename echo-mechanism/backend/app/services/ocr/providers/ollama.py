"""本机 Ollama 视觉模型适配器：仅回环 HTTP，结构化墨河 JSON，默认不调用外部云端。"""

from __future__ import annotations

import base64
import json
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, ClassVar

from app.core.config import Settings
from app.services.ocr.base import OcrProvider, OcrProviderError, OcrProviderTimeout
from app.services.ocr.mohe_handwriting import (
    MoheHandwritingResult,
    MoheModelOutputError,
    legacy_mohe_blocks,
    marks_from_result,
    transcription_text,
    validate_mohe_model_output,
)
from app.services.ocr.schemas import OcrProviderOutput

_STATUS_TTL_SECONDS = 5.0
_availability_cache: dict[tuple[str, str], tuple[float, tuple[bool, str | None]]] = {}


def clear_availability_cache() -> None:
    _availability_cache.clear()


class OllamaVisionProvider(OcrProvider):
    key = "ollama"
    label = "本地视觉模型（Ollama / Qwen3-VL）"
    is_external = False
    costs_may_apply = False
    supports_images: ClassVar[tuple[str, ...]] = (
        "image/png",
        "image/jpeg",
        "image/webp",
    )

    def __init__(self, settings: Settings) -> None:
        super().__init__(settings)
        self.base_url = settings.ocr_ollama_base_url.strip().rstrip("/")
        self.model = settings.ocr_ollama_model.strip()

    def model_info(self) -> tuple[str, str | None]:
        return self.model or "qwen3-vl:4b-instruct-q4_K_M", None

    def _loopback(self) -> bool:
        try:
            parsed = urllib.parse.urlsplit(self.base_url)
        except ValueError:
            return False
        return (
            parsed.scheme in {"http", "https"}
            and parsed.hostname in {"127.0.0.1", "localhost", "::1"}
            and parsed.port is not None
        )

    def _is_configured(self) -> bool:
        return bool(
            self.settings.ocr_ollama_enabled
            and self.model
            and self.base_url
            and self._loopback()
        )

    def _opener(self) -> urllib.request.OpenerDirector:
        # 本机模型服务不需要/不应走系统或环境 HTTP 代理。
        return urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def _tags(self) -> dict[str, Any]:
        request = urllib.request.Request(
            self.base_url + "/api/tags",
            headers={"Accept": "application/json"},
            method="GET",
        )
        with self._opener().open(request, timeout=0.5) as response:
            return json.loads(response.read().decode("utf-8", errors="replace"))

    def _installed_names(self, tags: dict[str, Any]) -> set[str]:
        names: set[str] = set()
        for item in tags.get("models", []) if isinstance(tags, dict) else []:
            if isinstance(item, dict):
                for key in ("name", "model"):
                    if isinstance(item.get(key), str):
                        names.add(item[key])
        return names

    def check_availability(self) -> tuple[bool, str | None]:
        if not self.settings.ocr_ollama_enabled:
            return False, "本地视觉模型服务未启用（ECHO_OCR_OLLAMA_ENABLED=false）。"
        if not self.model:
            return False, "未设置本地视觉模型名称。"
        if not self._loopback():
            return (
                False,
                "本地视觉模型地址只允许 localhost / 127.0.0.1 / ::1（含端口）；不对公网开放。",
            )
        cache_key = (self.base_url, self.model)
        cached = _availability_cache.get(cache_key)
        if cached is not None and time.monotonic() - cached[0] < _STATUS_TTL_SECONDS:
            return cached[1]
        try:
            tags = self._tags()
        except (
            OSError,
            TimeoutError,
            ValueError,
            json.JSONDecodeError,
            urllib.error.URLError,
        ):
            result = (
                False,
                "未检测到本机 Ollama 服务；尚未安装/启动，或请先确认模型是否已下载。未验证真实模型。",
            )
            _availability_cache[cache_key] = (time.monotonic(), result)
            return result
        if self.model not in self._installed_names(tags):
            result = (
                False,
                f"本机 Ollama 正在运行，但未找到模型 {self.model}；尚未下载模型，不能识别。",
            )
            _availability_cache[cache_key] = (time.monotonic(), result)
            return result
        result = (True, None)
        _availability_cache[cache_key] = (time.monotonic(), result)
        return result

    def _post_chat(self, payload: dict[str, Any]) -> tuple[str, str]:
        request = urllib.request.Request(
            self.base_url + "/api/chat",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json", "Accept": "application/json"},
            method="POST",
        )
        try:
            with self._opener().open(
                request, timeout=self.settings.ocr_ollama_timeout_seconds
            ) as response:
                return response.read().decode("utf-8", errors="replace"), str(
                    getattr(response, "status", 200)
                )
        except urllib.error.HTTPError as error:
            try:
                body = error.read().decode("utf-8", errors="replace")[:100000]
            except OSError:
                body = None
            raise OcrProviderError(
                "ollama_http_error",
                f"本机 Ollama 返回 HTTP {error.code}；未保存为成功结果。",
                raw_response=body,
            ) from error
        except TimeoutError as error:
            raise OcrProviderTimeout(
                "本地视觉模型识别超时；未写入成功结果，旧 OCR/人工校对保持不变。"
            ) from error
        except urllib.error.URLError as error:
            if isinstance(error.reason, (TimeoutError, socket.timeout)):
                raise OcrProviderTimeout(
                    "本地视觉模型识别超时；未写入成功结果。"
                ) from error
            raise OcrProviderError(
                "ollama_network_error", "无法连接本机 Ollama 服务。"
            ) from error
        except OSError as error:
            raise OcrProviderError(
                "ollama_network_error", "本机 Ollama 请求失败。"
            ) from error

    def build_request(
        self, image_path: Path, media_type: str, prompt: str
    ) -> dict[str, Any]:
        """公开为可单测的请求构造；图片只在内存中转 Base64，不落盘。"""

        encoded = base64.b64encode(image_path.read_bytes()).decode("ascii")
        return {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt, "images": [encoded]}],
            "stream": False,
            "format": MoheHandwritingResult.model_json_schema(),
            "options": {
                "temperature": 0.0,
                "num_ctx": self.settings.ocr_ollama_num_ctx,
                "num_predict": self.settings.ocr_ollama_num_predict,
            },
        }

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
                "provider_unavailable", reason or "本地视觉模型未配置。"
            )
        try:
            payload = self.build_request(image_path, media_type, prompt)
        except OSError as error:
            raise OcrProviderError(
                "image_read_error", "无法读取待识别图片；未调用模型。"
            ) from error
        raw, _ = self._post_chat(payload)
        try:
            response = json.loads(raw)
            if not isinstance(response, dict):
                raise TypeError("not json object")
            if response.get("error"):
                raise OcrProviderError(
                    "ollama_error",
                    "本机 Ollama 返回错误；未保存为成功结果。",
                    raw_response=raw[:100000],
                )
            message = response.get("message")
            content = message.get("content") if isinstance(message, dict) else None
            if not isinstance(content, str):
                raise TypeError("missing message.content")
        except OcrProviderError:
            raise
        except (TypeError, ValueError, json.JSONDecodeError) as error:
            raise OcrProviderError(
                "invalid_provider_response",
                "本机 Ollama 响应结构无法解析。",
                raw_response=raw[:100000],
            ) from error
        finish_reason = response.get("done_reason")
        try:
            result = validate_mohe_model_output(
                content, expected_page_id=page_id, finish_reason=finish_reason
            )
        except MoheModelOutputError as error:
            raise OcrProviderError(
                error.error_type, error.message, raw_response=raw
            ) from error
        text = transcription_text(result)
        return OcrProviderOutput(
            provider=self.key,
            model=self.model,
            model_version=None,
            prompt_version=prompt_version,
            raw_text=text,
            raw_response=raw,
            blocks=legacy_mohe_blocks(result),
            uncertain_marks=marks_from_result(result),
            confidence=None,
            structured_result=result.model_dump(mode="json"),
        )
