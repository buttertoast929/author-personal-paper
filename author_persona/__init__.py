"""Author Persona Lab: turn a multi-author corpus into a persona-profile paper.

The package is deliberately dependency-free and deterministic: every statistic
in the generated paper can be recomputed from the corpus and the algorithm
description in ``docs/methodology.md``.
"""

from __future__ import annotations

from ._version import __version__
from .analysis import AnalysisError, AnalysisResult, analyze_corpus
from .corpus import Author, Corpus, CorpusError, Work, load_corpus
from .document import Document, render_html, render_markdown
from .paper import OutputReport, build_document, write_outputs
from .validation import ValidationReport, validate_corpus

__all__ = [
    "AnalysisError",
    "AnalysisResult",
    "Author",
    "Corpus",
    "CorpusError",
    "Document",
    "OutputReport",
    "ValidationReport",
    "__version__",
    "analyze_corpus",
    "build_document",
    "load_corpus",
    "render_html",
    "render_markdown",
    "validate_corpus",
    "write_outputs",
    "Work",
]
