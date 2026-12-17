"""A tiny document model that renders to Markdown and self-contained HTML."""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from typing import Union

from .references import Reference, format_reference_html, format_reference_md
from .style import CSS


# ---------------------------------------------------------------------------
# Document model
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Paragraph:
    text: str
    no_indent: bool = False


@dataclass(frozen=True)
class EquationBlock:
    """Each equation is ``(text, number)``; text must not contain raw HTML."""

    equations: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class Callout:
    title: str
    text: str


@dataclass(frozen=True)
class BulletList:
    items: tuple[str, ...]


@dataclass(frozen=True)
class TableBlock:
    label: str
    caption: str
    headers: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]
    note: str | None = None
    align: tuple[str, ...] | None = None


@dataclass(frozen=True)
class FigureBlock:
    label: str
    caption: str
    svg: str
    filename: str
    alt: str


Block = Union[Paragraph, EquationBlock, Callout, BulletList, TableBlock, FigureBlock]


@dataclass(frozen=True)
class Section:
    heading: str
    blocks: tuple[Block, ...]
    level: int = 2


@dataclass(frozen=True)
class Document:
    lang: str  # zh | en
    title: str
    subtitle: str | None
    paper_authors: str | None
    date: str
    kicker: str
    abstract: tuple[str, ...]
    keywords: tuple[str, ...]
    boundary_title: str
    boundary_note: str
    stats: tuple[tuple[str, str], ...]
    sections: tuple[Section, ...]
    references: tuple[Reference, ...]
    footer_note: str
    version: str
    generated_at: str
    corpus_fingerprint: str
    abstract_title: str
    keywords_label: str
    authors_label: str
    date_label: str
    references_title: str


# ---------------------------------------------------------------------------
# Inline helpers
# ---------------------------------------------------------------------------

_CODE_RE = re.compile(r"`([^`]+)`")
_BOLD_RE = re.compile(r"\*\*(.+?)\*\*")


def _inline_html(text: str) -> str:
    """Escape text, then apply a deliberately tiny Markdown subset.

    Only ``**bold**`` and backtick code spans are converted.  Everything else
    (including ampersands and angle brackets) is escaped, so document content
    can never inject HTML.
    """

    escaped = html.escape(text, quote=False)
    codes: list[str] = []

    def _capture_code(match: re.Match[str]) -> str:
        codes.append(match.group(1))
        return f"\x00CODE{len(codes) - 1}\x00"

    escaped = _CODE_RE.sub(_capture_code, escaped)
    escaped = _BOLD_RE.sub(r"<strong>\1</strong>", escaped)
    for index, code in enumerate(codes):
        escaped = escaped.replace(f"\x00CODE{index}\x00", f"<code>{code}</code>")
    return escaped


def _md_cell(text: str) -> str:
    return text.replace("\n", " ").replace("|", "\\|").strip()


def _align_marker(align: str | None) -> str:
    if align == "right":
        return "---:"
    if align == "center":
        return ":---:"
    return "---"


def _align_class(align: str | None) -> str:
    if align == "right":
        return "num"
    if align == "center":
        return "center"
    return ""


def _aligns(block: TableBlock) -> tuple[str, ...]:
    if block.align is None:
        return ("left",) * len(block.headers)
    if len(block.align) != len(block.headers):
        raise ValueError(f"table {block.label!r}: align length does not match headers")
    return tuple(block.align)


def _check_table(block: TableBlock) -> None:
    for row_index, row in enumerate(block.rows, start=1):
        if len(row) != len(block.headers):
            raise ValueError(
                f"table {block.label!r}: row {row_index} has {len(row)} cells, "
                f"expected {len(block.headers)}"
            )


# ---------------------------------------------------------------------------
# Markdown renderer
# ---------------------------------------------------------------------------

def _render_block_md(block: Block) -> str:
    if isinstance(block, Paragraph):
        return block.text
    if isinstance(block, EquationBlock):
        if not block.equations:
            return ""
        lines = []
        for index, (equation, number) in enumerate(block.equations):
            suffix = f"　　({html.escape(number)})" if number else ""
            text = html.escape(equation, quote=False) + suffix
            if index < len(block.equations) - 1:
                text += "<br>"
            lines.append(text)
        return '<div align="center">\n' + "\n".join(lines) + "\n</div>"
    if isinstance(block, Callout):
        return f"> **{block.title}**\n>\n> {block.text}"
    if isinstance(block, BulletList):
        return "\n".join(f"- {item}" for item in block.items)
    if isinstance(block, TableBlock):
        _check_table(block)
        aligns = _aligns(block)
        lines = [f"**{block.label}** {block.caption}", ""]
        lines.append("| " + " | ".join(_md_cell(cell) for cell in block.headers) + " |")
        lines.append("| " + " | ".join(_align_marker(a) for a in aligns) + " |")
        for row in block.rows:
            lines.append("| " + " | ".join(_md_cell(cell) for cell in row) + " |")
        if block.note:
            lines.extend(["", f"*{block.note}*"])
        return "\n".join(lines)
    if isinstance(block, FigureBlock):
        return (
            f"![{block.alt}](figures/{block.filename})\n\n"
            f"**{block.label}** {block.caption}"
        )
    raise TypeError(f"unsupported block: {type(block)!r}")


