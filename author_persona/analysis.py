"""End-to-end analysis: segmentation, features, rubrics, uncertainty, tests."""

from __future__ import annotations

import math
import random
from collections import Counter
from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any

from ._version import __version__
from .corpus import Corpus, corpus_fingerprint
from .features import (
    FEATURE_KEYS,
    FEATURE_SPECS,
    extract_segment_features,
)
from .rubrics import DIMENSION_KEYS, DIMENSIONS
from .stats import (
    PermanovaResult,
    normal_index,
    permanova,
    quantile,
    safe_mean,
    safe_pstdev,
    zscore,
)
from .text import CJK_RUN_RE, WORD_RE, split_segments
from .validation import validate_corpus


class AnalysisError(Exception):
    """Raised when a corpus cannot be analysed under the project's rules."""


DEFAULT_SEGMENT_SIZE = 220
DEFAULT_BOOTSTRAP = 400
DEFAULT_PERMUTATIONS = 999
DEFAULT_SEED = 42
DEFAULT_NGRAM_TOP_N = 8
DEFAULT_NGRAM_MIN_COUNT = 3


def mapped_feature_keys() -> tuple[str, ...]:
    """Feature keys that enter at least one dimension (stable order)."""

    seen: dict[str, None] = {}
    for dimension in DIMENSIONS:
        for component in dimension.components:
            seen.setdefault(component.feature, None)
    return tuple(seen.keys())


MAPPED_FEATURE_KEYS: tuple[str, ...] = mapped_feature_keys()


@dataclass
class WorkSummary:
    work_id: str
    title: str
    year: int | None
    tokens: int
    segments: int
    sentences: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class SegmentRecord:
    segment_id: str
    author_id: str
    work_id: str
    work_title: str
    work_index: int
    segment_index: int
    text: str
    tokens: int
    sentences: int
    features: dict[str, float]

    def to_dict(self, include_text: bool = False) -> dict[str, Any]:
        data: dict[str, Any] = {
            "segment_id": self.segment_id,
            "author_id": self.author_id,
            "work_id": self.work_id,
            "work_title": self.work_title,
            "work_index": self.work_index,
            "segment_index": self.segment_index,
            "tokens": self.tokens,
            "sentences": self.sentences,
            "features": dict(self.features),
        }
        if include_text:
            data["text"] = self.text
        return data


@dataclass
class AuthorProfile:
    author_id: str
    name: str
    meta: dict[str, Any]
    works: list[WorkSummary]
    tokens: int
    segments: int
    sentences: int
    features: dict[str, float]
    feature_z: dict[str, float]

    def to_dict(self) -> dict[str, Any]:
        return {
            "author_id": self.author_id,
            "name": self.name,
            "meta": self.meta,
            "works": [work.to_dict() for work in self.works],
            "tokens": self.tokens,
            "segments": self.segments,
            "sentences": self.sentences,
            "features": dict(self.features),
            "feature_z": dict(self.feature_z),
        }


@dataclass
class DimensionScore:
    author_id: str
    author_name: str
    dimension_key: str
    dimension_name_zh: str
    dimension_name_en: str
    score: float
    z: float
    ci_low: float
    ci_high: float
    rank: int
    top1_frequency: float
    contributions: dict[str, float]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class DistanceResult:
    author_ids: list[str]
    mapped_features: tuple[str, ...]
    feature_distance: list[list[float]]
    dimension_distance: list[list[float]]

    def to_dict(self) -> dict[str, Any]:
        return {
            "author_ids": list(self.author_ids),
            "mapped_features": list(self.mapped_features),
            "feature_distance": [list(row) for row in self.feature_distance],
            "dimension_distance": [list(row) for row in self.dimension_distance],
        }


@dataclass
class NgramFinding:
    author_id: str
    author_name: str
    rank: int
    ngram: str
    author_count: int
    other_count: int
    z: float


