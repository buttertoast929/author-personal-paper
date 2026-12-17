"""Corpus validation, language resolution and sample-size diagnostics."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .corpus import Corpus, CorpusError
from .text import count_tokens, guess_language, split_segments, split_sentences

MIN_AUTHORS = 2
MIN_AUTHOR_TOKENS = 300
MIN_AUTHOR_SEGMENTS = 2
RECOMMENDED_AUTHOR_TOKENS = 3000
RECOMMENDED_AUTHOR_SEGMENTS = 8
RECOMMENDED_WORKS = 2
MAX_BALANCE_RATIO = 3.0


@dataclass(frozen=True)
class AuthorValidation:
    author_id: str
    name: str
    works: int
    tokens: int
    segments: int
    sentences: int


@dataclass(frozen=True)
class ValidationReport:
    language: str
    segment_size: int
    authors: tuple[AuthorValidation, ...] = field(default_factory=tuple)
    warnings: tuple[str, ...] = field(default_factory=tuple)
    errors: tuple[str, ...] = field(default_factory=tuple)

    @property
    def ok(self) -> bool:
        return not self.errors

    @property
    def total_tokens(self) -> int:
        return sum(author.tokens for author in self.authors)

    @property
    def total_segments(self) -> int:
        return sum(author.segments for author in self.authors)

    @property
    def total_works(self) -> int:
        return sum(author.works for author in self.authors)

    @property
    def total_sentences(self) -> int:
        return sum(author.sentences for author in self.authors)


def resolve_language(corpus: Corpus, language_override: str | None = None) -> str:
    """Resolve the analysis language.

    Precedence: explicit override > manifest ``language`` > automatic detection.
    A corpus whose works are detected as different languages is rejected rather
    than silently tokenised with one language's rules.
    """

    if language_override in ("zh", "en"):
        return language_override
    if language_override not in (None, "auto"):
        raise CorpusError(f"unsupported language override: {language_override!r}")
    if corpus.language in ("zh", "en"):
        return corpus.language

    detected: dict[str, list[str]] = {}
    for author in corpus.authors:
        for work in author.works:
            guess = guess_language(work.text)
            if guess.language == "und":
                raise CorpusError(
                    f"could not detect language for {author.name!r} / {work.title!r}; "
                    "add some Chinese or English prose, or set a language explicitly"
                )
            detected.setdefault(guess.language, []).append(f"{author.name} / {work.title}")

    if len(detected) != 1:
        details = "; ".join(
            f"{code}: {', '.join(items[:3])}{'…' if len(items) > 3 else ''}"
            for code, items in sorted(detected.items())
        )
        raise CorpusError(
            "corpus mixes languages (" + details + "). Analyse each language separately or "
            "set an explicit language with --language if that is intentional."
        )
    return next(iter(detected))


def validate_corpus(
    corpus: Corpus,
    language_override: str | None = None,
    segment_size: int = 220,
) -> ValidationReport:
    """Check minimum requirements and compute sample-size diagnostics."""

    language = resolve_language(corpus, language_override)
    warnings: list[str] = []
    errors: list[str] = []
    summaries: list[AuthorValidation] = []

    if len(corpus.authors) < MIN_AUTHORS:
        errors.append(
            f"at least {MIN_AUTHORS} authors are required for relative scoring "
            f"(found {len(corpus.authors)})"
        )
    if len(corpus.authors) == 2:
        warnings.append(
            "only two authors: relative indices are necessarily mirrored and "
            "profile similarities are not informative; add more authors if possible"
        )

    for author in corpus.authors:
        tokens = 0
        segments = 0
        sentences = 0
        for work in author.works:
            work_segments = split_segments(work.text, language, target_tokens=segment_size)
            for segment in work_segments:
                seg_tokens = count_tokens(segment, language)
                tokens += seg_tokens
                segments += 1
                sentences += sum(
                    1 for s in split_sentences(segment, language) if count_tokens(s, language) > 0
                )
        summaries.append(
            AuthorValidation(
                author_id=author.id,
                name=author.name,
                works=len(author.works),
                tokens=tokens,
                segments=segments,
                sentences=sentences,
            )
        )
        if tokens < MIN_AUTHOR_TOKENS:
            errors.append(
                f"author {author.name!r}: only {tokens:,} tokens; at least "
                f"{MIN_AUTHOR_TOKENS:,} are required"
            )
        if segments < MIN_AUTHOR_SEGMENTS:
            errors.append(
                f"author {author.name!r}: only {segments} segment(s); at least "
                f"{MIN_AUTHOR_SEGMENTS} are required (add text or lower --segment-size)"
            )
        if tokens < RECOMMENDED_AUTHOR_TOKENS:
            warnings.append(
                f"author {author.name!r}: {tokens:,} tokens is below the recommended "
                f"{RECOMMENDED_AUTHOR_TOKENS:,}; estimates may be unstable"
            )
        if segments < RECOMMENDED_AUTHOR_SEGMENTS:
            warnings.append(
                f"author {author.name!r}: {segments} segments is below the recommended "
                f"{RECOMMENDED_AUTHOR_SEGMENTS}; bootstrap intervals may be wide"
            )
        if len(author.works) < RECOMMENDED_WORKS:
            warnings.append(
                f"author {author.name!r}: only one work; work-level variability cannot "
                "be separated from within-work variability"
            )

    non_empty = [s for s in summaries if s.tokens > 0]
    if len(non_empty) >= 2:
        low = min(s.tokens for s in non_empty)
        high = max(s.tokens for s in non_empty)
        if low > 0 and high / low > MAX_BALANCE_RATIO:
            warnings.append(
                f"corpus is imbalanced: the largest author sample is {high / low:.1f}× "
                "the smallest; lexical-diversity estimates may be differentially stable"
            )

    return ValidationReport(
        language=language,
        segment_size=segment_size,
        authors=tuple(summaries),
        warnings=tuple(dict.fromkeys(warnings)),
        errors=tuple(errors),
    )


def report_as_dict(report: ValidationReport) -> dict[str, Any]:
    return {
        "language": report.language,
        "segment_size": report.segment_size,
        "ok": report.ok,
        "total_tokens": report.total_tokens,
        "total_segments": report.total_segments,
        "total_works": report.total_works,
        "authors": [
            {
                "author_id": a.author_id,
                "name": a.name,
                "works": a.works,
                "tokens": a.tokens,
                "segments": a.segments,
                "sentences": a.sentences,
            }
            for a in report.authors
        ],
        "warnings": list(report.warnings),
        "errors": list(report.errors),
    }