def render_markdown(document: Document) -> str:
    parts: list[str] = []
    colon = "：" if document.lang == "zh" else ":"
    keyword_separator = "；" if document.lang == "zh" else "; "
    parts.append(f"# {document.title}")
    if document.subtitle:
        parts.append(f"*{document.subtitle}*")
    meta_lines: list[str] = []
    if document.paper_authors:
        meta_lines.append(f"**{document.authors_label}{colon}** {document.paper_authors}")
    meta_lines.append(f"**{document.date_label}{colon}** {document.date}")
    parts.append("  \n".join(meta_lines))
    parts.append(f"*{document.kicker}*")
    if document.stats:
        parts.append(
            " · ".join(f"{label} **{value}**" for label, value in document.stats)
        )
    parts.append(f"## {document.abstract_title}")
    for paragraph in document.abstract:
        parts.append(paragraph)
    parts.append(
        f"**{document.keywords_label}{colon}** " + keyword_separator.join(document.keywords)
    )
    parts.append(f"> **{document.boundary_title}**\n>\n> {document.boundary_note}")
    parts.append("---")
    for section in document.sections:
        hashes = "##" if section.level == 2 else "###"
        parts.append(f"{hashes} {section.heading}")
        for block in section.blocks:
            rendered = _render_block_md(block)
            if rendered:
                parts.append(rendered)
    parts.append(f"## {document.references_title}")
    ref_lines = [
        f"{index}. {format_reference_md(reference)}"
        for index, reference in enumerate(document.references, start=1)
    ]
    parts.append("\n".join(ref_lines))
    parts.append("---")
    parts.append(f"*{document.footer_note}*")
    return "\n\n".join(parts).rstrip() + "\n"


# ---------------------------------------------------------------------------
# HTML renderer
# ---------------------------------------------------------------------------

def _render_block_html(block: Block, counters: dict[str, int]) -> str:
    if isinstance(block, Paragraph):
        css_class = ' class="no-indent"' if block.no_indent else ""
        return f"<p{css_class}>{_inline_html(block.text)}</p>"
    if isinstance(block, EquationBlock):
        rows = []
        for equation, number in block.equations:
            number_html = (
                f'<span class="eq-number">({html.escape(number)})</span>'
                if number
                else ""
            )
            rows.append(
                '<div class="formula">'
                f'<span class="formula-math">{html.escape(equation, quote=False)}</span>'
                f"{number_html}</div>"
            )
        return '<div class="formula-block">' + "".join(rows) + "</div>"
    if isinstance(block, Callout):
        return (
            "<blockquote><p>"
            f"<strong>{_inline_html(block.title)}</strong> {_inline_html(block.text)}"
            "</p></blockquote>"
        )
    if isinstance(block, BulletList):
        items = "".join(f"<li>{_inline_html(item)}</li>" for item in block.items)
        return f"<ul>{items}</ul>"
    if isinstance(block, TableBlock):
        _check_table(block)
        counters["table"] += 1
        table_id = f"tbl-{counters['table']}"
        aligns = _aligns(block)
        header_cells = "".join(
            f'<th class="{_align_class(align)}">{_inline_html(cell)}</th>'
            if _align_class(align)
            else f"<th>{_inline_html(cell)}</th>"
            for cell, align in zip(block.headers, aligns)
        )
        body_rows = []
        for row in block.rows:
            cells = "".join(
                f'<td class="{_align_class(align)}">{_inline_html(cell)}</td>'
                if _align_class(align)
                else f"<td>{_inline_html(cell)}</td>"
                for cell, align in zip(row, aligns)
            )
            body_rows.append(f"<tr>{cells}</tr>")
        note = (
            f'<p class="table-note">{_inline_html(block.note)}</p>' if block.note else ""
        )
        return (
            '<div class="table-block">'
            f'<p class="table-caption" id="{table_id}-caption">'
            f'<span class="label">{html.escape(block.label)}</span> '
            f"{_inline_html(block.caption)}</p>"
            f'<div class="table-scroll"><table aria-labelledby="{table_id}-caption">'
            f"<thead><tr>{header_cells}</tr></thead>"
            f"<tbody>{''.join(body_rows)}</tbody>"
            "</table></div>"
            f"{note}</div>"
        )
    if isinstance(block, FigureBlock):
        counters["figure"] += 1
        figure_id = f"fig-{counters['figure']}"
        return (
            f'<figure class="figure-block" id="{figure_id}">'
            f"{block.svg}"
            "<figcaption>"
            f'<span class="label">{html.escape(block.label)}</span> '
            f"{_inline_html(block.caption)}</figcaption>"
            "</figure>"
        )
    raise TypeError(f"unsupported block: {type(block)!r}")