@dataclass
class AnalysisResult:
    version: str
    generated_at: str
    language: str
    title: str | None
    subtitle: str | None
    paper_authors: str | None
    provenance: str | None
    segment_size: int
    bootstrap_replicates: int
    permutations: int
    seed: int
    ngram_top_n: int
    ngram_min_count: int
    corpus_fingerprint: str
    total_authors: int
    total_works: int
    total_segments: int
    total_tokens: int
    total_sentences: int
    authors: list[AuthorProfile]
    segments: list[SegmentRecord]
    dimension_scores: list[DimensionScore]
    distances: DistanceResult
    permanova: PermanovaResult
    distinctive_ngrams: list[NgramFinding]
    warnings: tuple[str, ...] = field(default_factory=tuple)
    validation: dict[str, Any] = field(default_factory=dict)

    # ---------- convenience accessors ----------
    def author(self, author_id: str) -> AuthorProfile:
        for author in self.authors:
            if author.author_id == author_id:
                return author
        raise KeyError(author_id)

    def authors_by_id(self) -> dict[str, AuthorProfile]:
        return {author.author_id: author for author in self.authors}

    def score(self, author_id: str, dimension_key: str) -> DimensionScore:
        for item in self.dimension_scores:
            if item.author_id == author_id and item.dimension_key == dimension_key:
                return item
        raise KeyError((author_id, dimension_key))

    def author_scores(self, author_id: str) -> list[DimensionScore]:
        order = {key: index for index, key in enumerate(DIMENSION_KEYS)}
        return sorted(
            (item for item in self.dimension_scores if item.author_id == author_id),
            key=lambda item: order[item.dimension_key],
        )

    def author_ranked_scores(self, author_id: str) -> list[DimensionScore]:
        return sorted(
            self.author_scores(author_id),
            key=lambda item: (-item.score, DIMENSION_KEYS.index(item.dimension_key)),
        )

    def dimension_scores_by_dimension(self) -> dict[str, list[DimensionScore]]:
        result: dict[str, list[DimensionScore]] = {key: [] for key in DIMENSION_KEYS}
        author_order = {author.author_id: i for i, author in enumerate(self.authors)}
        for item in self.dimension_scores:
            result[item.dimension_key].append(item)
        for items in result.values():
            items.sort(key=lambda item: author_order[item.author_id])
        return result

    def scores_for_dimension(self, dimension_key: str) -> list[DimensionScore]:
        return self.dimension_scores_by_dimension()[dimension_key]

    def model_parameters(self) -> dict[str, Any]:
        return {
            "segment_size": self.segment_size,
            "bootstrap_replicates": self.bootstrap_replicates,
            "permutations": self.permutations,
            "seed": self.seed,
            "ngram_top_n": self.ngram_top_n,
            "ngram_min_count": self.ngram_min_count,
        }

    def to_dict(self, include_segment_text: bool = False) -> dict[str, Any]:
        return {
            "tool": {"name": "author-persona-paper", "version": self.version},
            "generated_at": self.generated_at,
            "corpus": {
                "language": self.language,
                "title": self.title,
                "subtitle": self.subtitle,
                "paper_authors": self.paper_authors,
                "provenance": self.provenance,
                "fingerprint": self.corpus_fingerprint,
                "total_authors": self.total_authors,
                "total_works": self.total_works,
                "total_segments": self.total_segments,
                "total_tokens": self.total_tokens,
                "total_sentences": self.total_sentences,
            },
            "parameters": self.model_parameters(),
            "features": [asdict(spec) for spec in FEATURE_SPECS],
            "dimensions": [
                {
                    "key": dim.key,
                    "zh_name": dim.zh_name,
                    "en_name": dim.en_name,
                    "components": [
                        {
                            "feature": c.feature,
                            "weight": c.weight,
                            "direction": c.direction,
                        }
                        for c in dim.components
                    ],
                }
                for dim in DIMENSIONS
            ],
            "authors": [author.to_dict() for author in self.authors],
            "segments": [
                segment.to_dict(include_text=include_segment_text) for segment in self.segments
            ],
            "dimension_scores": [score.to_dict() for score in self.dimension_scores],
            "distances": self.distances.to_dict(),
            "permanova": asdict(self.permanova),
            "distinctive_ngrams": [
                {
                    "author_id": finding.author_id,
                    "author_name": finding.author_name,
                    "rank": finding.rank,
                    "ngram": finding.ngram,
                    "author_count": finding.author_count,
                    "other_count": finding.other_count,
                    "z": finding.z,
                }
                for finding in self.distinctive_ngrams
            ],
            "warnings": list(self.warnings),
            "validation": self.validation,
        }

    def to_json(self) -> str:
        import json

        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)


