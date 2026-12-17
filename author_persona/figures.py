"""Hand-built SVG figures (no plotting dependencies)."""

from __future__ import annotations

import math
import unicodedata
from xml.sax.saxutils import escape

INK = "#24313a"
MUTED = "#6f756f"
GRID = "#ddd5c8"
PAPER = "#fffdf8"
FONT_FAMILY = (
    "'Noto Sans SC','Source Han Sans SC','PingFang SC','Microsoft YaHei',"
    "'Helvetica Neue',Arial,sans-serif"
)
FONT_SIZE_LEGEND = 13.5
DEFAULT_COLORS = [
    "#2f5679",
    "#b5532f",
    "#4f7c62",
    "#7b5aa6",
    "#c08a2c",
    "#3c7e8c",
    "#9a4d68",
    "#5f6d2f",
]


def author_colors(count: int) -> list[str]:
    """Return a stable, readable colour palette for *count* authors."""

    colors = list(DEFAULT_COLORS[:count])
    extra = count - len(colors)
    for index in range(extra):
        # Golden-angle hues for corpora with more than eight authors.
        hue = (23 + (len(DEFAULT_COLORS) + index) * 137.508) % 360
        colors.append(_hsl_to_hex(hue, 0.36, 0.36))
    return colors


def _hsl_to_hex(h: float, s: float, lightness: float) -> str:
    c = (1 - abs(2 * lightness - 1)) * s
    x = c * (1 - abs((h / 60) % 2 - 1))
    m = lightness - c / 2
    if h < 60:
        r, g, b = c, x, 0
    elif h < 120:
        r, g, b = x, c, 0
    elif h < 180:
        r, g, b = 0, c, x
    elif h < 240:
        r, g, b = 0, x, c
    elif h < 300:
        r, g, b = x, 0, c
    else:
        r, g, b = c, 0, x
    return "#{:02x}{:02x}{:02x}".format(
        round((r + m) * 255), round((g + m) * 255), round((b + m) * 255)
    )


def _text_width(text: str, size: float) -> float:
    width = 0.0
    for ch in text:
        if ch == " ":
            width += 0.32 * size
        elif unicodedata.east_asian_width(ch) in ("W", "F"):
            width += 1.0 * size
        else:
            width += 0.56 * size
    return width


def _text(
    x: float,
    y: float,
    text: str,
    *,
    size: float = 13,
    anchor: str = "start",
    weight: str = "400",
    fill: str = INK,
    opacity: float | None = None,
    transform: str | None = None,
) -> str:
    attrs = [
        f'x="{x:.2f}"',
        f'y="{y:.2f}"',
        f'font-size="{size}"',
        f'text-anchor="{anchor}"',
        f'fill="{fill}"',
        f'font-weight="{weight}"',
    ]
    if opacity is not None:
        attrs.append(f'opacity="{opacity}"')
    if transform:
        attrs.append(f'transform="{transform}"')
    return f"<text {' '.join(attrs)}>{escape(text)}</text>"


def _svg(width: int, height: int, title: str, desc: str, body: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}">\n'
        f"<title>{escape(title)}</title>\n"
        f"<desc>{escape(desc)}</desc>\n"
        f'<rect x="0" y="0" width="{width}" height="{height}" fill="{PAPER}"/>\n'
        f'<g font-family="{FONT_FAMILY}">\n{body}\n</g>\n'
        "</svg>"
    )


# ---------------------------------------------------------------------------
# Legend helpers
# ---------------------------------------------------------------------------

def _layout_legend(
    names: list[str],
    max_width: float,
    font_size: float = FONT_SIZE_LEGEND,
) -> list[list[tuple[int, float, float]]]:
    """Return legend rows as (item_index, x, item_width) triples."""

    swatch = 24.0
    gap = 26.0
    rows: list[list[tuple[int, float, float]]] = []
    current: list[tuple[int, float, float]] = []
    cursor = 0.0
    for index, name in enumerate(names):
        item_width = swatch + 5 + _text_width(name, font_size)
        if current and cursor + item_width > max_width:
            rows.append(current)
            current = []
            cursor = 0.0
        current.append((index, cursor, item_width))
        cursor += item_width + gap
        if cursor - gap > max_width and len(current) == 1:
            rows.append(current)
            current = []
            cursor = 0.0
    if current:
        rows.append(current)
    # Re-centre each row and apply a consistent left origin later.
    return rows