def render_html(document: Document) -> str:
    lang_attr = "zh-CN" if document.lang == "zh" else "en"
    title_escaped = html.escape(document.title, quote=True)
    description = html.escape(
        (document.abstract[0] if document.abstract else document.title)[:220],
        quote=True,
    )
    author_meta = (
        f'<meta name="author" content="{html.escape(document.paper_authors, quote=True)}">'
        if document.paper_authors
        else ""
    )
    parts: list[str] = []
    parts.append("<!doctype html>")
    parts.append(f'<html lang="{lang_attr}">')
    parts.append("<head>")
    parts.append('<meta charset="utf-8">')
    parts.append('<meta name="viewport" content="width=device-width, initial-scale=1">')
    parts.append(f"<title>{title_escaped}</title>")
    parts.append(f'<meta name="description" content="{description}">')
    parts.append(author_meta)
    parts.append(
        f'<meta name="generator" content="Author Persona Lab {html.escape(document.version, quote=True)}">'
    )
    parts.append(f"<style>\n{CSS}\n</style>")
    parts.append("</head>")
    parts.append(f'<body class="lang-{html.escape(document.lang, quote=True)}">')
    parts.append('<div class="page">')

    # Masthead
    parts.append('<header class="masthead">')
    parts.append(f'<div class="kicker">{html.escape(document.kicker)}</div>')
    parts.append(f"<h1>{html.escape(document.title)}</h1>")
    if document.subtitle:
        parts.append(f'<p class="subtitle">{html.escape(document.subtitle)}</p>')
    byline_bits = []
    if document.paper_authors:
        byline_bits.append(
            f'<span class="authors">{html.escape(document.paper_authors)}</span>'
        )
    byline_bits.append(f"<time>{html.escape(document.date)}</time>")
    parts.append('<div class="byline">' + '<span class="sep" aria-hidden="true">·</span>'.join(byline_bits) + "</div>")
    if document.stats:
        stat_items = "".join(
            f'<div class="stat"><span class="value">{html.escape(value)}</span>'
            f'<span class="label">{html.escape(label)}</span></div>'
            for label, value in document.stats
        )
        parts.append(f'<div class="stats" role="group">{stat_items}</div>')
    parts.append("</header>")

    # Abstract
    parts.append(
        f'<section class="abstract-card" aria-labelledby="abstract-heading">'
        f'<h2 id="abstract-heading">{html.escape(document.abstract_title)}</h2>'
    )
    for paragraph in document.abstract:
        parts.append(f"<p>{_inline_html(paragraph)}</p>")
    keyword_items = "".join(
        f'<span class="kw">{html.escape(keyword)}</span>' for keyword in document.keywords
    )
    parts.append(
        '<div class="keywords">'
        f'<span class="kw-label">{html.escape(document.keywords_label)}</span>'
        f"{keyword_items}</div>"
    )
    parts.append("</section>")

    # Boundary note
    parts.append(
        '<aside class="boundary" role="note">'
        f"<strong>{html.escape(document.boundary_title)}</strong> "
        f"{_inline_html(document.boundary_note)}</aside>"
    )

    # Main body
    parts.append("<main>")
    counters = {"table": 0, "figure": 0}
    for section in document.sections:
        tag = "h2" if section.level == 2 else "h3"
        parts.append(f"<{tag}>{_inline_html(section.heading)}</{tag}>")
        for block in section.blocks:
            parts.append(_render_block_html(block, counters))
    # References
    parts.append(
        '<section class="references" aria-labelledby="references-heading">'
        f'<h2 id="references-heading">{html.escape(document.references_title)}</h2>'
        '<ol class="ref-list">'
    )
    for reference in document.references:
        parts.append(f"<li>{format_reference_html(reference)}</li>")
    parts.append("</ol></section>")
    parts.append("</main>")

    # Footer
    parts.append(
        '<footer class="colophon">'
        f"<p>{_inline_html(document.footer_note)}</p>"
        "</footer>"
    )
    parts.append("</div>")
    parts.append("</body>")
    parts.append("</html>")
    return "\n".join(parts) + "\n"


__all__ = [
    "Block",
    "BulletList",
    "Callout",
    "Document",
    "EquationBlock",
    "FigureBlock",
    "Paragraph",
    "Section",
    "TableBlock",
    "render_html",
    "render_markdown",
]