# ---------------------------------------------------------------------------
# N-gram / fingerprint extraction
# ---------------------------------------------------------------------------

def _ngram_counts(text: str, language: str) -> Counter[str]:
    counts: Counter[str] = Counter()
    if language == "zh":
        for run in CJK_RUN_RE.findall(text):
            for i in range(len(run) - 1):
                counts[run[i : i + 2]] += 1
    elif language == "en":
        for match in WORD_RE.finditer(text):
            counts[match.group(0).lower().replace("’", "'")] += 1
    else:
        raise ValueError(f"unsupported language: {language!r}")
    return counts


def distinctive_ngrams(
    author_texts: dict[str, str],
    author_names: dict[str, str],
    language: str,
    top_n: int = DEFAULT_NGRAM_TOP_N,
    min_count: int = DEFAULT_NGRAM_MIN_COUNT,
) -> list[NgramFinding]:
    """Find distinctive n-grams using an informative Dirichlet prior.

    Chinese uses character bigrams; English uses word unigrams.  The statistic
    follows the weighted log-odds-ratio approach of Monroe et al. (2008) with
    a symmetric Dirichlet prior (alpha = 0.5).  It is descriptive, not a formal
    significance test.
    """

    counters = {author_id: _ngram_counts(text, language) for author_id, text in author_texts.items()}
    totals = {author_id: sum(counter.values()) for author_id, counter in counters.items()}
    vocabulary: set[str] = set()
    for counter in counters.values():
        vocabulary.update(counter.keys())
    vocab_size = len(vocabulary)
    if vocab_size < 2:
        return []
    alpha = 0.5
    corpus_total = sum(totals.values())

    findings: list[NgramFinding] = []
    for author_id, counter in counters.items():
        other_total = corpus_total - totals[author_id]
        candidates: list[tuple[float, int, str, int, int]] = []
        for ngram, count in counter.items():
            if count < min_count:
                continue
            other_count = sum(
                other_counter.get(ngram, 0)
                for other_id, other_counter in counters.items()
                if other_id != author_id
            )
            y_i = count + alpha
            y_j = other_count + alpha
            n_i = totals[author_id] + alpha * vocab_size
            n_j = other_total + alpha * vocab_size
            denom_i = n_i - y_i
            denom_j = n_j - y_j
            if denom_i <= 0 or denom_j <= 0:
                continue
            delta = math.log(y_i / denom_i) - math.log(y_j / denom_j)
            variance = 1.0 / y_i + 1.0 / y_j
            if variance <= 0:
                continue
            z = delta / math.sqrt(variance)
            candidates.append((z, count, ngram, count, other_count))
        candidates.sort(key=lambda item: (-item[0], -item[1], item[2]))
        for rank, (z, _count, ngram, author_count, other_count) in enumerate(
            candidates[:top_n], start=1
        ):
            findings.append(
                NgramFinding(
                    author_id=author_id,
                    author_name=author_names[author_id],
                    rank=rank,
                    ngram=ngram,
                    author_count=author_count,
                    other_count=other_count,
                    z=z,
                )
            )
    return findings


# ---------------------------------------------------------------------------
# Main analysis
# ---------------------------------------------------------------------------

