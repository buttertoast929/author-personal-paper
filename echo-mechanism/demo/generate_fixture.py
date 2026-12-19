"""用 Pillow 和本机 Windows 中文字体生成《未寄出的四季》完全虚构模拟扫描件。

产物是“模拟纸张图片 + 模拟 OCR 数据”，不是对真实纸张拍了照，也不是真实 OCR 结果。
"""

from __future__ import annotations

import json
import math
import random
import shutil
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from .fictional_book import (
    BOOK_TITLE,
    DATA_NOTICE,
    PAGES,
    all_ocr_errors,
    clean_page_text,
    fixture_summary,
    raw_page_text,
    raw_region_text,
)

WIDTH, HEIGHT = 960, 1350
FONT_DIR = Path(r"C:\Windows\Fonts")
FONT_BODY = FONT_DIR / "msyh.ttc"
FONT_BOLD = FONT_DIR / "msyhbd.ttc"
FONT_KAI = FONT_DIR / "simkai.ttf"
FALLBACK_FONT = FONT_DIR / "simsun.ttc"

CHAPTER_COLORS = {
    "封面": ((117, 91, 63), (243, 233, 208)),
    "说明": ((105, 108, 95), (239, 237, 218)),
    "春": ((84, 126, 92), (239, 245, 225)),
    "夏": ((58, 119, 143), (229, 243, 246)),
    "秋": ((157, 104, 55), (249, 238, 216)),
    "冬": ((87, 103, 139), (232, 238, 248)),
    "空白": ((120, 112, 96), (248, 246, 238)),
    "后记": ((112, 90, 68), (244, 235, 220)),
}


def _font(path: Path, size: int) -> ImageFont.FreeTypeFont:
    candidate = path if path.exists() else FALLBACK_FONT
    if not candidate.exists():
        raise RuntimeError("找不到可显示中文的本机字体（Windows 字体目录）")
    return ImageFont.truetype(str(candidate), size=size)


def _wrap(
    draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, width: int
) -> list[str]:
    lines: list[str] = []
    for paragraph in text.split("\n"):
        if not paragraph:
            lines.append("")
            continue
        current = ""
        for ch in paragraph:
            trial = current + ch
            if current and draw.textlength(trial, font=font) > width:
                lines.append(current)
                current = ch
            else:
                current = trial
        if current:
            lines.append(current)
    return lines


def _draw_paragraph(
    draw: ImageDraw.ImageDraw,
    text: str,
    box: tuple[int, int, int, int],
    *,
    size: int,
    line_height: int,
    color: tuple[int, int, int] = (54, 46, 38),
    bold: bool = False,
    max_lines: int | None = None,
) -> int:
    x, y, width, height = box
    bottom = y + height
    font = _font(FONT_BOLD if bold else FONT_BODY, size)
    lines = _wrap(draw, text, font, width)
    if max_lines is not None:
        lines = lines[:max_lines]
    for line in lines:
        if y + line_height > bottom:
            break
        draw.text((x, y), line, font=font, fill=color)
        y += line_height
    return y


def _paper(chapter: str, page_id: str, rng: random.Random) -> Image.Image:
    ink, paper = CHAPTER_COLORS.get(chapter, CHAPTER_COLORS["说明"])
    image = Image.new("RGB", (WIDTH, HEIGHT), (248, 244, 234))
    draw = ImageDraw.Draw(image)
    # 淡纸纹：随机极浅横线和小点，纯本地确定性伪随机。
    for _ in range(700):
        x = rng.randrange(30, WIDTH - 30)
        y = rng.randrange(30, HEIGHT - 30)
        shade = rng.randrange(239, 248)
        draw.point((x, y), fill=(shade, shade - 2, shade - 8))
    for y in range(208, HEIGHT - 110, 52):
        draw.line((62, y, WIDTH - 62, y), fill=(233, 225, 210), width=1)
    draw.rounded_rectangle(
        (28, 28, WIDTH - 28, HEIGHT - 28), radius=12, outline=(205, 191, 166), width=2
    )
    draw.rounded_rectangle(
        (42, 42, WIDTH - 42, HEIGHT - 42), radius=8, outline=(230, 219, 197), width=1
    )
    # 章节色条与页眉。
    draw.rounded_rectangle(
        (60, 62, 186, 98), radius=16, fill=paper, outline=ink, width=1
    )
    draw.text((78, 68), f"{chapter} · 虚构", font=_font(FONT_BOLD, 20), fill=ink)
    draw.text(
        (210, 68),
        f"{BOOK_TITLE} · 全虚构演示样本",
        font=_font(FONT_BODY, 22),
        fill=(105, 91, 72),
    )
    draw.text(
        (WIDTH - 180, 68), page_id, font=_font(FONT_BOLD, 20), fill=(134, 112, 85)
    )
    draw.line((60, 112, WIDTH - 60, 112), fill=(180, 158, 122), width=2)
    # 页脚与醒目“全虚构”印记。
    draw.line(
        (60, HEIGHT - 108, WIDTH - 60, HEIGHT - 108), fill=(190, 171, 139), width=1
    )
    draw.text(
        (68, HEIGHT - 88), DATA_NOTICE, font=_font(FONT_BOLD, 22), fill=(137, 85, 63)
    )
    draw.text(
        (WIDTH - 172, HEIGHT - 88),
        "ECHO · DEMO",
        font=_font(FONT_BODY, 19),
        fill=(140, 120, 94),
    )
    return image


