"""Command-line interface for Author Persona Lab."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ._version import __version__
from .analysis import (
    AnalysisError,
    DEFAULT_BOOTSTRAP,
    DEFAULT_NGRAM_MIN_COUNT,
    DEFAULT_NGRAM_TOP_N,
    DEFAULT_PERMUTATIONS,
    DEFAULT_SEED,
    DEFAULT_SEGMENT_SIZE,
)
from .corpus import CorpusError, load_corpus
from .paper import build_document, write_outputs
from .validation import validate_corpus


def _bounded_int(minimum: int, maximum: int):
    def parse(value: str) -> int:
        try:
            number = int(value)
        except ValueError as exc:
            raise argparse.ArgumentTypeError(f"expected an integer, got {value!r}") from exc
        if number < minimum or number > maximum:
            raise argparse.ArgumentTypeError(
                f"expected an integer between {minimum} and {maximum}, got {number}"
            )
        return number

    return parse


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="persona-paper",
        description=(
            "Turn a multi-author corpus into a reproducible, publication-style paper on "
            "textual persona profiles."
        ),
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    analyze = subparsers.add_parser(
        "analyze",
        help="analyse a corpus and write paper.md, paper.html, figures and data",
        description=(
            "Analyse a corpus (a directory of author folders or a JSON manifest) and "
            "write a reproducible research paper draft plus data outputs."
        ),
    )
    analyze.add_argument(
        "--corpus",
        required=True,
        help="corpus directory or path to a JSON manifest",
    )
    analyze.add_argument(
        "--out",
        default="out",
        help="output directory (default: out)",
    )
    analyze.add_argument(
        "--language",
        choices=("auto", "zh", "en"),
        default="auto",
        help="analysis language; 'auto' detects it from the corpus and rejects mixed corpora",
    )
    analyze.add_argument(
        "--paper-language",
        choices=("zh", "en"),
        default=None,
        help="language of the generated paper (default: the corpus language)",
    )
    analyze.add_argument("--paper-title", default=None, help="override the paper title")
    analyze.add_argument("--paper-subtitle", default=None, help="override the paper subtitle")
    analyze.add_argument(
        "--paper-authors",
        default=None,
        help="author line shown on the paper (default: manifest value or 'Author Persona Lab')",
    )
    analyze.add_argument(
        "--segment-size",
        type=_bounded_int(20, 5000),
        default=DEFAULT_SEGMENT_SIZE,
        help=(
            "target segment length in analysis units (Chinese characters or English words); "
            f"default: {DEFAULT_SEGMENT_SIZE}"
        ),
    )
    analyze.add_argument(
        "--bootstrap",
        type=_bounded_int(20, 100000),
        default=DEFAULT_BOOTSTRAP,
        help=f"segment-bootstrap replicates for 95%% intervals; default: {DEFAULT_BOOTSTRAP}",
    )
    analyze.add_argument(
        "--permutations",
        type=_bounded_int(19, 100000),
        default=DEFAULT_PERMUTATIONS,
        help=f"PERMANOVA label permutations; default: {DEFAULT_PERMUTATIONS}",
    )
    analyze.add_argument(
        "--seed",
        type=int,
        default=DEFAULT_SEED,
        help=f"random seed for bootstrap and permutation procedures; default: {DEFAULT_SEED}",
    )
    analyze.add_argument(
        "--ngram-top-n",
        type=_bounded_int(1, 50),
        default=DEFAULT_NGRAM_TOP_N,
        help=f"number of distinctive fragments stored per author; default: {DEFAULT_NGRAM_TOP_N}",
    )
    analyze.add_argument(
        "--ngram-min-count",
        type=_bounded_int(1, 1000),
        default=DEFAULT_NGRAM_MIN_COUNT,
        help=f"minimum author count for a distinctive fragment; default: {DEFAULT_NGRAM_MIN_COUNT}",
    )
    analyze.add_argument(
        "--pdf",
        action="store_true",
        help="also export paper.pdf using a locally installed Edge/Chrome/Chromium",
    )
    analyze.add_argument(
        "--browser",
        default=None,
        help="path to a Chromium-based browser for --pdf (default: auto-detect)",
    )
    analyze.add_argument(
        "--quiet",
        action="store_true",
        help="suppress the progress summary; errors and PDF warnings are still printed",
    )

    validate = subparsers.add_parser(
        "validate",
        help="check corpus layout, language consistency and minimum sample sizes",
    )
    validate.add_argument("--corpus", required=True, help="corpus directory or path to a JSON manifest")
    validate.add_argument(
        "--language",
        choices=("auto", "zh", "en"),
        default="auto",
        help="analysis language override",
    )
    validate.add_argument(
        "--segment-size",
        type=_bounded_int(20, 5000),
        default=DEFAULT_SEGMENT_SIZE,
        help=f"target segment length for diagnostics; default: {DEFAULT_SEGMENT_SIZE}",
    )
    validate.add_argument("--quiet", action="store_true", help="suppress the human-readable summary")
    return parser


def _language_override(value: str) -> str | None:
    return None if value == "auto" else value


def _print_validation(report, *, errors_to_stderr: bool = True, stream=None) -> None:
    stream = stream or sys.stdout
    print(
        f"Language: {report.language} | authors: {len(report.authors)} | "
        f"works: {report.total_works} | analysis units: {report.total_tokens:,} | "
        f"segments: {report.total_segments:,} | sentences: {report.total_sentences:,}",
        file=stream,
    )
    for author in report.authors:
        print(
            f"  - {author.name}: {author.works} works, {author.tokens:,} units, "
            f"{author.segments} segments, {author.sentences:,} sentences",
            file=stream,
        )
    for warning in report.warnings:
        print(f"warning: {warning}", file=stream if not errors_to_stderr else sys.stderr)
    for error in report.errors:
        print(f"error: {error}", file=sys.stderr if errors_to_stderr else stream)


def command_validate(args: argparse.Namespace) -> int:
    try:
        corpus = load_corpus(args.corpus)
        report = validate_corpus(
            corpus,
            language_override=_language_override(args.language),
            segment_size=args.segment_size,
        )
    except (CorpusError, ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if not args.quiet:
        _print_validation(report)
        print("Corpus is valid." if report.ok else "Corpus has validation errors.")
    else:
        for error in report.errors:
            print(f"error: {error}", file=sys.stderr)
    return 0 if report.ok else 1


def command_analyze(args: argparse.Namespace) -> int:
    try:
        corpus = load_corpus(args.corpus)
        language_override = _language_override(args.language)
        from .analysis import analyze_corpus

        result = analyze_corpus(
            corpus,
            language_override=language_override,
            segment_size=args.segment_size,
            bootstrap_replicates=args.bootstrap,
            permutations=args.permutations,
            seed=args.seed,
            ngram_top_n=args.ngram_top_n,
            ngram_min_count=args.ngram_min_count,
        )
        paper_language = args.paper_language or result.language
        document = build_document(
            result,
            paper_language,
            title=args.paper_title,
            subtitle=args.paper_subtitle,
            paper_authors=args.paper_authors,
        )
        report = write_outputs(
            document,
            result,
            args.out,
            pdf=args.pdf,
            browser=args.browser,
        )
    except (CorpusError, AnalysisError, ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if not args.quiet:
        print(f"Author Persona Lab {result.version}")
        print(
            f"Corpus: {result.total_authors} authors, {result.total_works} works, "
            f"{result.total_tokens:,} analysis units, {result.total_segments} segments "
            f"({result.language})"
        )
        print(f"Paper: {document.lang} -> {Path(report.out_dir).resolve()}")
        for warning in result.warnings:
            print(f"warning: {warning}", file=sys.stderr)
        for warning in report.warnings:
            print(f"warning: {warning}", file=sys.stderr)
        print(f"Wrote {len(report.files)} files:")
        for path in report.files:
            try:
                relative = path.relative_to(report.out_dir)
            except ValueError:
                relative = path
            print(f"  {relative.as_posix()}")
    else:
        for warning in report.warnings:
            print(f"warning: {warning}", file=sys.stderr)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "validate":
        return command_validate(args)
    if args.command == "analyze":
        return command_analyze(args)
    parser.error(f"unknown command: {args.command}")
    return 2


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