def analyze_corpus(
    corpus: Corpus,
    *,
    language_override: str | None = None,
    segment_size: int = DEFAULT_SEGMENT_SIZE,
    bootstrap_replicates: int = DEFAULT_BOOTSTRAP,
    permutations: int = DEFAULT_PERMUTATIONS,
    seed: int = DEFAULT_SEED,
    ngram_top_n: int = DEFAULT_NGRAM_TOP_N,
    ngram_min_count: int = DEFAULT_NGRAM_MIN_COUNT,
    generated_at: str | None = None,
) -> AnalysisResult:
    """Run the complete analysis and return a serialisable result object."""

    if bootstrap_replicates < 2:
        raise ValueError("bootstrap_replicates must be at least 2")
    if permutations < 1:
        raise ValueError("permutations must be at least 1")
    if ngram_top_n < 1 or ngram_min_count < 1:
        raise ValueError("ngram_top_n and ngram_min_count must be positive")

    validation = validate_corpus(corpus, language_override=language_override, segment_size=segment_size)
    if not validation.ok:
        raise AnalysisError("; ".join(validation.errors))

    language = validation.language
    authors = list(corpus.authors)

    # ---- segmentation and feature extraction ----
    segment_records: list[SegmentRecord] = []
    author_works: dict[str, list[WorkSummary]] = {}
    author_segments: dict[str, list[SegmentRecord]] = {}
    for author in authors:
        works: list[WorkSummary] = []
        author_segments[author.id] = []
        for work in author.works:
            work_segment_texts = split_segments(work.text, language, target_tokens=segment_size)
            work_tokens = 0
            work_sentences = 0
            for seg_index, seg_text in enumerate(work_segment_texts, start=1):
                seg_features = extract_segment_features(seg_text, language)
                segment = SegmentRecord(
                    segment_id=f"{work.id}S{seg_index}",
                    author_id=author.id,
                    work_id=work.id,
                    work_title=work.title,
                    work_index=int(work.id.rsplit("W", 1)[1]),
                    segment_index=seg_index,
                    text=seg_text,
                    tokens=seg_features.tokens,
                    sentences=seg_features.sentences,
                    features=seg_features.features,
                )
                segment_records.append(segment)
                author_segments[author.id].append(segment)
                work_tokens += seg_features.tokens
                work_sentences += seg_features.sentences
            works.append(
                WorkSummary(
                    work_id=work.id,
                    title=work.title,
                    year=work.year,
                    tokens=work_tokens,
                    segments=len(work_segment_texts),
                    sentences=work_sentences,
                )
            )
        author_works[author.id] = works

    # ---- author-level means, z-scores across authors ----
    author_feature_means: dict[str, dict[str, float]] = {}
    for author in authors:
        segs = author_segments[author.id]
        features = {
            key: safe_mean([segment.features[key] for segment in segs])
            for key in FEATURE_KEYS
        }
        author_feature_means[author.id] = features

    feature_center: dict[str, float] = {}
    feature_scale: dict[str, float] = {}
    for key in FEATURE_KEYS:
        values = [author_feature_means[author.id][key] for author in authors]
        feature_center[key] = safe_mean(values)
        feature_scale[key] = safe_pstdev(values)

    author_profiles: list[AuthorProfile] = []
    for author in authors:
        features = author_feature_means[author.id]
        feature_z = {
            key: zscore(features[key], feature_center[key], feature_scale[key])
            for key in FEATURE_KEYS
        }
        segs = author_segments[author.id]
        works = author_works[author.id]
        author_profiles.append(
            AuthorProfile(
                author_id=author.id,
                name=author.name,
                meta=dict(author.meta),
                works=works,
                tokens=sum(work.tokens for work in works),
                segments=len(segs),
                sentences=sum(work.sentences for work in works),
                features=features,
                feature_z=feature_z,
            )
        )
    profiles_by_id = {profile.author_id: profile for profile in author_profiles}

    # ---- dimension scores: weighted z-scores, mapped with Φ without a second standardisation ----
    dimension_raw: dict[str, dict[str, float]] = {dim.key: {} for dim in DIMENSIONS}
    dimension_contributions: dict[str, dict[str, dict[str, float]]] = {
        dim.key: {} for dim in DIMENSIONS
    }
    for dimension in DIMENSIONS:
        for author in authors:
            z = profiles_by_id[author.id].feature_z
            contributions = {
                component.feature: component.weight
                * component.direction
                * z[component.feature]
                for component in dimension.components
            }
            dimension_raw[dimension.key][author.id] = sum(contributions.values())
            dimension_contributions[dimension.key][author.id] = contributions

    point_scores: dict[str, dict[str, float]] = {dim.key: {} for dim in DIMENSIONS}
    point_z: dict[str, dict[str, float]] = {dim.key: {} for dim in DIMENSIONS}
    for dimension in DIMENSIONS:
        for author in authors:
            raw_value = dimension_raw[dimension.key][author.id]
            point_z[dimension.key][author.id] = raw_value
            point_scores[dimension.key][author.id] = normal_index(raw_value)

    # Ranks for point estimates (ties broken by corpus order).
    point_ranks: dict[str, dict[str, int]] = {dim.key: {} for dim in DIMENSIONS}
    author_order = {author.id: index for index, author in enumerate(authors)}
    for dimension in DIMENSIONS:
        ordered = sorted(
            authors,
            key=lambda author: (-point_scores[dimension.key][author.id], author_order[author.id]),
        )
        for rank, author in enumerate(ordered, start=1):
            point_ranks[dimension.key][author.id] = rank

    # ---- bootstrap: resample segments within each author ----
    rng = random.Random(seed)
    index_samples: dict[str, dict[str, list[float]]] = {
        dim.key: {author.id: [] for author in authors} for dim in DIMENSIONS
    }
    top1_counts: dict[str, Counter[str]] = {dim.key: Counter() for dim in DIMENSIONS}
    for _ in range(bootstrap_replicates):
        replicate_raw: dict[str, dict[str, float]] = {dim.key: {} for dim in DIMENSIONS}
        for author in authors:
            segs = author_segments[author.id]
            n = len(segs)
            sampled_indices = [rng.randrange(n) for _ in range(n)]
            sampled_means: dict[str, float] = {}
            for key in MAPPED_FEATURE_KEYS:
                sampled_means[key] = sum(segs[i].features[key] for i in sampled_indices) / n
            sampled_z = {
                key: zscore(sampled_means[key], feature_center[key], feature_scale[key])
                for key in MAPPED_FEATURE_KEYS
            }
            for dimension in DIMENSIONS:
                replicate_raw[dimension.key][author.id] = sum(
                    component.weight
                    * component.direction
                    * sampled_z[component.feature]
                    for component in dimension.components
                )
        for dimension in DIMENSIONS:
            replicate_scores: dict[str, float] = {}
            for author in authors:
                replicate_scores[author.id] = normal_index(
                    replicate_raw[dimension.key][author.id]
                )
                index_samples[dimension.key][author.id].append(replicate_scores[author.id])
            top_author = max(
                authors,
                key=lambda author: (replicate_scores[author.id], -author_order[author.id]),
            )
            top1_counts[dimension.key][top_author.id] += 1

    dimension_scores: list[DimensionScore] = []
    for dimension in DIMENSIONS:
        for author in authors:
            samples = index_samples[dimension.key][author.id]
            low = quantile(samples, 0.025)
            high = quantile(samples, 0.975)
            dimension_scores.append(
                DimensionScore(
                    author_id=author.id,
                    author_name=author.name,
                    dimension_key=dimension.key,
                    dimension_name_zh=dimension.zh_name,
                    dimension_name_en=dimension.en_name,
                    score=point_scores[dimension.key][author.id],
                    z=point_z[dimension.key][author.id],
                    ci_low=low,
                    ci_high=high,
                    rank=point_ranks[dimension.key][author.id],
                    top1_frequency=top1_counts[dimension.key][author.id] / bootstrap_replicates,
                    contributions=dict(dimension_contributions[dimension.key][author.id]),
                )
            )

    # Keep scores ordered by author, then dimension.
    score_index = {
        (score.author_id, score.dimension_key): score for score in dimension_scores
    }
    dimension_scores = [
        score_index[(author.id, dim.key)] for author in authors for dim in DIMENSIONS
    ]

    # ---- author profile distances ----
    author_ids = [author.id for author in authors]
    mapped = MAPPED_FEATURE_KEYS
    vectors = [
        [profiles_by_id[author.id].feature_z[key] for key in mapped] for author in authors
    ]
    feature_distance = [
        [
            math.sqrt(sum((vectors[i][d] - vectors[j][d]) ** 2 for d in range(len(mapped))))
            for j in range(len(authors))
        ]
        for i in range(len(authors))
    ]
    dimension_vectors = [
        [point_scores[dim.key][author.id] for dim in DIMENSIONS] for author in authors
    ]
    dimension_distance = [
        [
            math.sqrt(
                sum(
                    (dimension_vectors[i][d] - dimension_vectors[j][d]) ** 2
                    for d in range(len(DIMENSIONS))
                )
            )
            for j in range(len(authors))
        ]
        for i in range(len(authors))
    ]
    distances = DistanceResult(
        author_ids=author_ids,
        mapped_features=mapped,
        feature_distance=feature_distance,
        dimension_distance=dimension_distance,
    )

    # ---- permutation MANOVA on segment-level features ----
    # A separate derived seed keeps results reproducible and independent of the
    # number of bootstrap replicates.
    perm_result = permanova(
        [segment.features for segment in segment_records],
        [segment.author_id for segment in segment_records],
        list(MAPPED_FEATURE_KEYS),
        seed=seed + 1_000_003,
        permutations=permutations,
    )

    # ---- distinctive n-grams ----
    author_texts = {
        author.id: "\n".join(work.text for work in author.works) for author in authors
    }
    author_names = {author.id: author.name for author in authors}
    ngram_findings = distinctive_ngrams(
        author_texts,
        author_names,
        language,
        top_n=ngram_top_n,
        min_count=ngram_min_count,
    )

    timestamp = generated_at or datetime.now().astimezone().isoformat(timespec="seconds")

    return AnalysisResult(
        version=__version__,
        generated_at=timestamp,
        language=language,
        title=corpus.title,
        subtitle=corpus.subtitle,
        paper_authors=corpus.paper_authors,
        provenance=corpus.provenance,
        segment_size=segment_size,
        bootstrap_replicates=bootstrap_replicates,
        permutations=permutations,
        seed=seed,
        ngram_top_n=ngram_top_n,
        ngram_min_count=ngram_min_count,
        corpus_fingerprint=corpus_fingerprint(corpus),
        total_authors=len(authors),
        total_works=sum(len(author.works) for author in authors),
        total_segments=len(segment_records),
        total_tokens=sum(profile.tokens for profile in author_profiles),
        total_sentences=sum(profile.sentences for profile in author_profiles),
        authors=author_profiles,
        segments=segment_records,
        dimension_scores=dimension_scores,
        distances=distances,
        permanova=perm_result,
        distinctive_ngrams=ngram_findings,
        warnings=tuple(validation.warnings),
        validation={
            "language": validation.language,
            "segment_size": validation.segment_size,
            "ok": validation.ok,
            "authors": [
                {
                    "author_id": item.author_id,
                    "name": item.name,
                    "works": item.works,
                    "tokens": item.tokens,
                    "segments": item.segments,
                    "sentences": item.sentences,
                }
                for item in validation.authors
            ],
            "warnings": list(validation.warnings),
            "errors": list(validation.errors),
        },
    )
