"""北秋漂流本档案导入：预览式解析、文件受保护副本与只读追溯。

真实资料只读写管理员指定的本地目录和受保护的本地存储；不调用外部 AI，
不改写原图，不自动创建 Origin，也不会把任何档案内容自动发布到回声池。
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
import uuid
from collections import Counter
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.enums import (
    ArchiveFileRole,
    ArchiveProofreadRevisionStatus,
    ArchiveProofreadStatus,
    ArchiveTextKind,
)
from app.db.models import (
    ArchiveFile,
    ArchiveImportFailure,
    ArchivePage,
    ArchiveProofreadRevision,
    ArchiveSource,
    ArchiveTextVersion,
    User,
    utc_now,
)
from app.schemas.archive import (
    ArchiveBoxOut,
    ArchiveFailureOut,
    ArchiveFileOut,
    ArchiveImportCommitRequest,
    ArchiveImportDetailOut,
    ArchiveImportRequest,
    ArchivePageDetailOut,
    ArchivePageListOut,
    ArchivePageOut,
    ArchivePreviewOut,
    ArchivePreviewPageOut,
    ArchiveSourceListOut,
    ArchiveSourceOut,
    ArchiveTextOut,
)
from app.schemas.common import validate_content_time_fields
from app.schemas.origin import ContentTimeOut
from app.services.audit import log_audit

SUPPORTED_MANIFEST_VERSIONS = frozenset({"1.0"})
MAX_MANIFEST_BYTES = 10 * 1024 * 1024
MAX_MANIFEST_PAGES = 5000
MAX_OCR_FILES = 5000
MAX_OCR_FILE_BYTES = 5 * 1024 * 1024
MAX_PAGE_ID_LENGTH = 200
MAX_RELATIVE_PATH_LENGTH = 1000
MAX_REGIONS = 200
MAX_ERROR_MESSAGE = 1000
IMAGE_MEDIA_TYPES = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".bmp": "image/bmp",
    ".webp": "image/webp",
    ".tif": "image/tiff",
    ".tiff": "image/tiff",
}
PAGE_TYPES = frozenset({"text", "mixed", "image", "blank"})
REGION_SOURCES = frozenset({"automatic", "manual", "full_page"})
PROOFREAD_STATUS_MAP = {
    "done": ArchiveProofreadStatus.DONE.value,
    "doubt": ArchiveProofreadStatus.NEEDS_REVIEW.value,
    "saved": ArchiveProofreadStatus.DRAFT.value,
}


class ArchiveManifestError(ValueError):
    """manifest 总体或页面结构无效：预览/导入整体拒绝，不写数据库。"""


class ArchivePageProblem(Exception):
    """某一页的文件、OCR 或路径问题：只隔离该页为失败项。"""

    def __init__(self, stage: str, code: str, message: str) -> None:
        super().__init__(message)
        self.stage = stage
        self.code = code
        self.message = message


@dataclass(frozen=True)
class ArchiveFilePlan:
    role: str
    ordinal: int
    display_name: str
    source_path: Path
    sha256: str
    size_bytes: int
    media_type: str
    box: tuple[int, int, int, int] | None


@dataclass(frozen=True)
class ArchiveTextPlan:
    kind: str
    text: str
    blocks: list[Any] | None
    engine: str | None
    external_status: str | None
    upstream_updated_at: str | None


@dataclass(frozen=True)
class ArchivePagePlan:
    page_index: int
    page_id: str
    content_fingerprint: str
    source_file: str
    processed_file: str
    page_type: str
    classification_confidence: float | None
    classification_features: dict[str, Any] | None
    region_source: str
    preprocess: dict[str, Any] | None
    files: list[ArchiveFilePlan]
    texts: list[ArchiveTextPlan]
    historical_time_precision: str
    historical_year: int | None
    historical_month: int | None
    historical_day: int | None
    proofread_status: str
    upstream_ocr_status: str | None
    upstream_manual_review_status: str | None
    upstream_authorization_status: str | None
    upstream_auth_label: str | None


@dataclass(frozen=True)
class ArchiveDuplicatePlan:
    page_index: int
    page_id: str
    source_file: str
    page_type: str
    classification_confidence: float | None
    region_count: int
    proofread_status: str
    historical_time_precision: str
    historical_year: int | None
    historical_month: int | None
    historical_day: int | None
    upstream_auth_label: str | None
    existing_page_record_id: uuid.UUID


@dataclass(frozen=True)
class ArchiveFailurePlan:
    page_index: int
    page_id: str | None
    source_file: str | None
    stage: str
    error_code: str
    message: str


@dataclass(frozen=True)
class ArchivePlan:
    manifest_name: str
    manifest_sha256: str
    manifest_version: str
    manifest_path: Path
    input_dir: Path
    output_dir: Path
    ocr_data_dir: Path | None
    pages: list[ArchivePagePlan]
    duplicates: list[ArchiveDuplicatePlan]
    failures: list[ArchiveFailurePlan]
    preview_token: str


@dataclass(frozen=True)
class _ValidatedRecord:
    page_index: int
    page_id: str
    is_error: bool
    source_file_raw: str
    error_message: str | None
    data: dict[str, Any] | None


@dataclass(frozen=True)
class _OcrIndex:
    pages: dict[str, dict[str, Any]]
    annotations: dict[str, dict[str, Any]]


@dataclass(frozen=True)
class _ManifestContext:
    manifest: dict[str, Any]
    manifest_sha256: str
    manifest_name: str
    manifest_version: str
    manifest_path: Path
    declared_input: Path
    input_dir: Path
    output_dir: Path
    ocr_data_dir: Path | None
    ocr_index: _OcrIndex | None


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _canonical_json(payload: Any) -> bytes:
    return json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")


def _sha256_file(path: Path) -> tuple[str, int]:
    digest = hashlib.sha256()
    size = 0
    try:
        with path.open("rb") as handle:
            while chunk := handle.read(1024 * 1024):
                digest.update(chunk)
                size += len(chunk)
    except OSError as error:
        raise ArchivePageProblem(
            "input",
            "file_unreadable",
            "文件无法读取，请检查是否被占用、缺失或权限不足。",
        ) from error
    return digest.hexdigest(), size


def _resolve_existing_dir(raw: str, label: str) -> Path:
    try:
        path = Path(raw).expanduser().resolve()
    except OSError as error:
        raise HTTPException(status_code=422, detail=f"{label}路径无法解析。") from error
    if not path.is_dir():
        raise HTTPException(status_code=422, detail=f"{label}不存在或不是目录。")
    return path


def _resolve_existing_file(raw: str, label: str) -> Path:
    try:
        path = Path(raw).expanduser()
        if not path.is_file():
            raise HTTPException(status_code=422, detail=f"找不到{label}。")
        return path.resolve()
    except OSError as error:
        raise HTTPException(status_code=422, detail=f"{label}路径无法解析。") from error


def _resolve_maybe_relative(raw: str, base: Path) -> Path:
    path = Path(raw).expanduser()
    if not path.is_absolute():
        path = base / path
    try:
        return path.resolve()
    except OSError:
        return path.absolute()


def _safe_relative_path(raw: str) -> str:
    text = raw.strip()
    if not text or "\x00" in text or len(text) > MAX_RELATIVE_PATH_LENGTH:
        raise ValueError("路径为空、过长或包含控制字符")
    normalized = text.replace("\\", "/")
    if normalized.startswith(("/", "~")) or re.match(r"^[A-Za-z]:", normalized):
        raise ValueError("路径必须是相对路径")
    raw_parts = normalized.split("/")
    if any(part in {"", ".", ".."} for part in raw_parts):
        raise ValueError("路径不能包含空段、. 或 ..")
    if any(":" in part for part in raw_parts):
        raise ValueError("路径不能包含冒号")
    pure = PurePosixPath(normalized)
    if pure.is_absolute() or not pure.parts:
        raise ValueError("路径必须是相对路径")
    return pure.as_posix()


def _resolve_under(root: Path, relative: str) -> Path:
    candidate = (root / Path(*PurePosixPath(relative).parts)).resolve()
    if candidate != root and not candidate.is_relative_to(root):
        raise ValueError("路径越界")
    return candidate


def _relative_display(raw: str, declared_input: Path, actual_input: Path) -> str | None:
    if not raw:
        return None
    try:
        raw_path = Path(raw.replace("\\", os.sep))
        if raw_path.is_absolute():
            resolved = raw_path.resolve(strict=False)
            for root in (actual_input, declared_input):
                try:
                    return resolved.relative_to(root).as_posix()
                except ValueError:
                    continue
            return None
        return _safe_relative_path(raw)
    except (OSError, ValueError):
        name = Path(raw.replace("\\", "/")).name.strip()
        return name[:200] or None


def _resolve_source_file(
    declared_input: Path, actual_input: Path, raw: str
) -> tuple[Path, str]:
    try:
        raw_path = Path(raw).expanduser()
        if raw_path.is_absolute():
            resolved_raw = raw_path.resolve()
            try:
                relative = resolved_raw.relative_to(actual_input)
                candidate = actual_input / relative
            except ValueError:
                try:
                    relative = resolved_raw.relative_to(declared_input)
                except ValueError as error:
                    raise ArchivePageProblem(
                        "input",
                        "source_outside_input",
                        "原始图片路径不在 manifest 的 input_dir 或指定覆盖目录内。",
                    ) from error
                candidate = (actual_input / relative).resolve()
            relative_text = relative.as_posix()
        else:
            relative_text = _safe_relative_path(raw)
            candidate = (actual_input / relative_text).resolve()
    except ArchivePageProblem:
        raise
    except (OSError, ValueError) as error:
        raise ArchivePageProblem(
            "input", "invalid_source_path", "原始图片路径不是安全的相对路径。"
        ) from error
    if candidate != actual_input and not candidate.is_relative_to(actual_input):
        raise ArchivePageProblem(
            "input", "source_outside_input", "原始图片路径越出指定的原始输入目录。"
        )
    if not candidate.is_file():
        raise ArchivePageProblem(
            "input", "original_missing", "找不到对应的原始扫描图片。"
        )
    return candidate, relative_text


def _media_type_for(path: Path) -> str | None:
    return IMAGE_MEDIA_TYPES.get(path.suffix.lower())


def _require_manifest_string(
    record: dict[str, Any], key: str, page_index: int, *, allow_empty: bool = False
) -> str:
    value = record.get(key)
    if not isinstance(value, str) or (not allow_empty and not value.strip()):
        raise ArchiveManifestError(
            f"manifest 第 {page_index} 个页面：{key} 缺失或类型不正确。"
        )
    return value.strip() if not allow_empty else value


def _optional_manifest_text(
    record: dict[str, Any], key: str, page_index: int
) -> str | None:
    value = record.get(key)
    if value is None:
        return None
    if not isinstance(value, str):
        raise ArchiveManifestError(
            f"manifest 第 {page_index} 个页面：{key} 必须是字符串。"
        )
    cleaned = value.strip()
    if len(cleaned) > 64:
        raise ArchiveManifestError(f"manifest 第 {page_index} 个页面：{key} 过长。")
    return cleaned or None


def _validate_record(record: Any, page_index: int) -> _ValidatedRecord:
    if not isinstance(record, dict):
        raise ArchiveManifestError(f"manifest 第 {page_index} 个页面必须是 JSON 对象。")
    page_id = record.get("page_id")
    if not isinstance(page_id, str) or not page_id.strip():
        raise ArchiveManifestError(
            f"manifest 第 {page_index} 个页面：page_id 缺失或为空。"
        )
    page_id = page_id.strip()
    if (
        len(page_id) > MAX_PAGE_ID_LENGTH
        or any(ord(ch) < 32 for ch in page_id)
        or "/" in page_id
        or "\\" in page_id
    ):
        raise ArchiveManifestError(
            f"manifest 第 {page_index} 个页面：page_id 不合法或过长。"
        )
    source_file = record.get("source_file")
    if not isinstance(source_file, str) or not source_file.strip():
        raise ArchiveManifestError(
            f"manifest 第 {page_index} 个页面：source_file 缺失或类型不正确。"
        )
    if record.get("status") == "error":
        error_message = record.get("error")
        if not isinstance(error_message, str) or not error_message.strip():
            raise ArchiveManifestError(
                f"manifest 第 {page_index} 个页面：错误页缺少 error 说明。"
            )
        return _ValidatedRecord(
            page_index=page_index,
            page_id=page_id,
            is_error=True,
            source_file_raw=source_file.strip(),
            error_message=error_message,
            data=None,
        )
    if record.get("status") not in (None, "ok", "success"):
        raise ArchiveManifestError(
            f"manifest 第 {page_index} 个页面：status 只能是 error（成功页可省略）。"
        )
    _require_manifest_string(record, "processed_file", page_index)
    page_type = record.get("page_type")
    if not isinstance(page_type, str) or page_type not in PAGE_TYPES:
        raise ArchiveManifestError(
            f"manifest 第 {page_index} 个页面：page_type 不合法。"
        )
    confidence = record.get("classification_confidence")
    if confidence is not None and (
        not _is_number(confidence) or not 0 <= float(confidence) <= 1
    ):
        raise ArchiveManifestError(
            f"manifest 第 {page_index} 个页面：classification_confidence 应在 0–1。"
        )
    for key in ("classification_features", "preprocess"):
        if not isinstance(record.get(key), dict):
            raise ArchiveManifestError(
                f"manifest 第 {page_index} 个页面：{key} 应为对象。"
            )
    region_source = record.get("region_source")
    if not isinstance(region_source, str) or region_source not in REGION_SOURCES:
        raise ArchiveManifestError(
            f"manifest 第 {page_index} 个页面：region_source 不合法。"
        )
    regions = record.get("regions")
    if not isinstance(regions, list) or not 1 <= len(regions) <= MAX_REGIONS:
        raise ArchiveManifestError(
            f"manifest 第 {page_index} 个页面：regions 应为 1–{MAX_REGIONS} 个分区。"
        )
    seen_indexes: set[int] = set()
    for region in regions:
        if not isinstance(region, dict):
            raise ArchiveManifestError(
                f"manifest 第 {page_index} 个页面：分区记录应为对象。"
            )
        region_index = region.get("index")
        if (
            not _is_int(region_index)
            or region_index < 1
            or region_index in seen_indexes
        ):
            raise ArchiveManifestError(
                f"manifest 第 {page_index} 个页面：分区 index 应为不重复正整数。"
            )
        seen_indexes.add(region_index)
        _require_manifest_string(region, "file", page_index)
        box = region.get("box")
        if not isinstance(box, dict):
            raise ArchiveManifestError(
                f"manifest 第 {page_index} 个页面：分区 box 应为对象。"
            )
        for key in ("x", "y", "width", "height"):
            if not _is_int(box.get(key)):
                raise ArchiveManifestError(
                    f"manifest 第 {page_index} 个页面：分区 box.{key} 应为整数。"
                )
        if box["x"] < 0 or box["y"] < 0 or box["width"] <= 0 or box["height"] <= 0:
            raise ArchiveManifestError(
                f"manifest 第 {page_index} 个页面：分区 box 尺寸不合法。"
            )
    for key in (
        "model_ocr_status",
        "manual_review_status",
        "authorization_status",
    ):
        _optional_manifest_text(record, key, page_index)
    return _ValidatedRecord(
        page_index=page_index,
        page_id=page_id,
        is_error=False,
        source_file_raw=source_file.strip(),
        error_message=None,
        data=record,
    )


def _sanitize_message(message: str, replacements: list[tuple[Path, str]]) -> str:
    cleaned = message.strip() or "上游预处理失败。"
    for path, label in replacements:
        substitutions = {
            str(path),
            str(path).replace("\\", "/"),
            path.as_posix(),
        }
        for value in sorted(substitutions, key=len, reverse=True):
            if value:
                cleaned = cleaned.replace(value, label)
    cleaned = re.sub(r"[A-Za-z]:\\[^\s，,。；;]+", "<本地路径>", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return (cleaned or "上游预处理失败。")[:MAX_ERROR_MESSAGE]


def _read_manifest_file(manifest_path: Path) -> tuple[dict[str, Any], str]:
    if not manifest_path.is_file():
        raise HTTPException(status_code=422, detail="找不到指定的 manifest.json 文件。")
    try:
        raw = manifest_path.read_bytes()
    except OSError as error:
        raise HTTPException(
            status_code=422, detail="manifest.json 无法读取。"
        ) from error
    if len(raw) > MAX_MANIFEST_BYTES:
        raise HTTPException(
            status_code=422, detail="manifest.json 文件超过 10 MB 上限。"
        )
    try:
        document = json.loads(raw.decode("utf-8-sig"))
    except UnicodeDecodeError as error:
        raise HTTPException(
            status_code=422, detail="manifest.json 必须是 UTF-8 编码。"
        ) from error
    except json.JSONDecodeError as error:
        raise HTTPException(
            status_code=422,
            detail=f"manifest.json 不是有效的 JSON（第 {error.lineno} 行第 {error.colno} 列）。",
        ) from error
    if not isinstance(document, dict):
        raise HTTPException(
            status_code=422, detail="manifest.json 顶层必须是 JSON 对象。"
        )
    version = document.get("version")
    if not isinstance(version, str) or version not in SUPPORTED_MANIFEST_VERSIONS:
        raise HTTPException(
            status_code=422,
            detail="manifest 版本不受支持或缺失（当前只支持 version 1.0）。",
        )
    pages = document.get("pages")
    if not isinstance(pages, list):
        raise HTTPException(status_code=422, detail="manifest.json 缺少 pages 列表。")
    if len(pages) > MAX_MANIFEST_PAGES:
        raise HTTPException(
            status_code=422, detail="manifest 页面数量超过 5000 页上限。"
        )
    for key in ("input_dir", "output_dir"):
        if not isinstance(document.get(key), str) or not document[key].strip():
            raise HTTPException(
                status_code=422, detail=f"manifest.json 缺少必填的 {key} 路径。"
            )
    return document, hashlib.sha256(raw).hexdigest()


def _load_ocr_json_dir(directory: Path, label: str) -> dict[str, dict[str, Any]]:
    if not directory.is_dir():
        return {}
    paths = sorted(directory.glob("*.json"))
    if len(paths) > MAX_OCR_FILES:
        raise HTTPException(status_code=422, detail=f"OCR {label}文件数量超过上限。")
    result: dict[str, dict[str, Any]] = {}
    for path in paths:
        try:
            if path.stat().st_size > MAX_OCR_FILE_BYTES:
                raise HTTPException(
                    status_code=422, detail=f"OCR {label}文件过大：{path.name}"
                )
            document = json.loads(path.read_text(encoding="utf-8-sig"))
        except HTTPException:
            raise
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
            raise HTTPException(
                status_code=422, detail=f"OCR {label}文件无法解析：{path.name}"
            ) from error
        if not isinstance(document, dict):
            raise HTTPException(
                status_code=422, detail=f"OCR {label}文件顶层应为对象：{path.name}"
            )
        page_id = document.get("page_id", path.stem)
        if not isinstance(page_id, str) or not page_id.strip():
            raise HTTPException(
                status_code=422, detail=f"OCR {label}文件缺少 page_id：{path.name}"
            )
        page_id = page_id.strip()
        if page_id in result:
            raise HTTPException(
                status_code=422, detail=f"OCR {label}文件存在重复 page_id：{path.name}"
            )
        result[page_id] = document
    return result


def _load_ocr_archive_snapshots(archives_dir: Path) -> dict[str, dict[str, Any]]:
    """读取 ocr_proof 的导出归档快照（archives/batch_*/<page_id>.json）。

    归档快照是导出时冻结的人工校对文本（archive.py 会从 annotations/pages 移出工作稿）；
    同一 page_id 出现在多个批次时按目录顺序后者覆盖前者；活动 annotations 仍优先。
    """

    if not archives_dir.is_dir():
        return {}
    batch_dirs = sorted(
        path
        for path in archives_dir.iterdir()
        if path.is_dir() and not path.name.startswith(".")
    )
    paths = [
        path for batch_dir in batch_dirs for path in sorted(batch_dir.glob("*.json"))
    ]
    if len(paths) > MAX_OCR_FILES:
        raise HTTPException(status_code=422, detail="OCR 归档校对文件数量超过上限。")
    result: dict[str, dict[str, Any]] = {}
    for path in paths:
        try:
            if path.stat().st_size > MAX_OCR_FILE_BYTES:
                raise HTTPException(
                    status_code=422, detail=f"OCR 归档校对文件过大：{path.name}"
                )
            document = json.loads(path.read_text(encoding="utf-8-sig"))
        except HTTPException:
            raise
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
            raise HTTPException(
                status_code=422, detail=f"OCR 归档校对文件无法解析：{path.name}"
            ) from error
        if not isinstance(document, dict):
            raise HTTPException(
                status_code=422, detail=f"OCR 归档校对文件顶层应为对象：{path.name}"
            )
        page_id = document.get("page_id", path.stem)
        if not isinstance(page_id, str) or not page_id.strip():
            raise HTTPException(
                status_code=422, detail=f"OCR 归档校对文件缺少 page_id：{path.name}"
            )
        result[page_id.strip()] = document
    return result


def _prepare_manifest_context(request: ArchiveImportRequest) -> _ManifestContext:
    manifest_path = _resolve_existing_file(
        request.manifest_path, "指定的 manifest.json 文件"
    )
    output_dir = _resolve_existing_dir(request.output_dir, "预处理输出目录")
    document, manifest_sha = _read_manifest_file(manifest_path)
    try:
        declared_input = _resolve_maybe_relative(
            document["input_dir"].strip(), manifest_path.parent
        )
        if request.input_dir is not None:
            input_dir = _resolve_existing_dir(request.input_dir, "原始扫描目录（覆盖）")
        else:
            input_dir = declared_input
            if not input_dir.is_dir():
                raise HTTPException(
                    status_code=422,
                    detail="manifest 中的 input_dir 不存在；若原图目录已移动，请在“原始扫描目录（可选覆盖）”填写新路径。",
                )
    except HTTPException:
        raise
    except OSError as error:
        raise HTTPException(
            status_code=422, detail="manifest 中的输入路径无法解析。"
        ) from error
    ocr_data_dir: Path | None = None
    ocr_index: _OcrIndex | None = None
    if request.ocr_data_dir is not None:
        supplied = _resolve_existing_dir(request.ocr_data_dir, "OCR 校对数据目录")
        if (supplied / "pages").is_dir():
            data_root = supplied
        elif (supplied / "data" / "pages").is_dir():
            data_root = supplied / "data"
        else:
            raise HTTPException(
                status_code=422,
                detail="OCR 数据目录下找不到 pages 子目录；可填写 ocr_proof 或 ocr_proof/data。",
            )
        ocr_data_dir = data_root
        annotations = _load_ocr_json_dir(data_root / "annotations", "人工校对")
        archived_annotations = _load_ocr_archive_snapshots(data_root / "archives")
        for page_id, annotation_document in archived_annotations.items():
            annotations.setdefault(page_id, annotation_document)
        ocr_index = _OcrIndex(
            pages=_load_ocr_json_dir(data_root / "pages", "原始文本"),
            annotations=annotations,
        )
    manifest_name = manifest_path.name
    if len(manifest_name) > 255:
        manifest_name = manifest_name[-255:]
    return _ManifestContext(
        manifest=document,
        manifest_sha256=manifest_sha,
        manifest_name=manifest_name,
        manifest_version=document["version"],
        manifest_path=manifest_path,
        declared_input=declared_input,
        input_dir=input_dir,
        output_dir=output_dir,
        ocr_data_dir=ocr_data_dir,
        ocr_index=ocr_index,
    )


def _parse_historical_date(
    value: Any,
) -> tuple[str, int | None, int | None, int | None]:
    if value is None:
        return ("unknown", None, None, None)
    if not isinstance(value, str):
        raise ArchivePageProblem(
            "ocr", "historical_date_invalid", "历史日期必须是字符串或留空。"
        )
    text = value.strip()
    if not text or text.lower() in {"unknown", "不详"}:
        return ("unknown", None, None, None)
    precision: str
    year: int
    month: int | None = None
    day: int | None = None
    if re.fullmatch(r"\d{4}", text):
        precision, year = "year", int(text)
    elif re.fullmatch(r"\d{4}-\d{2}", text):
        precision, year = "month", int(text[:4])
        month = int(text[5:7])
    elif re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        precision, year = "day", int(text[:4])
        month, day = int(text[5:7]), int(text[8:10])
    else:
        raise ArchivePageProblem(
            "ocr",
            "historical_date_invalid",
            "历史日期格式应为 YYYY、YYYY-MM 或 YYYY-MM-DD；未知可留空。",
        )
    try:
        validate_content_time_fields(precision, year, month, day)
    except ValueError as error:
        raise ArchivePageProblem(
            "ocr", "historical_date_invalid", str(error)
        ) from error
    return (precision, year, month, day)


def _parse_raw_ocr(raw: dict[str, Any]) -> ArchiveTextPlan:
    text = raw.get("merged_text")
    if not isinstance(text, str):
        raise ArchivePageProblem(
            "ocr", "ocr_raw_invalid", "OCR 原始文本缺少 merged_text。"
        )
    blocks = raw.get("blocks")
    if blocks is not None and not isinstance(blocks, list):
        raise ArchivePageProblem("ocr", "ocr_raw_invalid", "OCR blocks 应为列表。")
    source = raw.get("source")
    engine = (
        source.strip()[:100] if isinstance(source, str) and source.strip() else None
    )
    return ArchiveTextPlan(
        kind=ArchiveTextKind.OCR_RAW.value,
        text=text,
        blocks=blocks,
        engine=engine,
        external_status=None,
        upstream_updated_at=None,
    )


def _parse_proofread_ocr(
    annotation: dict[str, Any],
) -> tuple[
    ArchiveTextPlan, str, tuple[str, int | None, int | None, int | None], str | None
]:
    text = annotation.get("text")
    if not isinstance(text, str):
        raise ArchivePageProblem(
            "ocr", "ocr_proofread_invalid", "人工校对文件缺少文本 text。"
        )
    external_status = annotation.get("status")
    if external_status is not None and not isinstance(external_status, str):
        raise ArchivePageProblem(
            "ocr", "ocr_proofread_invalid", "人工校对 status 应为字符串。"
        )
    normalized_status = (external_status or "").strip().lower()
    proofread_status = PROOFREAD_STATUS_MAP.get(
        normalized_status, ArchiveProofreadStatus.DRAFT.value
    )
    meta = annotation.get("meta")
    if meta is not None and not isinstance(meta, dict):
        raise ArchivePageProblem(
            "ocr", "ocr_proofread_invalid", "人工校对 meta 应为对象。"
        )
    meta_dict = meta or {}
    historical = _parse_historical_date(meta_dict.get("date"))
    auth_label_raw = meta_dict.get("auth_level")
    auth_label = (
        auth_label_raw.strip()[:64]
        if isinstance(auth_label_raw, str) and auth_label_raw.strip()
        else None
    )
    updated = annotation.get("updated_at")
    if not isinstance(updated, str) or not updated.strip():
        # ocr_proof 导出归档快照没有 updated_at，但有 archived_at；保存原值作为来源时间。
        updated = annotation.get("archived_at")
    updated_text = (
        updated.strip()[:100] if isinstance(updated, str) and updated.strip() else None
    )
    is_archived_snapshot = isinstance(annotation.get("archived_at"), str)
    plan = ArchiveTextPlan(
        kind=ArchiveTextKind.MANUAL_PROOFREAD.value,
        text=text,
        blocks=None,
        engine="ocr_proof_archive" if is_archived_snapshot else None,
        external_status=(
            external_status.strip()[:32]
            if external_status and external_status.strip()
            else None
        ),
        upstream_updated_at=updated_text,
    )
    return plan, proofread_status, historical, auth_label


def _plan_valid_page(
    validated: _ValidatedRecord, context: _ManifestContext
) -> ArchivePagePlan:
    record = validated.data
    assert record is not None
    source_raw = validated.source_file_raw
    files: list[ArchiveFilePlan] = []
    try:
        source_path, source_rel = _resolve_source_file(
            context.declared_input, context.input_dir, source_raw
        )
        source_sha, source_size = _sha256_file(source_path)
        if source_size <= 0:
            raise ArchivePageProblem("input", "empty_file", "原始图片是空文件。")
        source_media = _media_type_for(source_path)
        if source_media is None:
            raise ArchivePageProblem(
                "input", "unsupported_image_type", "原始图片扩展名不受支持。"
            )
        files.append(
            ArchiveFilePlan(
                role=ArchiveFileRole.ORIGINAL.value,
                ordinal=0,
                display_name=source_rel,
                source_path=source_path,
                sha256=source_sha,
                size_bytes=source_size,
                media_type=source_media,
                box=None,
            )
        )
        processed_rel = _safe_relative_path(record["processed_file"])
        processed_path = _resolve_under(context.output_dir, processed_rel)
        if not processed_path.is_file():
            raise ArchivePageProblem(
                "output", "processed_missing", "找不到完整页面输出图片。"
            )
        processed_sha, processed_size = _sha256_file(processed_path)
        if processed_size <= 0:
            raise ArchivePageProblem(
                "output", "empty_file", "完整页面输出图片是空文件。"
            )
        processed_media = _media_type_for(processed_path)
        if processed_media is None:
            raise ArchivePageProblem(
                "output", "unsupported_image_type", "完整页面图片扩展名不受支持。"
            )
        files.append(
            ArchiveFilePlan(
                role=ArchiveFileRole.PAGE.value,
                ordinal=0,
                display_name=processed_rel,
                source_path=processed_path,
                sha256=processed_sha,
                size_bytes=processed_size,
                media_type=processed_media,
                box=None,
            )
        )
        for region in sorted(record["regions"], key=lambda item: item["index"]):
            try:
                region_rel = _safe_relative_path(region["file"])
            except ValueError as error:
                raise ArchivePageProblem(
                    "path", "invalid_region_path", "分区图片路径不是安全的相对路径。"
                ) from error
            region_path = _resolve_under(context.output_dir, region_rel)
            if not region_path.is_file():
                raise ArchivePageProblem(
                    "output", "region_missing", f"找不到分区图片 #{region['index']}。"
                )
            region_sha, region_size = _sha256_file(region_path)
            if region_size <= 0:
                raise ArchivePageProblem(
                    "output", "empty_file", f"分区图片 #{region['index']} 是空文件。"
                )
            region_media = _media_type_for(region_path)
            if region_media is None:
                raise ArchivePageProblem(
                    "output",
                    "unsupported_image_type",
                    f"分区图片 #{region['index']} 扩展名不受支持。",
                )
            box = region["box"]
            files.append(
                ArchiveFilePlan(
                    role=ArchiveFileRole.REGION.value,
                    ordinal=int(region["index"]),
                    display_name=region_rel,
                    source_path=region_path,
                    sha256=region_sha,
                    size_bytes=region_size,
                    media_type=region_media,
                    box=(
                        int(box["x"]),
                        int(box["y"]),
                        int(box["width"]),
                        int(box["height"]),
                    ),
                )
            )
    except ArchivePageProblem:
        raise
    except (OSError, ValueError) as error:
        raise ArchivePageProblem(
            "path", "invalid_output_path", "输出文件路径无效或越出预处理输出目录。"
        ) from error

    texts: list[ArchiveTextPlan] = []
    proofread_status = ArchiveProofreadStatus.MISSING.value
    historical = ("unknown", None, None, None)
    upstream_auth_label: str | None = None
    if context.ocr_index is not None:
        raw_ocr = context.ocr_index.pages.get(validated.page_id)
        if raw_ocr is not None:
            texts.append(_parse_raw_ocr(raw_ocr))
        proofread_ocr = context.ocr_index.annotations.get(validated.page_id)
        if proofread_ocr is not None:
            text_plan, proofread_status, historical, upstream_auth_label = (
                _parse_proofread_ocr(proofread_ocr)
            )
            texts.append(text_plan)
    historical_precision, historical_year, historical_month, historical_day = historical
    page_payload = {
        "page_id": validated.page_id,
        "source_file": files[0].display_name,
        "processed_file": record["processed_file"].replace("\\", "/"),
        "page_type": record["page_type"],
        "classification_confidence": record.get("classification_confidence"),
        "classification_features": record["classification_features"],
        "region_source": record["region_source"],
        "regions": [
            {
                "index": region["index"],
                "file": region["file"].replace("\\", "/"),
                "box": region["box"],
            }
            for region in record["regions"]
        ],
        "preprocess": record["preprocess"],
        "upstream_ocr_status": record.get("model_ocr_status"),
        "upstream_manual_review_status": record.get("manual_review_status"),
        "upstream_authorization_status": record.get("authorization_status"),
        "files": [
            {
                "role": item.role,
                "ordinal": item.ordinal,
                "display_name": item.display_name,
                "sha256": item.sha256,
                "size_bytes": item.size_bytes,
                "box": item.box,
            }
            for item in files
        ],
        "texts": [
            {
                "kind": item.kind,
                "text": item.text,
                "blocks": item.blocks,
                "engine": item.engine,
                "external_status": item.external_status,
                "upstream_updated_at": item.upstream_updated_at,
            }
            for item in texts
        ],
        "proofread_status": proofread_status,
        "historical": {
            "precision": historical_precision,
            "year": historical_year,
            "month": historical_month,
            "day": historical_day,
        },
        "upstream_auth_label": upstream_auth_label,
    }
    fingerprint = hashlib.sha256(_canonical_json(page_payload)).hexdigest()
    return ArchivePagePlan(
        page_index=validated.page_index,
        page_id=validated.page_id,
        content_fingerprint=fingerprint,
        source_file=files[0].display_name,
        processed_file=files[1].display_name,
        page_type=record["page_type"],
        classification_confidence=(
            float(record["classification_confidence"])
            if record.get("classification_confidence") is not None
            else None
        ),
        classification_features=record["classification_features"],
        region_source=record["region_source"],
        preprocess=record["preprocess"],
        files=files,
        texts=texts,
        historical_time_precision=historical_precision,
        historical_year=historical_year,
        historical_month=historical_month,
        historical_day=historical_day,
        proofread_status=proofread_status,
        upstream_ocr_status=record.get("model_ocr_status"),
        upstream_manual_review_status=record.get("manual_review_status"),
        upstream_authorization_status=record.get("authorization_status"),
        upstream_auth_label=upstream_auth_label,
    )


def _preview_token(plan_data: dict[str, Any]) -> str:
    return hashlib.sha256(_canonical_json(plan_data)).hexdigest()


def build_archive_plan(session: Session, request: ArchiveImportRequest) -> ArchivePlan:
    """纯读取式预览规划：不写数据库、不写受保护存储目录、不改动任何源文件。"""

    context = _prepare_manifest_context(request)
    pages_raw = context.manifest["pages"]
    try:
        validated = [
            _validate_record(record, index)
            for index, record in enumerate(pages_raw, start=1)
        ]
    except ArchiveManifestError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    page_id_counts = Counter(item.page_id for item in validated)
    existing_fingerprints = dict(
        session.execute(select(ArchivePage.content_fingerprint, ArchivePage.id)).all()
    )
    same_manifest_pages = {
        page_id: (fingerprint, record_id)
        for page_id, fingerprint, record_id in session.execute(
            select(ArchivePage.page_id, ArchivePage.content_fingerprint, ArchivePage.id)
            .join(ArchiveSource, ArchiveSource.id == ArchivePage.source_id)
            .where(ArchiveSource.manifest_sha256 == context.manifest_sha256)
        )
    }
    replacements = [
        (context.input_dir, "<输入目录>"),
        (context.declared_input, "<输入目录>"),
        (context.output_dir, "<输出目录>"),
        (context.manifest_path.parent, "<清单目录>"),
    ]
    planned_pages: list[ArchivePagePlan] = []
    duplicates: list[ArchiveDuplicatePlan] = []
    failures: list[ArchiveFailurePlan] = []
    for item in validated:
        source_display = _relative_display(
            item.source_file_raw, context.declared_input, context.input_dir
        )
        if item.is_error:
            failures.append(
                ArchiveFailurePlan(
                    page_index=item.page_index,
                    page_id=item.page_id,
                    source_file=source_display,
                    stage="preprocess",
                    error_code="upstream_error",
                    message=_sanitize_message(item.error_message or "", replacements),
                )
            )
            continue
        if page_id_counts[item.page_id] > 1:
            failures.append(
                ArchiveFailurePlan(
                    page_index=item.page_index,
                    page_id=item.page_id,
                    source_file=source_display,
                    stage="manifest",
                    error_code="duplicate_page_id",
                    message="同一 manifest 中 page_id 重复，已跳过冲突页面，未写入任何一页。",
                )
            )
            continue
        try:
            planned = _plan_valid_page(item, context)
        except ArchivePageProblem as problem:
            failures.append(
                ArchiveFailurePlan(
                    page_index=item.page_index,
                    page_id=item.page_id,
                    source_file=source_display,
                    stage=problem.stage,
                    error_code=problem.code,
                    message=_sanitize_message(problem.message, replacements),
                )
            )
            continue
        existing_record_id = existing_fingerprints.get(planned.content_fingerprint)
        if existing_record_id is not None:
            duplicates.append(
                ArchiveDuplicatePlan(
                    page_index=item.page_index,
                    page_id=item.page_id,
                    source_file=planned.source_file,
                    page_type=planned.page_type,
                    classification_confidence=planned.classification_confidence,
                    region_count=len(
                        [
                            file
                            for file in planned.files
                            if file.role == ArchiveFileRole.REGION.value
                        ]
                    ),
                    proofread_status=planned.proofread_status,
                    historical_time_precision=planned.historical_time_precision,
                    historical_year=planned.historical_year,
                    historical_month=planned.historical_month,
                    historical_day=planned.historical_day,
                    upstream_auth_label=planned.upstream_auth_label,
                    existing_page_record_id=existing_record_id,
                )
            )
            continue
        if item.page_id in same_manifest_pages:
            failures.append(
                ArchiveFailurePlan(
                    page_index=item.page_index,
                    page_id=item.page_id,
                    source_file=planned.source_file,
                    stage="manifest",
                    error_code="page_changed_without_manifest_change",
                    message=(
                        "相同 manifest 摘要下已存在同名页面但内容指纹不同；"
                        "请重新生成 manifest 后再预览，未覆盖旧档案。"
                    ),
                )
            )
            continue
        planned_pages.append(planned)
    token_payload = {
        "manifest_sha256": context.manifest_sha256,
        "manifest_path": str(context.manifest_path),
        "input_dir": str(context.input_dir),
        "declared_input": str(context.declared_input),
        "output_dir": str(context.output_dir),
        "ocr_data_dir": str(context.ocr_data_dir) if context.ocr_data_dir else None,
        "pages": [
            {
                "page_index": page.page_index,
                "page_id": page.page_id,
                "fingerprint": page.content_fingerprint,
            }
            for page in planned_pages
        ],
        "duplicates": [
            {
                "page_index": item.page_index,
                "page_id": item.page_id,
                "existing": str(item.existing_page_record_id),
            }
            for item in duplicates
        ],
        "failures": [
            {
                "page_index": item.page_index,
                "page_id": item.page_id,
                "stage": item.stage,
                "error_code": item.error_code,
                "message": item.message,
            }
            for item in failures
        ],
    }
    return ArchivePlan(
        manifest_name=context.manifest_name,
        manifest_sha256=context.manifest_sha256,
        manifest_version=context.manifest_version,
        manifest_path=context.manifest_path,
        input_dir=context.input_dir,
        output_dir=context.output_dir,
        ocr_data_dir=context.ocr_data_dir,
        pages=planned_pages,
        duplicates=duplicates,
        failures=failures,
        preview_token=_preview_token(token_payload),
    )


def _historical_out(
    precision: str, year: int | None, month: int | None, day: int | None
) -> ContentTimeOut:
    return ContentTimeOut(precision=precision, year=year, month=month, day=day)


def preview_archive_import(
    session: Session, request: ArchiveImportRequest
) -> ArchivePreviewOut:
    plan = build_archive_plan(session, request)
    preview_pages: list[ArchivePreviewPageOut] = []
    for item in sorted(
        [*plan.pages, *plan.duplicates], key=lambda page: page.page_index
    ):
        is_duplicate = isinstance(item, ArchiveDuplicatePlan)
        preview_pages.append(
            ArchivePreviewPageOut(
                page_index=item.page_index,
                page_id=item.page_id,
                source_file=item.source_file,
                page_type=item.page_type,
                classification_confidence=item.classification_confidence,
                region_count=(
                    len(
                        [
                            file
                            for file in item.files
                            if file.role == ArchiveFileRole.REGION.value
                        ]
                    )
                    if not is_duplicate
                    else item.region_count
                ),
                proofread_status=item.proofread_status,
                historical_date=_historical_out(
                    item.historical_time_precision,
                    item.historical_year,
                    item.historical_month,
                    item.historical_day,
                ),
                upstream_auth_label=item.upstream_auth_label,
                status="duplicate" if is_duplicate else "new",
                existing_page_record_id=(
                    item.existing_page_record_id if is_duplicate else None
                ),
            )
        )
    return ArchivePreviewOut(
        manifest_name=plan.manifest_name,
        manifest_sha256=plan.manifest_sha256,
        manifest_version=plan.manifest_version,
        preview_token=plan.preview_token,
        total_pages=len(plan.pages) + len(plan.duplicates) + len(plan.failures),
        new_pages=len(plan.pages),
        duplicate_pages=len(plan.duplicates),
        failed_pages=len(plan.failures),
        pages=preview_pages,
        failures=[
            ArchiveFailureOut(
                page_index=item.page_index,
                page_id=item.page_id,
                source_file=item.source_file,
                stage=item.stage,
                error_code=item.error_code,
                message=item.message,
            )
            for item in plan.failures
        ],
    )


def _storage_key_for_sha(sha256: str) -> str:
    return f"{sha256[:2]}/{sha256}"


def _store_archive_file(
    storage_root: Path,
    source_path: Path,
    expected_sha256: str,
    expected_size: int,
) -> str:
    """把文件以只读源复制到受保护内容寻址目录；复制时再次验证哈希。"""

    storage_root.mkdir(parents=True, exist_ok=True)
    storage_root = storage_root.resolve()
    key = _storage_key_for_sha(expected_sha256)
    destination = storage_root / key
    if destination.is_file() and destination.stat().st_size == expected_size:
        return key
    destination.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256()
    size = 0
    temp_name: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb", dir=destination.parent, prefix=".incoming-", delete=False
        ) as temp:
            temp_name = temp.name
            with source_path.open("rb") as source:
                while chunk := source.read(1024 * 1024):
                    digest.update(chunk)
                    size += len(chunk)
                    temp.write(chunk)
        if digest.hexdigest() != expected_sha256 or size != expected_size:
            raise HTTPException(
                status_code=409,
                detail="预览后文件内容发生变化，请重新预览再确认导入。",
            )
        os.replace(temp_name, destination)
        temp_name = None
    except HTTPException:
        raise
    except OSError as error:
        raise HTTPException(
            status_code=422, detail="无法把档案图片复制到受保护存储目录。"
        ) from error
    finally:
        if temp_name is not None:
            try:
                Path(temp_name).unlink(missing_ok=True)
            except OSError:
                pass
    return key


def _source_out(source: ArchiveSource) -> ArchiveSourceOut:
    return ArchiveSourceOut.model_validate(source)


def _failure_out(failure: ArchiveImportFailure) -> ArchiveFailureOut:
    return ArchiveFailureOut(
        page_index=failure.page_index or 0,
        page_id=failure.page_id,
        source_file=failure.source_file,
        stage=failure.stage,
        error_code=failure.error_code,
        message=failure.message,
    )


def _text_out(text: ArchiveTextVersion) -> ArchiveTextOut:
    return ArchiveTextOut(
        kind=text.kind,
        text=text.text,
        blocks=text.blocks,
        engine=text.engine,
        external_status=text.external_status,
        upstream_updated_at=text.upstream_updated_at,
        created_at=text.created_at,
    )


def _file_out(file: ArchiveFile) -> ArchiveFileOut:
    box: ArchiveBoxOut | None = None
    if (
        file.box_x is not None
        and file.box_y is not None
        and file.box_width is not None
        and file.box_height is not None
    ):
        box = ArchiveBoxOut(
            x=file.box_x,
            y=file.box_y,
            width=file.box_width,
            height=file.box_height,
        )
    return ArchiveFileOut(
        id=file.id,
        role=file.role,
        ordinal=file.ordinal,
        display_name=file.display_name,
        media_type=file.media_type,
        size_bytes=file.size_bytes,
        sha256=file.sha256,
        box=box,
    )


def _page_out(session: Session, page: ArchivePage) -> ArchivePageOut:
    region_count = session.scalar(
        select(func.count())
        .select_from(ArchiveFile)
        .where(
            ArchiveFile.archive_page_id == page.id,
            ArchiveFile.role == ArchiveFileRole.REGION.value,
        )
    )
    return ArchivePageOut(
        id=page.id,
        source_id=page.source_id,
        page_id=page.page_id,
        source_file=page.source_file,
        processed_file=page.processed_file,
        page_type=page.page_type,
        classification_confidence=page.classification_confidence,
        region_source=page.region_source,
        region_count=int(region_count or 0),
        historical_date=_historical_out(
            page.historical_time_precision,
            page.historical_year,
            page.historical_month,
            page.historical_day,
        ),
        proofread_status=page.proofread_status,
        review_status=page.review_status,
        authorization_status=page.authorization_status,
        visibility=page.visibility,
        upstream_ocr_status=page.upstream_ocr_status,
        upstream_manual_review_status=page.upstream_manual_review_status,
        upstream_authorization_status=page.upstream_authorization_status,
        upstream_auth_label=page.upstream_auth_label,
        created_at=page.created_at,
    )


def archive_import_detail(
    session: Session, source: ArchiveSource
) -> ArchiveImportDetailOut:
    failures = session.scalars(
        select(ArchiveImportFailure)
        .where(ArchiveImportFailure.source_id == source.id)
        .order_by(ArchiveImportFailure.page_index, ArchiveImportFailure.created_at)
    ).all()
    base = _source_out(source).model_dump()
    return ArchiveImportDetailOut(
        **base,
        failures=[_failure_out(failure) for failure in failures],
    )


def execute_archive_import(
    session: Session,
    operator: User,
    request: ArchiveImportCommitRequest,
    archive_storage_dir: str,
) -> ArchiveImportDetailOut:
    """确认导入：重新规划、核对预览摘要、复制受保护文件并在单事务写库。"""

    plan = build_archive_plan(session, request)
    if plan.manifest_sha256 != request.expected_manifest_sha256:
        raise HTTPException(
            status_code=409,
            detail="manifest.json 在预览后发生变化，请重新预览后再确认导入。",
        )
    if plan.preview_token != request.expected_preview_token:
        raise HTTPException(
            status_code=409,
            detail="预览结果已过期（文件或待导入状态发生变化），请重新预览后再确认导入。",
        )
    storage_root = Path(archive_storage_dir).expanduser().resolve()
    source = ArchiveSource(
        operator_user_id=operator.id,
        manifest_name=plan.manifest_name,
        manifest_sha256=plan.manifest_sha256,
        manifest_version=plan.manifest_version,
        manifest_path=str(plan.manifest_path),
        input_dir=str(plan.input_dir),
        output_dir=str(plan.output_dir),
        ocr_data_dir=str(plan.ocr_data_dir) if plan.ocr_data_dir else None,
        manifest_pages=len(plan.pages) + len(plan.duplicates) + len(plan.failures),
        imported_pages=len(plan.pages),
        duplicate_pages=len(plan.duplicates),
        failed_pages=len(plan.failures),
    )
    try:
        session.add(source)
        session.flush()
        for planned in plan.pages:
            page = ArchivePage(
                source_id=source.id,
                page_id=planned.page_id,
                content_fingerprint=planned.content_fingerprint,
                source_file=planned.source_file,
                processed_file=planned.processed_file,
                page_type=planned.page_type,
                classification_confidence=planned.classification_confidence,
                classification_features=planned.classification_features,
                region_source=planned.region_source,
                preprocess=planned.preprocess,
                historical_time_precision=planned.historical_time_precision,
                historical_year=planned.historical_year,
                historical_month=planned.historical_month,
                historical_day=planned.historical_day,
                proofread_status=planned.proofread_status,
                upstream_ocr_status=planned.upstream_ocr_status,
                upstream_manual_review_status=planned.upstream_manual_review_status,
                upstream_authorization_status=planned.upstream_authorization_status,
                upstream_auth_label=planned.upstream_auth_label,
            )
            session.add(page)
            session.flush()
            for file_plan in planned.files:
                key = _store_archive_file(
                    storage_root,
                    file_plan.source_path,
                    file_plan.sha256,
                    file_plan.size_bytes,
                )
                box = file_plan.box
                session.add(
                    ArchiveFile(
                        archive_page_id=page.id,
                        role=file_plan.role,
                        ordinal=file_plan.ordinal,
                        display_name=file_plan.display_name,
                        storage_key=key,
                        sha256=file_plan.sha256,
                        size_bytes=file_plan.size_bytes,
                        media_type=file_plan.media_type,
                        box_x=box[0] if box else None,
                        box_y=box[1] if box else None,
                        box_width=box[2] if box else None,
                        box_height=box[3] if box else None,
                    )
                )
            for text_plan in planned.texts:
                session.add(
                    ArchiveTextVersion(
                        archive_page_id=page.id,
                        kind=text_plan.kind,
                        text=text_plan.text,
                        blocks=text_plan.blocks,
                        engine=text_plan.engine,
                        external_status=text_plan.external_status,
                        upstream_updated_at=text_plan.upstream_updated_at,
                    )
                )
                if text_plan.kind == ArchiveTextKind.MANUAL_PROOFREAD.value:
                    session.add(
                        ArchiveProofreadRevision(
                            archive_page_id=page.id,
                            version_no=1,
                            status=ArchiveProofreadRevisionStatus.SUBMITTED.value,
                            text=text_plan.text,
                            notes="导入时带入的上游校对文本（非校对工作台人工修改）",
                            uncertain_marks=[],
                            created_by_user_id=operator.id,
                            created_at=utc_now(),
                            submitted_at=utc_now(),
                        )
                    )
        for failure in plan.failures:
            session.add(
                ArchiveImportFailure(
                    source_id=source.id,
                    page_index=failure.page_index,
                    page_id=failure.page_id,
                    source_file=failure.source_file,
                    stage=failure.stage,
                    error_code=failure.error_code,
                    message=failure.message,
                )
            )
        log_audit(
            session,
            actor_user_id=operator.id,
            action="archive.imported",
            resource_type="archive_source",
            resource_id=source.id,
            details={
                "manifest_sha256": plan.manifest_sha256,
                "count": len(plan.pages),
                "imported_pages": len(plan.pages),
                "duplicate_pages": len(plan.duplicates),
                "failed_pages": len(plan.failures),
                "total_pages": len(plan.pages)
                + len(plan.duplicates)
                + len(plan.failures),
            },
        )
        session.commit()
    except HTTPException:
        session.rollback()
        raise
    except Exception:
        session.rollback()
        raise
    return archive_import_detail(session, source)


def get_archive_source_or_404(session: Session, source_id: uuid.UUID) -> ArchiveSource:
    source = session.get(ArchiveSource, source_id)
    if source is None:
        raise HTTPException(status_code=404, detail="找不到这次档案导入记录。")
    return source


def list_archive_sources(
    session: Session, *, limit: int = 20, offset: int = 0
) -> ArchiveSourceListOut:
    total = session.scalar(select(func.count()).select_from(ArchiveSource)) or 0
    rows = session.scalars(
        select(ArchiveSource)
        .order_by(ArchiveSource.created_at.desc(), ArchiveSource.id)
        .limit(limit)
        .offset(offset)
    ).all()
    return ArchiveSourceListOut(
        items=[_source_out(row) for row in rows],
        total=int(total),
        limit=limit,
        offset=offset,
    )


def get_archive_page_or_404(session: Session, record_id: uuid.UUID) -> ArchivePage:
    page = session.get(ArchivePage, record_id)
    if page is None:
        raise HTTPException(status_code=404, detail="找不到这页档案。")
    return page


def list_archive_pages(
    session: Session,
    *,
    source_id: uuid.UUID | None = None,
    page_id: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> ArchivePageListOut:
    conditions = []
    if source_id is not None:
        conditions.append(ArchivePage.source_id == source_id)
    if page_id:
        conditions.append(ArchivePage.page_id == page_id)
    total = (
        session.scalar(select(func.count()).select_from(ArchivePage).where(*conditions))
        or 0
    )
    rows = session.scalars(
        select(ArchivePage)
        .where(*conditions)
        .order_by(ArchivePage.created_at.desc(), ArchivePage.id)
        .limit(limit)
        .offset(offset)
    ).all()
    return ArchivePageListOut(
        items=[_page_out(session, row) for row in rows],
        total=int(total),
        limit=limit,
        offset=offset,
    )


def archive_page_detail(session: Session, page: ArchivePage) -> ArchivePageDetailOut:
    source = session.get(ArchiveSource, page.source_id)
    assert source is not None
    files = session.scalars(
        select(ArchiveFile)
        .where(ArchiveFile.archive_page_id == page.id)
        .order_by(ArchiveFile.ordinal, ArchiveFile.role)
    ).all()
    texts = session.scalars(
        select(ArchiveTextVersion)
        .where(ArchiveTextVersion.archive_page_id == page.id)
        .order_by(ArchiveTextVersion.created_at)
    ).all()
    by_kind = {text.kind: text for text in texts}
    # 追加式识别结果不覆盖旧的导入 OCR 原始文本；页面详情同时给出当前可用识别结果。
    from app.services.ocr.service import get_current_ocr_run, ocr_run_out

    current_ocr = get_current_ocr_run(session, page)
    return ArchivePageDetailOut(
        **_page_out(session, page).model_dump(),
        manifest_name=source.manifest_name,
        manifest_sha256=source.manifest_sha256,
        classification_features=page.classification_features,
        preprocess=page.preprocess,
        files=[_file_out(file) for file in files],
        ocr_raw=(
            _text_out(by_kind[ArchiveTextKind.OCR_RAW.value])
            if ArchiveTextKind.OCR_RAW.value in by_kind
            else None
        ),
        ocr_current=ocr_run_out(session, current_ocr)
        if current_ocr is not None
        else None,
        proofread=(
            _text_out(by_kind[ArchiveTextKind.MANUAL_PROOFREAD.value])
            if ArchiveTextKind.MANUAL_PROOFREAD.value in by_kind
            else None
        ),
    )


def archive_file_path(
    session: Session, storage_root: str, file_id: uuid.UUID
) -> tuple[Path, ArchiveFile]:
    file = session.get(ArchiveFile, file_id)
    if file is None:
        raise HTTPException(status_code=404, detail="找不到这个档案文件。")
    root = Path(storage_root).expanduser().resolve()
    try:
        key_path = Path(*PurePosixPath(file.storage_key).parts)
        candidate = (root / key_path).resolve()
        if not candidate.is_relative_to(root) or not candidate.is_file():
            raise HTTPException(status_code=404, detail="档案文件不在受保护存储中。")
    except (OSError, ValueError) as error:
        raise HTTPException(
            status_code=404, detail="档案文件不在受保护存储中。"
        ) from error
    return candidate, file
