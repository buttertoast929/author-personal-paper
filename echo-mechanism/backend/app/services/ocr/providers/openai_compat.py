"""OpenAI 兼容视觉模型适配（只实现配置/请求/响应解析，测试不调用真实付费 API）。"""

from __future__ import annotations

import base64
import json
import socket
import urllib.error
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


class OpenAICompatibleVisionProvider(OcrProvider):
    is_external = True
    costs_may_apply = True
    requires_confirmation = True
    requires_external_basis = True
    supports_images: ClassVar[tuple[str, ...]] = (
        "image/png",
        "image/jpeg",
        "image/webp",
    )
    env_prefix = ""
    default_model = ""
    supports_json_schema = False

    def __init__(self, settings: Settings) -> None:
        super().__init__(settings)
        self.api_key = getattr(settings, f"{self.env_prefix}_api_key", None)
        self.base_url = (
            str(getattr(settings, f"{self.env_prefix}_base_url", ""))
            .strip()
            .rstrip("/")
        )
        self.model = (
            str(
                getattr(settings, f"{self.env_prefix}_model", self.default_model)
            ).strip()
            or self.default_model
        )

    def model_info(self) -> tuple[str, str | None]:
        return self.model, None

    def _is_configured(self) -> bool:
        return bool(self.api_key and self.base_url and self.model)

    def check_availability(self) -> tuple[bool, str | None]:
        if not self.settings.ocr_enable_external:
            return (
                False,
                "外部 OCR 默认关闭；管理员需配置 ECHO_OCR_ENABLE_EXTERNAL=true 并逐次确认。",
            )
        if not self.api_key:
            return False, f"未配置 {self.label} API Key。"
        if not self.base_url:
            return False, f"未配置 {self.label} 服务端点。"
        return True, None

    def _endpoint(self) -> str:
        return (
            self.base_url
            if self.base_url.endswith("/chat/completions")
            else self.base_url + "/chat/completions"
        )

    def build_request(
        self, image_path: Path, media_type: str, prompt: str
    ) -> tuple[str, dict[str, Any], dict[str, str]]:
        """只构造请求（便于测试检查图片格式/端点）；绝不记录 Authorization。"""

        encoded = base64.b64encode(image_path.read_bytes()).decode("ascii")
        data_url = f"data:{media_type};base64,{encoded}"
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "image_url", "image_url": {"url": data_url}},
                        {"type": "text", "text": prompt},
                    ],
                }
            ],
            "stream": False,
        }
        if self.key == "qwen":
            payload["messages"][0]["content"][0]["min_pixels"] = 3072
        if self.supports_json_schema:
            payload["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": "mohe_handwriting_result",
                    "strict": True,
                    "schema": MoheHandwritingResult.model_json_schema(),
                },
            }
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }
        return self._endpoint(), payload, headers

    def _post(self, request: urllib.request.Request) -> tuple[str, str]:
        try:
            with urllib.request.urlopen(
                request, timeout=self.settings.ocr_remote_timeout_seconds
            ) as response:
                raw = response.read().decode("utf-8", errors="replace")
                status = getattr(response, "status", 200)
        except urllib.error.HTTPError as error:
            # 不把响应正文/密钥放错误。API 错误正文可能包含提示词内容。
            raise OcrProviderError(
                "external_http_error", f"外部 OCR 服务返回 HTTP {error.code}。"
            ) from error
        except TimeoutError as error:
            raise OcrProviderTimeout() from error
        except urllib.error.URLError as error:
            if isinstance(error.reason, (TimeoutError, socket.timeout)):
                raise OcrProviderTimeout() from error
            raise OcrProviderError(
                "external_network_error", "无法连接外部 OCR 服务；没有识别结果。"
            ) from error
        except OSError as error:
            raise OcrProviderError(
                "external_network_error", "外部 OCR 网络请求失败；没有识别结果。"
            ) from error
        return raw, str(status)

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
                "provider_unavailable", reason or "外部 OCR 未配置。"
            )
        try:
            endpoint, payload, headers = self.build_request(
                image_path, media_type, prompt
            )
        except OSError as error:
            raise OcrProviderError(
                "image_read_error", "无法读取待识别图片；未调用外部服务。"
            ) from error
        request = urllib.request.Request(
            endpoint,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        raw, _ = self._post(request)
        try:
            response = json.loads(raw)
            choice = response["choices"][0]
            content = choice["message"]["content"]
            if isinstance(content, list):
                content = "\n".join(
                    str(item.get("text", ""))
                    for item in content
                    if isinstance(item, dict)
                )
            if not isinstance(content, str):
                raise TypeError("missing content")
        except (
            KeyError,
            IndexError,
            TypeError,
            ValueError,
            json.JSONDecodeError,
        ) as error:
            raise OcrProviderError(
                "invalid_provider_response",
                "外部 OCR 响应结构无法解析。",
                raw_response=raw[:100000],
            ) from error
        finish_reason = (
            choice.get("finish_reason") if isinstance(choice, dict) else None
        )
        raw_response = json.dumps(
            {
                "provider": self.key,
                "model": self.model,
                "finish_reason": finish_reason,
                "parse_mode": "strict_mohe_handwriting_v1",
                "response": response,
            },
            ensure_ascii=False,
        )
        try:
            result = validate_mohe_model_output(
                content, expected_page_id=page_id, finish_reason=finish_reason
            )
        except MoheModelOutputError as error:
            raise OcrProviderError(
                error.error_type, error.message, raw_response=raw_response
            ) from error
        raw_text = transcription_text(result)
        return OcrProviderOutput(
            provider=self.key,
            model=self.model,
            model_version=None,
            prompt_version=prompt_version,
            raw_text=raw_text,
            raw_response=raw_response,
            blocks=legacy_mohe_blocks(result),
            uncertain_marks=marks_from_result(result),
            confidence=None,
            structured_result=result.model_dump(mode="json"),
        )
