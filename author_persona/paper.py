"""Paper building facade and output writer."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

from .analysis import AnalysisResult
from .document import Document, FigureBlock, render_html, render_markdown
from .features import FEATURE_KEYS, FEATURE_SPECS, GROUP_LABELS
from .paper_en import build_en_document
from .paper_zh import build_zh_document
from .pdf import PdfExportError, export_pdf
from .references import all_references_bibtex


@dataclass
class OutputReport:
    out_dir: Path
    files: list[Path]
    warnings: list[str]
    pdf_written: bool


def build_document(
    result: AnalysisResult,
    language: str | None = None,
    *,
    title: str | None = None,
    subtitle: str | None = None,
    paper_authors: str | None = None,
) -> Document:
    """Build the paper document in Chinese or English."""

    chosen = language or result.language
    if chosen == "zh":
        return build_zh_document(
            result, title=title, subtitle=subtitle, paper_authors=paper_authors
        )
    if chosen == "en":
        return build_en_document(
            result, title=title, subtitle=subtitle, paper_authors=paper_authors
        )
    raise ValueError(f"unsupported paper language: {chosen!r} (expected 'zh' or 'en')")


def _write_csv(path: Path, headers: Sequence[str], rows: Iterable[Sequence[object]]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(list(headers))
        for row in rows:
            writer.writerow(list(row))


def _fmt_csv(value: float) -> str:
    return f"{value:.6f}"


def _write_data(result: AnalysisResult, data_dir: Path) -> list[Path]:
    files: list[Path] = []
    data_dir.mkdir(parents=True, exist_ok=True)

    # author_summary.csv
    path = data_dir / "author_summary.csv"
    _write_csv(
        path,
        ["author_id", "author", "works", "tokens", "segments", "sentences"],
        (
            (author.author_id, author.name, len(author.works), author.tokens, author.segments, author.sentences)
            for author in result.authors
        ),
    )
    files.append(path)

    # features_by_author.csv
    path = data_dir / "features_by_author.csv"
    headers = ["feature_key", "zh_label", "en_label", "group", "unit"] + [
        author.name for author in result.authors
    ]
    rows = []
    for spec in FEATURE_SPECS:
        rows.append(
            [
                spec.key,
                spec.zh_label,
                spec.en_label,
                GROUP_LABELS[spec.group][0],
                spec.unit,
            ]
            + [_fmt_csv(author.features[spec.key]) for author in result.authors]
        )
    _write_csv(path, headers, rows)
    files.append(path)

    # feature_zscores.csv
    path = data_dir / "feature_zscores.csv"
    rows = []
    for spec in FEATURE_SPECS:
        rows.append(
            [
                spec.key,
                spec.zh_label,
                spec.en_label,
                spec.group,
                spec.unit,
            ]
            + [_fmt_csv(author.feature_z[spec.key]) for author in result.authors]
        )
    _write_csv(
        path,
        ["feature_key", "zh_label", "en_label", "group", "unit"]
        + [author.name for author in result.authors],
        rows,
    )
    files.append(path)

    # segments.csv
    path = data_dir / "segments.csv"
    authors_by_id = result.authors_by_id()
    headers = [
        "segment_id",
        "author_id",
        "author",
        "work_id",
        "work",
        "work_index",
        "segment_index",
        "tokens",
        "sentences",
    ] + list(FEATURE_KEYS)
    rows = []
    for segment in result.segments:
        author = authors_by_id[segment.author_id]
        rows.append(
            [
                segment.segment_id,
                segment.author_id,
                author.name,
                segment.work_id,
                segment.work_title,
                segment.work_index,
                segment.segment_index,
                segment.tokens,
                segment.sentences,
            ]
            + [_fmt_csv(segment.features[key]) for key in FEATURE_KEYS]
        )
    _write_csv(path, headers, rows)
    files.append(path)

    # dimension_scores.csv
    path = data_dir / "dimension_scores.csv"
    rows = [
        [
            score.author_id,
            score.author_name,
            score.dimension_key,
            score.dimension_name_zh,
            score.dimension_name_en,
            _fmt_csv(score.score),
            _fmt_csv(score.ci_low),
            _fmt_csv(score.ci_high),
            _fmt_csv(score.z),
            score.rank,
            _fmt_csv(score.top1_frequency),
        ]
        for score in result.dimension_scores
    ]
    _write_csv(
        path,
        [
            "author_id",
            "author",
            "dimension_key",
            "dimension_zh",
            "dimension_en",
            "score",
            "ci_low",
            "ci_high",
            "z",
            "rank",
            "top1_frequency",
        ],
        rows,
    )
    files.append(path)

    # distinctive_ngrams.csv
    path = data_dir / "distinctive_ngrams.csv"
    rows = [
        [
            finding.author_id,
            finding.author_name,
            finding.rank,
            finding.ngram,
            finding.author_count,
            finding.other_count,
            _fmt_csv(finding.z),
        ]
        for finding in result.distinctive_ngrams
    ]
    _write_csv(
        path,
        ["author_id", "author", "rank", "ngram", "author_count", "other_count", "z"],
        rows,
    )
    files.append(path)

    # profile_distances.csv (long form, one row per unordered pair)
    path = data_dir / "profile_distances.csv"
    rows = []
    authors = result.authors
    for i in range(len(authors)):
        for j in range(i + 1, len(authors)):
            rows.append(
                [
                    authors[i].author_id,
                    authors[i].name,
                    authors[j].author_id,
                    authors[j].name,
                    _fmt_csv(result.distances.feature_distance[i][j]),
                    _fmt_csv(result.distances.dimension_distance[i][j]),
                ]
            )
    _write_csv(
        path,
        [
            "author_a_id",
            "author_a",
            "author_b_id",
            "author_b",
            "feature_distance",
            "dimension_distance",
        ],
        rows,
    )
    files.append(path)

    # results.json
    path = data_dir / "results.json"
    path.write_text(result.to_json() + "\n", encoding="utf-8")
    files.append(path)

    return files


def write_outputs(
    document: Document,
    result: AnalysisResult,
    out_dir: str | Path,
    *,
    pdf: bool = False,
    browser: str | None = None,
) -> OutputReport:
    """Write paper files, figures, data exports and references."""

    out = Path(out_dir).expanduser()
    out.mkdir(parents=True, exist_ok=True)
    figures_dir = out / "figures"
    data_dir = out / "data"
    figures_dir.mkdir(parents=True, exist_ok=True)
    data_dir.mkdir(parents=True, exist_ok=True)

    files: list[Path] = []
    warnings: list[str] = []

    # Figures referenced by the document.
    seen_figures: set[str] = set()
    for section in document.sections:
        for block in section.blocks:
            if isinstance(block, FigureBlock) and block.filename not in seen_figures:
                seen_figures.add(block.filename)
                figure_path = figures_dir / block.filename
                figure_path.write_text(block.svg + "\n", encoding="utf-8")
                files.append(figure_path)

    markdown_path = out / "paper.md"
    html_path = out / "paper.html"
    markdown_path.write_text(render_markdown(document), encoding="utf-8")
    html_path.write_text(render_html(document), encoding="utf-8")
    files.extend([markdown_path, html_path])

    pdf_written = False
    if pdf:
        pdf_path = out / "paper.pdf"
        try:
            export_pdf(html_path, pdf_path, browser=browser)
        except PdfExportError as exc:
            warnings.append(f"PDF export skipped: {exc}")
        else:
            files.append(pdf_path)
            pdf_written = True

    files.extend(_write_data(result, data_dir))

    references_path = out / "references.bib"
    references_path.write_text(all_references_bibtex(), encoding="utf-8")
    files.append(references_path)

    return OutputReport(out_dir=out, files=files, warnings=warnings, pdf_written=pdf_written)


__all__ = [
    "OutputReport",
    "build_document",
    "write_outputs",
]
