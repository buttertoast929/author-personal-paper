"""独立 OCR 评估 CLI：参考/假设都是本地 JSON；不调用模型，不把 confidence 当准确率。

用法（在 echo-mechanism 根：
  python scripts/eval_ocr.py --references <虚构参考目录> --hypotheses <识别结果目录> --json-out <报告.json>
可选 --telemetry <电测JSON>：按 page_id 提供 peak_vram_mb / manual_correction_seconds。
参考 JSON 可含 {"segments":[...]} 或 {"text":"..."}；假设 JSON 可为 Echo run（structured_result/raw_text/status）。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from app.services.ocr.evaluation import evaluate_dataset, load_json_dir


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--references", required=True)
    parser.add_argument("--hypotheses", required=True)
    parser.add_argument("--telemetry", default="")
    parser.add_argument("--json-out", default="")
    args = parser.parse_args()
    telemetry = (
        json.loads(Path(args.telemetry).read_text(encoding="utf-8-sig"))
        if args.telemetry
        else {}
    )
    report = evaluate_dataset(
        load_json_dir(Path(args.references)),
        load_json_dir(Path(args.hypotheses)),
        telemetry,
    )
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.json_out:
        Path(args.json_out).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
