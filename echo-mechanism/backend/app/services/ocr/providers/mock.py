"""Mock OCR：只供自动化测试，不在默认设置下暴露为可用引擎。"""

from __future__ import annotations

from pathlib import Path

from app.services.ocr.base import OcrProvider
from app.services.ocr.normalization import extract_uncertain_marks, normalize_text
from app.services.ocr.schemas import OcrProviderOutput


class MockOcrProvider(OcrProvider):
    key = "mock"
    label = "Mock OCR（仅测试，不是真实识别）"
    is_external = False
    costs_may_apply = False

    def __init__(self, settings) -> None:
        super().__init__(settings)
        self.scripted_failure: str | None = None
        self.scripted_timeout: bool = False
        self.scripted_text: str | None = None

    def model_info(self) -> tuple[str, str | None]:
        return "mock-ocr", "1"

    def _is_configured(self) -> bool:
        return bool(self.settings.ocr_enable_mock)

    def check_availability(self) -> tuple[bool, str | None]:
        if not self.settings.ocr_enable_mock:
            return (
                False,
                "Mock 仅自动化测试启用（ECHO_OCR_ENABLE_MOCK=true）；不能作为真实 OCR。",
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
        # 这个异常由测试注入，不是默认产品行为。
        if self.scripted_timeout:
            from app.services.ocr.base import OcrProviderTimeout

            raise OcrProviderTimeout()
        if self.scripted_failure:
            from app.services.ocr.base import OcrProviderError

            raise OcrProviderError("mock_failure", self.scripted_failure)
        text = (
            self.scripted_text or "【Mock OCR，仅测试，不是真实识别】\n虚构样本页面。"
        )
        text = normalize_text(text)
        return OcrProviderOutput(
            provider=self.key,
            model="mock-ocr",
            model_version="1",
            prompt_version=None,
            raw_text=text,
            raw_response=None,
            blocks=None,
            uncertain_marks=extract_uncertain_marks(text),
            confidence=None,
        )
