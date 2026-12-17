"""Shared helpers for the Chinese and English paper builders."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from statistics import fmean

from .analysis import AnalysisResult, DimensionScore, NgramFinding
from .features import FEATURE_BY_KEY
from .figures import (
    author_colors,
    dimension_ci_svg,
    pipeline_svg,
    radar_svg,
)
from .references import REFERENCES, Reference
from .rubrics import DIMENSIONS, DIMENSION_BY_KEY

DEFAULT_PAPER_AUTHORS = "Author Persona Lab"

DEFAULT_TITLES: dict[str, tuple[str, str]] = {
    "zh": (
        "文字中的侧影：作者文本人格画像的计算文体学比较",
        "一项可复现的探索性研究",
    ),
    "en": (
        "Silhouettes in Words: A Computational Stylometric Comparison of Textual Persona Profiles",
        "A reproducible exploratory study",
    ),
}

DEFAULT_KICKERS = {
    "zh": "工作论文 · 自动生成的研究草稿",
    "en": "WORKING PAPER · AUTOMATICALLY GENERATED DRAFT",
}

KEYWORDS = {
    "zh": (
        "计算文体学",
        "心理语言学",
        "文本人格画像",
        "大五人格",
        "不确定性",
        "可复现研究",
    ),
    "en": (
        "computational stylometry",
        "psycholinguistics",
        "textual persona",
        "Big Five",
        "uncertainty",
        "reproducible research",
    ),
}

FILENAMES = {
    "pipeline": "fig1_pipeline.svg",
    "radar": "fig2_radar.svg",
    "forest": "fig3_dimension_ci.svg",
}


def resolve_metadata(
    result: AnalysisResult,
    language: str,
    title: str | None = None,
    subtitle: str | None = None,
    paper_authors: str | None = None,
) -> tuple[str, str | None, str]:
    default_title, default_subtitle = DEFAULT_TITLES[language]
    final_title = (title or result.title or default_title).strip()
    if subtitle is not None:
        final_subtitle = subtitle.strip() or None
    elif result.subtitle:
        final_subtitle = result.subtitle.strip()
    else:
        final_subtitle = default_subtitle
    final_authors = (
        paper_authors or result.paper_authors or DEFAULT_PAPER_AUTHORS
    ).strip()
    return final_title, final_subtitle, final_authors


def format_paper_date(generated_at: str, language: str) -> str:
    try:
        dt = datetime.fromisoformat(generated_at)
    except ValueError:
        text = generated_at[:10]
        try:
            dt = datetime.fromisoformat(text)
        except ValueError:
            return generated_at
    if language == "zh":
        return f"{dt.year} 年 {dt.month} 月 {dt.day} 日"
    return f"{dt.day} {dt.strftime('%B')} {dt.year}"


def format_int(value: float | int) -> str:
    return f"{int(round(value)):,}"


def fmt(value: float, digits: int = 1) -> str:
    if abs(value) < 0.5 * (10 ** -digits):
        value = 0.0
    return f"{value:.{digits}f}"


def format_ci(low: float, high: float, digits: int = 1) -> str:
    return f"{fmt(low, digits)}–{fmt(high, digits)}"


def format_percent(value: float, digits: int = 0) -> str:
    return f"{value * 100:.{digits}f}%"


def feature_label(key: str, language: str) -> str:
    spec = FEATURE_BY_KEY[key]
    return spec.zh_label if language == "zh" else spec.en_label


def dimension_label(key: str, language: str) -> str:
    dim = DIMENSION_BY_KEY[key]
    return dim.zh_name if language == "zh" else dim.en_name


def dimension_labels(language: str) -> list[str]:
    return [dim.zh_name if language == "zh" else dim.en_name for dim in DIMENSIONS]


def author_names(result: AnalysisResult) -> list[str]:
    return [author.name for author in result.authors]


def score_matrix(result: AnalysisResult) -> list[list[float]]:
    """Rows = authors, columns = DIMENSIONS order."""

    return [
        [result.score(author.author_id, dim.key).score for dim in DIMENSIONS]
        for author in result.authors
    ]


def ci_matrices(result: AnalysisResult) -> tuple[list[list[float]], list[list[float]]]:
    low = [
        [result.score(author.author_id, dim.key).ci_low for dim in DIMENSIONS]
        for author in result.authors
    ]
    high = [
        [result.score(author.author_id, dim.key).ci_high for dim in DIMENSIONS]
        for author in result.authors
    ]
    return low, high


def feature_extreme(
    result: AnalysisResult, feature_key: str, highest: bool = True
) -> tuple[list[str], float]:
    values = [(author, author.features[feature_key]) for author in result.authors]
    extreme = max(values, key=lambda item: item[1])[1] if highest else min(
        values, key=lambda item: item[1]
    )[1]
    names = [
        author.name
        for author, value in values
        if abs(value - extreme) <= 1e-12
    ]
    return names, extreme


def distance_pairs(
    result: AnalysisResult, matrix: str = "feature"
) -> list[tuple[float, str, str]]:
    """Sorted (distance, author_i, author_j) triples; diagonal excluded."""

    if matrix == "feature":
        values = result.distances.feature_distance
    elif matrix == "dimension":
        values = result.distances.dimension_distance
    else:
        raise ValueError("matrix must be 'feature' or 'dimension'")
    pairs: list[tuple[float, str, str]] = []
    authors = result.authors
    for i in range(len(authors)):
        for j in range(i + 1, len(authors)):
            pairs.append((values[i][j], authors[i].name, authors[j].name))
    pairs.sort(key=lambda item: (item[0], item[1], item[2]))
    return pairs


def ngrams_by_author(result: AnalysisResult) -> dict[str, list[NgramFinding]]:
    grouped: dict[str, list[NgramFinding]] = {author.author_id: [] for author in result.authors}
    for finding in result.distinctive_ngrams:
        grouped.setdefault(finding.author_id, []).append(finding)
    for values in grouped.values():
        values.sort(key=lambda item: item.rank)
    return grouped


def score_contributions(
    result: AnalysisResult, score: DimensionScore, language: str
) -> list[tuple[str, float, float]]:
    """Return (feature label, contribution, feature z) sorted by contribution."""

    z = result.author(score.author_id).feature_z
    items = [
        (
            feature_label(feature_key, language),
            contribution,
            z[feature_key],
        )
        for feature_key, contribution in score.contributions.items()
    ]
    items.sort(key=lambda item: item[1], reverse=True)
    return items


def leader_names(result: AnalysisResult, dimension_key: str) -> list[str]:
    scores = result.scores_for_dimension(dimension_key)
    best = max(item.score for item in scores)
    return [item.author_name for item in scores if abs(item.score - best) <= 1e-12]


def sorted_references() -> tuple[Reference, ...]:
    def sort_key(ref: Reference) -> tuple[str, ...]:
        # ``authors_bibtex`` stores names as "Family, Given and Family, Given";
        # using the full sequence of family names gives APA-like ordering when
        # several references share a first author.
        families = tuple(
            part.split(",", 1)[0].strip().casefold()
            for part in ref.authors_bibtex.split(" and ")
        )
        return families + (str(ref.year),)

    return tuple(sorted(REFERENCES, key=sort_key))


@dataclass(frozen=True)
class FigureArtifacts:
    pipeline: str
    radar: str
    forest: str


def build_figures(result: AnalysisResult, language: str) -> FigureArtifacts:
    names = author_names(result)
    colors = author_colors(len(names))
    labels = dimension_labels(language)
    score = score_matrix(result)
    low, high = ci_matrices(result)
    return FigureArtifacts(
        pipeline=pipeline_svg(language),
        radar=radar_svg(language, labels, names, colors, score),
        forest=dimension_ci_svg(language, labels, names, colors, score, low, high),
    )


def mean_score(result: AnalysisResult, author_id: str) -> float:
    scores = [item.score for item in result.author_scores(author_id)]
    return fmean(scores) if scores else 0.0


def interval_coverage(result: AnalysisResult) -> tuple[int, int]:
    """Return (number of intervals covering 50, total author-dimension cells)."""

    total = 0
    covering = 0
    for author in result.authors:
        for score in result.author_scores(author.author_id):
            total += 1
            if score.ci_low <= 50.0 <= score.ci_high:
                covering += 1
    return covering, total
