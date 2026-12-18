"""档案导入测试的虚构图片、manifest 与 OCR 校对数据工厂。

只生成小型合成 PNG 与虚构短文本；不读取任何真实扫描、真实 OCR 或数据库。
"""

from __future__ import annotations

import json
import struct
import zlib
from pathlib import Path
from typing import Any


def fictional_png(
    width: int = 32, height: int = 40, rgb: tuple[int, int, int] = (240, 236, 220)
) -> bytes:
    """生成一个真实可识别的微型 RGB PNG（仅用于导入关联与哈希测试）。"""

    def chunk(kind: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + kind
            + data
            + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
        )

    raw = b"".join(b"\x00" + bytes(rgb) * width for _ in range(height))
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )


def _write_png(path: Path, rgb: tuple[int, int, int]) -> bytes:
    data = fictional_png(rgb=rgb)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return data


def _success_record(
    page_id: str,
    source_file: str,
    processed_file: str,
    region_file: str,
) -> dict[str, Any]:
    return {
        "page_id": page_id,
        "source_file": source_file,
        "processed_file": processed_file,
        "page_type": "text",
        "classification_confidence": 0.65,
        "classification_features": {
            "nonwhite_ratio": 0.12,
            "edge_ratio": 0.04,
            "large_region_ratio": 0.0,
            "gray_std": 33.3,
        },
        "region_source": "automatic",
        "regions": [
            {
                "index": 1,
                "box": {"x": 4, "y": 5, "width": 20, "height": 24},
                "file": region_file,
            }
        ],
        "preprocess": {
            "original_size": {"width": 32, "height": 40},
            "crop_box": {"x": 0, "y": 0, "width": 32, "height": 40},
            "perspective_corrected": False,
            "estimated_skew_angle": 0.0,
            "deskewed": False,
        },
        "model_ocr_status": "pending",
        "manual_review_status": "pending",
        "authorization_status": "pending",
    }


def build_fictional_archive(
    root: Path,
    *,
    with_ocr: bool = False,
    with_error: bool = False,
    with_missing: bool = False,
) -> dict[str, Any]:
    """在临时目录内搭建带中文/空格路径的虚构预处理输出与 OCR 校对数据。"""

    input_dir = root / "北秋 虚构原图"
    output_dir = root / "北秋 虚构预处理输出"
    ocr_root = root / "北秋 虚构 OCR 校对"
    ocr_data_dir = ocr_root / "data"
    input_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)

    page_id = "虚构页_001"
    source_rel = "虚构 页 001.png"
    processed_rel = "pages\\虚构 页 001.png"
    region_rel = "regions\\虚构页_001\\虚构页_001_r01.png"
    original_path = input_dir / source_rel
    processed_path = output_dir / Path(*processed_rel.split("\\"))
    region_path = output_dir / Path(*region_rel.split("\\"))
    original_bytes = _write_png(original_path, (238, 230, 210))
    processed_bytes = _write_png(processed_path, (245, 240, 225))
    region_bytes = _write_png(region_path, (250, 246, 230))
    pages = [
        _success_record(page_id, str(original_path), processed_rel, region_rel),
    ]
    if with_error:
        bad_path = input_dir / "坏 页 002.jpg"
        bad_path.write_bytes(b"fictional-invalid-image-bytes")
        pages.append(
            {
                "page_id": "坏页_002",
                "source_file": str(bad_path),
                "status": "error",
                "error": f"无法读取图片：{bad_path}",
            }
        )
    if with_missing:
        # 原图存在，但预处理声称的完整页面图缺失，应作为本页失败而不是整批丢失其他页。
        missing_source = input_dir / "缺 页 003.png"
        _write_png(missing_source, (231, 231, 231))
        missing_record = _success_record(
            "缺页_003",
            str(missing_source),
            "pages\\缺 页 003.png",
            "regions\\缺页_003\\缺页_003_r01.png",
        )
        pages.append(missing_record)
    manifest = {
        "version": "1.0",
        "description": "完全虚构的导入自动化测试清单",
        "input_dir": str(input_dir),
        "output_dir": str(output_dir),
        "pages": pages,
    }
    manifest_path = output_dir / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    raw_text = "虚构 OCR 原始文本：第一行\n第二行也完全虚构"
    proofread_text = "虚构人工校对文本：只用于测试。"
    if with_ocr:
        pages_dir = ocr_data_dir / "pages"
        annotations_dir = ocr_data_dir / "annotations"
        pages_dir.mkdir(parents=True, exist_ok=True)
        annotations_dir.mkdir(parents=True, exist_ok=True)
        (pages_dir / f"{page_id}.json").write_text(
            json.dumps(
                {
                    "page_id": page_id,
                    "image": f"{page_id}.png",
                    "source": "fictional-ocr-engine-v1",
                    "blocks": [
                        {
                            "id": "b1",
                            "bbox": [2, 2, 28, 18],
                            "text": raw_text,
                            "raw_qwen": raw_text,
                            "raw_glm": raw_text,
                            "conf": 0.91,
                        }
                    ],
                    "merged_text": raw_text,
                    "meta": {"page_type": "正文", "auth_level": "公开"},
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        (annotations_dir / f"{page_id}.json").write_text(
            json.dumps(
                {
                    "page_id": page_id,
                    "text": proofread_text,
                    "meta": {
                        "author": "虚构校对者",
                        "date": "1952-03-12",
                        "page_type": "正文",
                        "auth_level": "公开",
                        "sensitive": [],
                        "note": "完全虚构",
                    },
                    "status": "done",
                    "updated_at": "2026-01-02T03:04:05",
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
    return {
        "root": root,
        "manifest_path": manifest_path,
        "input_dir": input_dir,
        "output_dir": output_dir,
        "ocr_root": ocr_root,
        "ocr_data_dir": ocr_data_dir,
        "manifest": manifest,
        "page_id": page_id,
        "original_path": original_path,
        "processed_path": processed_path,
        "region_path": region_path,
        "original_bytes": original_bytes,
        "processed_bytes": processed_bytes,
        "region_bytes": region_bytes,
        "raw_text": raw_text,
        "proofread_text": proofread_text,
    }


def import_payload(fixture: dict[str, Any], *, use_ocr: bool = False) -> dict[str, str]:
    payload = {
        "manifest_path": str(fixture["manifest_path"]),
        "output_dir": str(fixture["output_dir"]),
    }
    if use_ocr:
        # 传入 ocr_proof 根目录（而非 data），覆盖自动识别 data 子目录。
        payload["ocr_data_dir"] = str(fixture["ocr_root"])
    return payload