def _illustration(
    draw: ImageDraw.ImageDraw, page: dict[str, Any], rng: random.Random
) -> None:
    kind = page["kind"]
    ink = CHAPTER_COLORS.get(page["chapter"], CHAPTER_COLORS["说明"])[0]
    if kind == "cover":
        # 四季四格：嫩芽、日光、落叶、雪点。
        for i, (color, label) in enumerate(
            [
                ((119, 155, 100), "春"),
                ((191, 147, 78), "夏"),
                ((173, 99, 63), "秋"),
                ((116, 137, 163), "冬"),
            ]
        ):
            cx = 515 + i * 98
            draw.ellipse((cx - 38, 280, cx + 38, 356), outline=color, width=4)
            draw.text((cx - 14, 301), label, font=_font(FONT_KAI, 28), fill=color)
        draw.line((120, 1140, 840, 1140), fill=(177, 150, 112), width=2)
        draw.ellipse((700, 190, 820, 310), outline=(206, 165, 107), width=3)
        draw.text((724, 232), "四时", font=_font(FONT_KAI, 34), fill=(173, 124, 69))
    elif kind == "drawing":
        # 纸鸢：菱形、十字骨架、尾巴。
        cx, cy = 675, 365
        points = [(cx, cy - 98), (cx + 78, cy), (cx, cy + 98), (cx - 78, cy)]
        draw.line(points + [points[0]], fill=ink, width=4)
        draw.line((cx - 78, cy, cx + 78, cy), fill=ink, width=2)
        draw.line((cx, cy - 98, cx, cy + 98), fill=ink, width=2)
        for i in range(5):
            t = i * 45
            draw.arc(
                (cx - 120, cy + 100 + t, cx + 8, cy + 180 + t),
                200,
                350,
                fill=(177, 117, 76),
                width=2,
            )
        draw.line((270, 290, 850, 290), fill=(219, 201, 172), width=1)
    elif kind == "mixed_art":
        # 汽水瓶与小气泡。
        x, y = 730, 930
        draw.rounded_rectangle((x, y, x + 96, y + 160), radius=22, outline=ink, width=4)
        draw.rectangle((x + 30, y - 28, x + 66, y), outline=ink, width=3)
        for r in (12, 18, 9):
            draw.ellipse(
                (x + 38 - r, y + 45 - r, x + 38 + r, y + 45 + r),
                outline=(143, 169, 153),
                width=2,
            )
        draw.line((x + 14, y + 103, x + 80, y + 103), fill=(192, 151, 98), width=3)
        draw.text(
            (x - 40, y + 180),
            "夏 · 2019",
            font=_font(FONT_KAI, 26),
            fill=(105, 122, 124),
        )
    elif kind == "anonymous":
        # 信封和未署名的封口。
        x, y, w, h = 665, 920, 185, 122
        draw.rectangle((x, y, x + w, y + h), outline=ink, width=4)
        draw.line((x, y, x + w // 2, y + 68, x + w, y), fill=ink, width=3)
        draw.text(
            (x + 26, y + h + 20), "寄给读到这里的你", font=_font(FONT_KAI, 26), fill=ink
        )
    elif kind == "blank":
        draw.rectangle((100, 300, WIDTH - 100, 1040), outline=(226, 219, 203), width=1)
        draw.text(
            (335, 630),
            "这一页，留给未来的四季",
            font=_font(FONT_KAI, 36),
            fill=(188, 175, 149),
        )
    elif page["chapter"] in CHAPTER_COLORS:
        # 四季小装饰：简笔枝/叶/风/雪。
        color = ink
        if page["chapter"] == "春":
            for i in range(5):
                draw.ellipse(
                    (790 + i * 12, 1005 - i * 10, 819 + i * 12, 1034 - i * 10),
                    outline=(137, 159, 112),
                    width=2,
                )
        elif page["chapter"] == "夏":
            for i in range(8):
                a = i * math.pi / 4
                draw.line(
                    (850, 1010, 850 + math.cos(a) * 45, 1010 + math.sin(a) * 45),
                    fill=(196, 155, 90),
                    width=3,
                )
        elif page["chapter"] == "秋":
            for i in range(5):
                draw.arc(
                    (780 + i * 18, 1000 - i * 13, 850 + i * 18, 1070 - i * 13),
                    200,
                    360,
                    fill=(170, 112, 67),
                    width=3,
                )
        elif page["chapter"] == "冬":
            for dx, dy in [
                (-45, 0),
                (45, 0),
                (0, -45),
                (0, 45),
                (-30, -30),
                (30, 30),
                (-30, 30),
                (30, -30),
            ]:
                draw.line(
                    (850 + dx, 1015 + dy, 850 + dx // 2, 1015 + dy // 2),
                    fill=(124, 145, 172),
                    width=3,
                )


def _region_boxes(page: dict[str, Any]) -> list[tuple[int, int, int, int]]:
    regions = page["regions"]
    if page["kind"] == "drawing":
        return [(72, 555, 816, 650)]
    if len(regions) == 1:
        return [(72, 238, 816, 900)]
    if len(regions) == 2:
        return [(72, 238, 816, 425), (72, 684, 816, 425)]
    return [(72, 238, 816, 300), (72, 550, 816, 300), (72, 862, 816, 300)]


def _draw_page(page: dict[str, Any], rng: random.Random) -> Image.Image:
    image = _paper(page["chapter"], page["id"], rng)
    draw = ImageDraw.Draw(image)
    ink = CHAPTER_COLORS.get(page["chapter"], CHAPTER_COLORS["说明"])[0]
    # 标题自适应字号。
    title_size = 48
    title_font = _font(FONT_KAI, title_size)
    while (
        draw.textlength(page["heading"], font=title_font) > WIDTH - 140
        and title_size > 30
    ):
        title_size -= 2
        title_font = _font(FONT_KAI, title_size)
    draw.text((72, 136), page["heading"], font=title_font, fill=(53, 43, 34))
    draw.line((72, 203, 230, 203), fill=ink, width=3)
    _illustration(draw, page, rng)
    boxes = _region_boxes(page)
    if len(page["regions"]) == 1:
        region = page["regions"][0]
        label = f"{region['author']} · 虚构"
        draw.text((72, 244), label, font=_font(FONT_BOLD, 20), fill=ink)
        box = (boxes[0][0], boxes[0][1] + 42, boxes[0][2], boxes[0][3] - 46)
        size, lh = 28, 47
        if page["chapter"] in {"封面", "空白"}:
            size, lh = 30, 52
        _draw_paragraph(draw, region["text"], box, size=size, line_height=lh)
    else:
        for index, (region, box) in enumerate(zip(page["regions"], boxes), start=1):
            label = f"{region.get('label') or '留言' + str(index)} · {region['author']}"
            draw.text((box[0], box[1] - 38), label, font=_font(FONT_BOLD, 22), fill=ink)
            draw.rounded_rectangle(
                (box[0] - 10, box[1] - 4, box[0] + box[2] + 10, box[1] + box[3] + 8),
                radius=8,
                outline=(221, 211, 192),
                width=1,
            )
            _draw_paragraph(
                draw,
                region["text"],
                box,
                size=27,
                line_height=43,
                max_lines=8 if len(page["regions"]) == 2 else 6,
            )
    return image


def generate_fixture(root: Path, *, force: bool = False) -> dict[str, Any]:
    """在 `root` 生成 24 页完全虚构图片、manifest 与模拟 OCR；不含 true 标注/真实资料。"""

    root = Path(root)
    if root.exists() and not force:
        if (root / "manifest.json").exists() and (
            root / "sample-summary.json"
        ).exists():
            return json.loads(
                (root / "sample-summary.json").read_text(encoding="utf-8")
            )
        raise RuntimeError(
            f"样本目录已存在但不完整，请先安全删除演示目录或使用 force：{root}"
        )
    if root.exists():
        shutil.rmtree(root)
    input_dir = root / "input"
    pages_dir = root / "pages"
    ocr_dir = root / "ocr"
    for folder in (input_dir, pages_dir, ocr_dir / "data" / "pages"):
        folder.mkdir(parents=True, exist_ok=True)
    rng = random.Random(20261220)
    manifest_pages: list[dict[str, Any]] = []
    for page in PAGES:
        image = _draw_page(page, rng)
        page_path = pages_dir / f"{page['id']}.png"
        image.save(page_path, "PNG", optimize=True)
        shutil.copy2(page_path, input_dir / f"{page['id']}.png")
        boxes = _region_boxes(page)
        region_entries = []
        blocks = []
        for index, (region, box) in enumerate(zip(page["regions"], boxes), start=1):
            x, y, w, h = box
            region_path = (
                root / "regions" / page["id"] / f"{page['id']}_r{index:02d}.png"
            )
            region_path.parent.mkdir(parents=True, exist_ok=True)
            image.crop((x, y, x + w, y + h)).save(region_path, "PNG", optimize=True)
            raw_region = raw_region_text(region)
            region_entries.append(
                {
                    "index": index,
                    "box": {"x": x, "y": y, "width": w, "height": h},
                    "file": f"regions/{page['id']}/{page['id']}_r{index:02d}.png",
                }
            )
            blocks.append(
                {
                    "id": f"r{index}",
                    "bbox": [x, y, x + w, y + h],
                    "text": raw_region,
                    "raw_qwen": raw_region,
                    "raw_glm": raw_region,
                    "conf": round(rng.uniform(0.83, 0.96), 2),
                }
            )
        manifest_pages.append(
            {
                "page_id": page["id"],
                "source_file": str(input_dir / f"{page['id']}.png"),
                "processed_file": f"pages/{page['id']}.png",
                "page_type": page["page_type"],
                "classification_confidence": 0.96,
                "classification_features": {
                    "nonwhite_ratio": 0.19,
                    "edge_ratio": 0.05,
                    "large_region_ratio": 0.0,
                    "gray_std": 24.1,
                },
                "region_source": "manual",
                "regions": region_entries,
                "preprocess": {
                    "original_size": {"width": WIDTH, "height": HEIGHT},
                    "crop_box": {"x": 0, "y": 0, "width": WIDTH, "height": HEIGHT},
                    "perspective_corrected": False,
                    "estimated_skew_angle": 0.0,
                    "deskewed": False,
                },
                "model_ocr_status": "pending",
                "manual_review_status": "pending",
                "authorization_status": "pending",
            }
        )
        ocr_doc = {
            "page_id": page["id"],
            "image": f"{page['id']}.png",
            "source": "fictional-ocr-simulator-v1（全虚构模拟，非真实OCR）",
            "blocks": blocks,
            "merged_text": raw_page_text(page),
            "meta": {"page_type": page["page_type"], "auth_level": "仅演示"},
        }
        (ocr_dir / "data" / "pages" / f"{page['id']}.json").write_text(
            json.dumps(ocr_doc, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    manifest = {
        "version": "1.0",
        "description": "《未寄出的四季》完全虚构演示样本；模拟纸张与模拟OCR，不是真实扫描资料。",
        "input_dir": str(input_dir),
        "output_dir": str(root),
        "pages": manifest_pages,
    }
    (root / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    reference = {
        "notice": "仅供人工体验时核对模拟OCR错误；不是真实 OCR，不进入 ocr/data/pages。",
        "pages": [
            {
                "page_id": p["id"],
                "clean_text": clean_page_text(p),
                "simulated_ocr_raw": raw_page_text(p),
                "errors": [
                    {"right": a, "wrong": b}
                    for a, b in [pair for r in p["regions"] for pair in r["errors"]]
                ],
            }
            for p in PAGES
        ],
        "errors": all_ocr_errors(),
    }
    (root / "校对参考-全虚构.json").write_text(
        json.dumps(reference, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    summary = fixture_summary()
    summary.update(
        {
            "root": str(root),
            "manifest_path": str(root / "manifest.json"),
            "output_dir": str(root),
            "ocr_data_dir": str(ocr_dir),
            "input_dir": str(input_dir),
            "simulated_ocr_only": True,
        }
    )
    (root / "sample-summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return summary


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="生成《未寄出的四季》完全虚构 24 页样本"
    )
    parser.add_argument(
        "--output",
        default=str(
            Path(__file__).resolve().parent / "runtime" / "fixtures" / BOOK_TITLE
        ),
    )
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    result = generate_fixture(Path(args.output), force=args.force)
    print(json.dumps(result, ensure_ascii=False, indent=2))