def _render_legend_rows(
    rows: list[list[tuple[int, float, float]]],
    names: list[str],
    colors: list[str],
    *,
    origin_x: float,
    top_y: float,
    row_height: float = 24.0,
) -> tuple[str, float]:
    parts: list[str] = []
    for row_index, row in enumerate(rows):
        row_width = row[-1][1] + row[-1][2]
        start_x = origin_x - row_width / 2
        baseline = top_y + row_index * row_height
        for item_index, offset, _item_width in row:
            x = start_x + offset
            color = colors[item_index]
            parts.append(
                f'<line x1="{x:.2f}" y1="{baseline - 4:.2f}" x2="{x + 16:.2f}" '
                f'y2="{baseline - 4:.2f}" stroke="{color}" stroke-width="2.6" '
                f'stroke-linecap="round"/>'
            )
            parts.append(
                f'<circle cx="{x + 8:.2f}" cy="{baseline - 4:.2f}" r="3.2" '
                f'fill="{color}" stroke="{PAPER}" stroke-width="1"/>'
            )
            parts.append(
                _text(x + 22, baseline, names[item_index], size=FONT_SIZE_LEGEND)
            )
    height = len(rows) * row_height
    return "\n".join(parts), height


def _legend(
    names: list[str],
    colors: list[str],
    *,
    width: int,
    top: float,
    max_width: float | None = None,
) -> tuple[str, float]:
    rows = _layout_legend(names, max_width or width - 110)
    return _render_legend_rows(rows, names, colors, origin_x=width / 2, top_y=top)


# ---------------------------------------------------------------------------
# Figure 1: pipeline
# ---------------------------------------------------------------------------

def pipeline_svg(language: str = "zh") -> str:
    width, height = 1040, 176
    if language == "zh":
        boxes = [
            ("语料输入", ["作者 × 作品", "目录或 manifest"]),
            ("分段与特征", ["句子 → 段落", "结构 · 词汇 · 心理词汇"]),
            ("维度映射", ["五个先验量尺", "固定权重与方向"]),
            ("不确定性", ["分段 Bootstrap", "置换检验"]),
            ("论文与数据", ["Markdown · HTML", "CSV · JSON · SVG"]),
        ]
    else:
        boxes = [
            ("Corpus", ["authors × works", "folder or manifest"]),
            ("Segments & features", ["sentences → segments", "structure · lexicon"]),
            ("Dimension mapping", ["five a priori scales", "fixed weights & signs"]),
            ("Uncertainty", ["segment bootstrap", "permutation test"]),
            ("Paper & data", ["Markdown · HTML", "CSV · JSON · SVG"]),
        ]
    accent = ["#2f5679", "#4f7c62", "#b5532f", "#7b5aa6", "#3c7e8c"]
    body: list[str] = []
    box_w, box_h = 172, 100
    title_size = 14.5 if language == "zh" else 12.6
    subtitle_size = 10.8 if language == "zh" else 10.0
    gap = 29
    start_x = 30
    top_y = 38
    for index, (title, subtitles) in enumerate(boxes):
        x = start_x + index * (box_w + gap)
        color = accent[index]
        body.append(
            f'<rect x="{x}" y="{top_y}" width="{box_w}" height="{box_h}" rx="13" '
            f'fill="#fbf7ee" stroke="{GRID}" stroke-width="1.2"/>'
        )
        body.append(
            f'<rect x="{x}" y="{top_y}" width="5" height="{box_h}" rx="2.5" fill="{color}"/>'
        )
        body.append(
            f'<circle cx="{x + 24}" cy="{top_y + 25}" r="11" fill="{color}"/>'
        )
        body.append(
            _text(
                x + 24,
                top_y + 29,
                str(index + 1),
                size=12.5,
                anchor="middle",
                weight="700",
                fill="#ffffff",
            )
        )
        body.append(
            _text(x + 43, top_y + 30, title, size=title_size, weight="700")
        )
        for line_index, subtitle in enumerate(subtitles):
            body.append(
                _text(
                    x + 16,
                    top_y + 58 + line_index * 17,
                    subtitle,
                    size=subtitle_size,
                    fill=MUTED,
                )
            )
        if index < len(boxes) - 1:
            x1 = x + box_w + 5
            x2 = x + box_w + gap - 5
            y = top_y + box_h / 2
            body.append(
                f'<line x1="{x1}" y1="{y}" x2="{x2}" y2="{y}" stroke="#9a8f80" '
                f'stroke-width="1.5" marker-end="url(#arrow)"/>'
            )
    body.insert(
        0,
        '<defs><marker id="arrow" markerWidth="8" markerHeight="8" refX="6.5" refY="4" '
        'orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="#9a8f80"/></marker></defs>',
    )
    title = "分析流程" if language == "zh" else "Analysis pipeline"
    desc = (
        "从多作者语料到分段特征、人格维度、不确定性评估与论文输出的流程。"
        if language == "zh"
        else "Pipeline from a multi-author corpus through segmented features, persona dimensions and uncertainty to paper outputs."
    )
    return _svg(width, height, title, desc, "\n".join(body))


