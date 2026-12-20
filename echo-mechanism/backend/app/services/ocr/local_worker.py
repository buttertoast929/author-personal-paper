"""固定入口的本地 OCR worker（由 Echo backend 的 LocalOcrProvider 调用）。

只接受一个本地图片路径；只把结果 JSON 写到 stdout。不读取/写入任何其他文件，
不联网，不接收任意命令行。运行环境是独立 backend/.ocr-venv（RapidOCR + onnxruntime）。
"""

from __future__ import annotations

import argparse
import importlib.metadata
import io
import json
import logging
import math
import sys
from contextlib import redirect_stdout
from typing import Any


def _as_float(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _box_to_points(box: Any) -> list[list[float]] | None:
    try:
        if hasattr(box, "tolist"):
            box = box.tolist()
        points = [
            [round(float(point[0]), 2), round(float(point[1]), 2)] for point in box
        ]
    except (TypeError, ValueError, IndexError):
        return None
    return points if len(points) >= 3 else None


def _line_blocks(
    txts: Any, boxes: Any, scores: Any
) -> tuple[str, list[dict[str, Any]], float | None]:
    texts = list(txts or [])
    box_list = list(boxes) if boxes is not None else []
    score_list = list(scores) if scores is not None else []
    blocks: list[dict[str, Any]] = []
    numeric_scores: list[float] = []
    for index, value in enumerate(texts, start=1):
        if not isinstance(value, str) or not value.strip():
            continue
        block: dict[str, Any] = {"id": f"line-{index}", "text": value.strip()}
        if index - 1 < len(box_list):
            points = _box_to_points(box_list[index - 1])
            if points:
                xs = [point[0] for point in points]
                ys = [point[1] for point in points]
                block.update(
                    {
                        "points": points,
                        "bbox": [min(xs), min(ys), max(xs), max(ys)],
                        "coordinate_source": "rapidocr",
                    }
                )
        if index - 1 < len(score_list):
            score = _as_float(score_list[index - 1])
            if score is not None:
                block["confidence"] = round(score, 4)
                numeric_scores.append(score)
        blocks.append(block)
    raw_text = "\n".join(block["text"] for block in blocks)
    confidence = (
        round(sum(numeric_scores) / len(numeric_scores), 4) if numeric_scores else None
    )
    return raw_text, blocks, confidence


def run_local_ocr(image_path: str) -> dict[str, Any]:
    from rapidocr import RapidOCR

    version = importlib.metadata.version("rapidocr")
    engine = RapidOCR()
    with redirect_stdout(io.StringIO()):
        result = engine(image_path)
    txts = getattr(result, "txts", None)
    boxes = getattr(result, "boxes", None)
    scores = getattr(result, "scores", None)
    if txts is None and isinstance(result, (tuple, list)):
        # RapidOCR 旧版返回 (rows, elapse)；兼容 rows=[box, text, score]。
        rows = (
            result[0]
            if len(result) == 2 and not isinstance(result[0], (str, bytes))
            else result
        )
        if isinstance(rows, (list, tuple)):
            txts, boxes, scores = [], [], []
            for row in rows:
                if isinstance(row, (list, tuple)) and len(row) >= 3:
                    boxes.append(row[0])
                    txts.append(row[1])
                    scores.append(row[2])
    raw_text, blocks, confidence = _line_blocks(txts, boxes, scores)
    return {
        "provider": "local",
        "model": "PP-OCRv6_det_small + PP-OCRv6_rec_small + cls",
        "model_version": f"rapidocr {version}",
        "raw_text": raw_text,
        "blocks": blocks,
        "confidence": confidence,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", required=True)
    args = parser.parse_args()
    logging.basicConfig(level=logging.ERROR)
    try:
        payload = run_local_ocr(args.image)
        output = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        sys.stdout.buffer.write(output)
        sys.stdout.buffer.flush()
        return 0
    except Exception as error:  # noqa: BLE001 - worker 必须返回非零，由父进程分类
        sys.stderr.write(f"{type(error).__name__}: {str(error)[:300]}\n")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