# ---------------------------------------------------------------------------
# Figure 2: radar
# ---------------------------------------------------------------------------

def radar_svg(
    language: str,
    dimension_labels: list[str],
    author_names: list[str],
    colors: list[str],
    scores: list[list[float]],
) -> str:
    """Draw a five-axis radar chart of relative indices (0-100)."""

    if not dimension_labels:
        raise ValueError("radar_svg requires at least one dimension")
    width = 920
    cx, cy, radius = 460.0, 306.0, 186.0
    label_radius = radius + 38.0
    n_dims = len(dimension_labels)
    angles = [-math.pi / 2 + 2 * math.pi * i / n_dims for i in range(n_dims)]

    def point(i: int, value: float) -> tuple[float, float]:
        r = radius * max(0.0, min(100.0, value)) / 100.0
        return cx + r * math.cos(angles[i]), cy + r * math.sin(angles[i])

    body: list[str] = []
    # Grid rings and axes.
    for level in (20, 40, 60, 80, 100):
        pts = " ".join(
            f"{cx + radius * level / 100 * math.cos(angle):.2f},"
            f"{cy + radius * level / 100 * math.sin(angle):.2f}"
            for angle in angles
        )
        body.append(
            f'<polygon points="{pts}" fill="none" stroke="{GRID}" '
            f'stroke-width="{1.2 if level == 100 else 0.9}" opacity="{0.95 if level == 100 else 0.7}"/>'
        )
    for angle in angles:
        x = cx + radius * math.cos(angle)
        y = cy + radius * math.sin(angle)
        body.append(
            f'<line x1="{cx:.2f}" y1="{cy:.2f}" x2="{x:.2f}" y2="{y:.2f}" '
            f'stroke="{GRID}" stroke-width="0.9"/>'
        )
    # Small scale labels along the upward axis.
    for level in (20, 40, 60, 80, 100):
        y = cy - radius * level / 100
        body.append(
            _text(cx - 7, y + 3.5, str(level), size=9.5, anchor="end", fill=MUTED, opacity=0.9)
        )
    # Dimension labels.
    for i, label in enumerate(dimension_labels):
        lx = cx + label_radius * math.cos(angles[i])
        ly = cy + label_radius * math.sin(angles[i])
        cos_a = math.cos(angles[i])
        sin_a = math.sin(angles[i])
        anchor = "middle"
        if cos_a > 0.25:
            anchor = "start"
        elif cos_a < -0.25:
            anchor = "end"
        dy = 0.0
        if sin_a < -0.7:
            dy = -5.0
        elif sin_a > 0.7:
            dy = 14.0
        body.append(
            _text(lx, ly + dy, label, size=14.5, anchor=anchor, weight="600")
        )
    # Author polygons.
    for author_index, name in enumerate(author_names):
        color = colors[author_index]
        values = scores[author_index]
        pts = " ".join(
            f"{point(i, value)[0]:.2f},{point(i, value)[1]:.2f}"
            for i, value in enumerate(values)
        )
        body.append(
            f'<polygon points="{pts}" fill="{color}" fill-opacity="0.075" '
            f'stroke="{color}" stroke-width="2.2" stroke-linejoin="round"/>'
        )
        for i, value in enumerate(values):
            x, y = point(i, value)
            body.append(
                f'<circle cx="{x:.2f}" cy="{y:.2f}" r="3.6" fill="{color}" '
                f'stroke="{PAPER}" stroke-width="1.1"/>'
            )
    # Legend.
    legend_rows = _layout_legend(author_names, width - 100)
    legend_top = cy + radius * 0.809 + 92  # below the two lower labels
    legend_svg, legend_height = _render_legend_rows(
        legend_rows, author_names, colors, origin_x=width / 2, top_y=legend_top
    )
    body.append(legend_svg)
    height = int(math.ceil(legend_top + legend_height + 14))
    title = "人格画像雷达图" if language == "zh" else "Persona radar chart"
    desc = (
        "五个人格维度的语料内相对倾向指数（0–100）。"
        if language == "zh"
        else "Within-corpus relative tendency indices (0-100) on five persona dimensions."
    )
    return _svg(width, height, title, desc, "\n".join(body))


# ---------------------------------------------------------------------------
# Figure 3: dimension scores with confidence intervals
# ---------------------------------------------------------------------------

def dimension_ci_svg(
    language: str,
    dimension_labels: list[str],
    author_names: list[str],
    colors: list[str],
    scores: list[list[float]],
    ci_low: list[list[float]],
    ci_high: list[list[float]],
) -> str:
    if not dimension_labels:
        raise ValueError("dimension_ci_svg requires at least one dimension")
    width = 960
    max_label = max(_text_width(label, 14.0) for label in dimension_labels)
    left = max(130.0, max_label + 36.0)
    right = 48.0
    plot_width = width - left - right
    n_dims, n_authors = len(dimension_labels), len(author_names)
    row_height = max(58.0, n_authors * 20.0 + 24.0)
    rows_height = n_dims * row_height
    legend_rows = _layout_legend(author_names, width - 100)
    legend_height = len(legend_rows) * 24.0

    plot_top = 28.0 + legend_height + 18.0
    plot_bottom = plot_top + rows_height
    axis_y = plot_bottom + 10.0
    height = int(math.ceil(axis_y + 58.0))

    def xpos(value: float) -> float:
        value = max(0.0, min(100.0, value))
        return left + plot_width * value / 100.0

    body: list[str] = []
    # Legend.
    legend_top = 28.0
    legend_svg, _ = _render_legend_rows(
        legend_rows, author_names, colors, origin_x=width / 2, top_y=legend_top
    )
    body.append(legend_svg)
    # Grid and tick labels.
    for tick in range(0, 101, 20):
        x = xpos(tick)
        body.append(
            f'<line x1="{x:.2f}" y1="{plot_top:.2f}" x2="{x:.2f}" '
            f'y2="{plot_bottom:.2f}" stroke="{GRID}" stroke-width="0.9" opacity="0.75"/>'
        )
        body.append(
            _text(x, axis_y + 16, str(tick), size=11.5, anchor="middle", fill=MUTED)
        )
    body.append(
        f'<line x1="{xpos(50):.2f}" y1="{plot_top - 4:.2f}" x2="{xpos(50):.2f}" '
        f'y2="{plot_bottom + 4:.2f}" stroke="#9a8f80" stroke-width="1.2" '
        f'stroke-dasharray="4 4"/>'
    )
    body.append(
        _text(
            xpos(50),
            plot_top - 9,
            "语料均值 50" if language == "zh" else "corpus mean 50",
            size=10.5,
            anchor="middle",
            fill=MUTED,
        )
    )
    # Rows.
    for dim_index, label in enumerate(dimension_labels):
        row_center = plot_top + (dim_index + 0.5) * row_height
        body.append(
            _text(left - 16, row_center + 5, label, size=14.0, anchor="end", weight="600")
        )
        if dim_index < n_dims - 1:
            sep_y = plot_top + (dim_index + 1) * row_height
            body.append(
                f'<line x1="{left - 8:.2f}" y1="{sep_y:.2f}" x2="{width - right:.2f}" '
                f'y2="{sep_y:.2f}" stroke="{GRID}" stroke-width="0.5" opacity="0.55"/>'
            )
        for author_index, name in enumerate(author_names):
            color = colors[author_index]
            offset = (author_index - (n_authors - 1) / 2.0) * 20.0
            y = row_center + offset
            low = max(0.0, min(100.0, ci_low[author_index][dim_index]))
            high = max(0.0, min(100.0, ci_high[author_index][dim_index]))
            score = max(0.0, min(100.0, scores[author_index][dim_index]))
            x_low, x_high, x_score = xpos(low), xpos(high), xpos(score)
            body.append(
                f'<line x1="{x_low:.2f}" y1="{y:.2f}" x2="{x_high:.2f}" y2="{y:.2f}" '
                f'stroke="{color}" stroke-width="1.5" opacity="0.62" stroke-linecap="round"/>'
            )
            for cap_x in (x_low, x_high):
                body.append(
                    f'<line x1="{cap_x:.2f}" y1="{y - 4.2:.2f}" x2="{cap_x:.2f}" '
                    f'y2="{y + 4.2:.2f}" stroke="{color}" stroke-width="1.5" opacity="0.62"/>'
                )
            body.append(
                f'<circle cx="{x_score:.2f}" cy="{y:.2f}" r="4.6" fill="{color}" '
                f'stroke="{PAPER}" stroke-width="1.2"/>'
            )
    # Axis title.
    body.append(
        _text(
            left + plot_width / 2,
            axis_y + 42,
            "相对指数（0–100）" if language == "zh" else "Relative index (0–100)",
            size=12.5,
            anchor="middle",
            fill=MUTED,
        )
    )
    title = "维度指数与 95% 置信区间" if language == "zh" else "Dimension indices with 95% confidence intervals"
    desc = (
        "各作者在五个人格维度上的相对倾向指数及分段 Bootstrap 置信区间。"
        if language == "zh"
        else "Relative tendency indices and segment-bootstrap confidence intervals for each author and dimension."
    )
    return _svg(width, height, title, desc, "\n".join(body))
