"""Corpus loading.

Two input layouts are supported:

1. A directory in which every immediate subdirectory is one author and every
   text/Markdown file inside it is one work::

       my_corpus/
         作者甲/
           作品一.txt
           作品二.md
         作者乙/
           作品三.txt

2. A JSON manifest (``manifest.json`` in a corpus directory, or any ``.json``
   file passed directly) that lists authors and works explicitly.  See
   ``docs/corpus_format.md`` for the full schema.

Manifest metadata (``paper_title``, ``paper_subtitle``, ``paper_authors`` and
``provenance``) is carried into the generated paper.  Text files may be UTF-8
(with or without BOM), GB18030/Big5, or UTF-16 with a BOM.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .text import normalize_newlines, strip_markdown

TEXT_SUFFIXES = {".txt", ".md", ".markdown", ".text"}
MANIFEST_FILENAME = "manifest.json"
SUPPORTED_LANGUAGE_CODES = {"zh", "en"}

ZERO_WIDTH_RE = re.compile(r"[\ufeff\u200b-\u200f\u202a-\u202e\u2060]")


class CorpusError(Exception):
    """Raised when a corpus cannot be loaded or is malformed."""


@dataclass(frozen=True)
class Work:
    id: str
    title: str
    year: int | None
    path: str  # path as given (manifest) or relative to corpus root (directory mode)
    text: str


@dataclass(frozen=True)
class Author:
    id: str
    name: str
    meta: dict[str, Any]
    works: tuple[Work, ...]


@dataclass(frozen=True)
class Corpus:
    authors: tuple[Author, ...]
    language: str | None = None
    title: str | None = None
    subtitle: str | None = None
    paper_authors: str | None = None
    provenance: str | None = None
    source_dir: Path | None = None
    manifest_path: Path | None = None
    warnings: tuple[str, ...] = field(default_factory=tuple)

    @property
    def work_count(self) -> int:
        return sum(len(author.works) for author in self.authors)

    def works(self) -> list[Work]:
        return [work for author in self.authors for work in author.works]

    def author_by_id(self) -> dict[str, Author]:
        return {author.id: author for author in self.authors}


def _read_text_bytes(data: bytes, path: Path) -> str:
    if not data:
        raise CorpusError(f"empty file: {path}")
    if data.startswith(b"\xff\xfe") or data.startswith(b"\xfe\xff"):
        try:
            return data.decode("utf-16")
        except UnicodeDecodeError as exc:
            raise CorpusError(f"could not decode {path} as UTF-16") from exc
    for encoding in ("utf-8-sig", "gb18030", "big5"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise CorpusError(
        f"could not decode {path}; please convert it to UTF-8, GB18030 or UTF-16"
    )


def _clean_loaded_text(text: str, suffix: str) -> str:
    text = normalize_newlines(text)
    text = ZERO_WIDTH_RE.sub("", text)
    if suffix.lower() in {".md", ".markdown"}:
        text = strip_markdown(text)
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip() + "\n" if text.strip() else ""


def _read_work_file(path: Path) -> str:
    if not path.is_file():
        raise CorpusError(f"work file not found: {path}")
    if path.suffix.lower() not in TEXT_SUFFIXES:
        raise CorpusError(
            f"unsupported work file type {path.suffix!r} for {path}; "
            f"supported: {', '.join(sorted(TEXT_SUFFIXES))}"
        )
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise CorpusError(f"could not read {path}: {exc}") from exc
    text = _clean_loaded_text(_read_text_bytes(data, path), path.suffix)
    if not text.strip():
        raise CorpusError(f"work file contains no usable text after cleaning: {path}")
    return text


def _optional_str(value: Any, field_name: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise CorpusError(f"manifest field {field_name!r} must be a string")
    value = value.strip()
    return value or None


def _coerce_year(value: Any, where: str) -> int | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise CorpusError(f"{where}: 'year' must be an integer")
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.strip().isdigit():
        return int(value.strip())
    raise CorpusError(f"{where}: 'year' must be an integer")


def _load_manifest(manifest_path: Path) -> Corpus:
    manifest_path = manifest_path.resolve()
    try:
        raw = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError as exc:
        raise CorpusError(f"manifest not found: {manifest_path}") from exc
    except json.JSONDecodeError as exc:
        raise CorpusError(
            f"invalid JSON in {manifest_path} (line {exc.lineno}, column {exc.colno}): {exc.msg}"
        ) from exc
    except OSError as exc:
        raise CorpusError(f"could not read manifest {manifest_path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise CorpusError("manifest top level must be a JSON object")

    base = manifest_path.parent
    language = raw.get("language")
    if language is not None:
        if language not in SUPPORTED_LANGUAGE_CODES:
            raise CorpusError(
                f"manifest 'language' must be one of {sorted(SUPPORTED_LANGUAGE_CODES)}"
            )

    title = _optional_str(raw.get("paper_title"), "paper_title")
    subtitle = _optional_str(raw.get("paper_subtitle"), "paper_subtitle")
    paper_authors = _optional_str(raw.get("paper_authors"), "paper_authors")
    provenance = _optional_str(raw.get("provenance"), "provenance")

    raw_authors = raw.get("authors")
    if not isinstance(raw_authors, list) or not raw_authors:
        raise CorpusError("manifest 'authors' must be a non-empty list")

    authors: list[Author] = []
    seen_names: set[str] = set()
    for author_index, raw_author in enumerate(raw_authors, start=1):
        if not isinstance(raw_author, dict):
            raise CorpusError(f"author #{author_index} must be a JSON object")
        name = raw_author.get("name")
        if not isinstance(name, str) or not name.strip():
            raise CorpusError(f"author #{author_index} is missing a non-empty 'name'")
        name = name.strip()
        if name in seen_names:
            raise CorpusError(f"duplicate author name in manifest: {name}")
        seen_names.add(name)
        meta = raw_author.get("meta", {})
        if meta is None:
            meta = {}
        if not isinstance(meta, dict):
            raise CorpusError(f"author {name!r}: 'meta' must be an object")
        raw_works = raw_author.get("works")
        if not isinstance(raw_works, list) or not raw_works:
            raise CorpusError(f"author {name!r}: 'works' must be a non-empty list")
        author_id = f"A{author_index}"
        works: list[Work] = []
        for work_index, raw_work in enumerate(raw_works, start=1):
            work_id = f"{author_id}W{work_index}"
            if isinstance(raw_work, str):
                rel_path, work_title, year = raw_work, None, None
            elif isinstance(raw_work, dict):
                rel_path = raw_work.get("path")
                work_title = raw_work.get("title")
                year = _coerce_year(raw_work.get("year"), f"author {name!r}, work #{work_index}")
                if work_title is not None and not isinstance(work_title, str):
                    raise CorpusError(f"author {name!r}, work #{work_index}: 'title' must be a string")
            else:
                raise CorpusError(
                    f"author {name!r}, work #{work_index} must be a path string or an object"
                )
            if not isinstance(rel_path, str) or not rel_path.strip():
                raise CorpusError(f"author {name!r}, work #{work_index} is missing 'path'")
            file_path = (base / rel_path).expanduser()
            text = _read_work_file(file_path)
            title_final = (work_title or "").strip() or file_path.stem
            works.append(
                Work(
                    id=work_id,
                    title=title_final,
                    year=year,
                    path=rel_path,
                    text=text,
                )
            )
        authors.append(Author(id=author_id, name=name, meta=meta, works=tuple(works)))

    return Corpus(
        authors=tuple(authors),
        language=language,
        title=title,
        subtitle=subtitle,
        paper_authors=paper_authors,
        provenance=provenance,
        source_dir=base,
        manifest_path=manifest_path,
    )


def _is_ignored_name(name: str) -> bool:
    return name.startswith(".") or name.startswith("_")


def _load_directory(corpus_dir: Path) -> Corpus:
    corpus_dir = corpus_dir.resolve()
    if not corpus_dir.is_dir():
        raise CorpusError(f"corpus directory not found: {corpus_dir}")
    author_dirs = sorted(
        (p for p in corpus_dir.iterdir() if p.is_dir() and not _is_ignored_name(p.name)),
        key=lambda p: p.name.casefold(),
    )
    if not author_dirs:
        raise CorpusError(
            f"no author folders found in {corpus_dir}. Each author should have a subfolder "
            "containing .txt or .md works (or add a manifest.json)."
        )

    authors: list[Author] = []
    for author_index, author_dir in enumerate(author_dirs, start=1):
        files = sorted(
            (
                p
                for p in author_dir.rglob("*")
                if p.is_file()
                and p.suffix.lower() in TEXT_SUFFIXES
                and not _is_ignored_name(p.name)
            ),
            key=lambda p: str(p.relative_to(author_dir)).casefold(),
        )
        if not files:
            raise CorpusError(
                f"author folder {author_dir.name!r} contains no .txt/.md files"
            )
        author_id = f"A{author_index}"
        works: list[Work] = []
        for work_index, file_path in enumerate(files, start=1):
            text = _read_work_file(file_path)
            rel_path = file_path.relative_to(corpus_dir).as_posix()
            works.append(
                Work(
                    id=f"{author_id}W{work_index}",
                    title=file_path.stem,
                    year=None,
                    path=rel_path,
                    text=text,
                )
            )
        authors.append(
            Author(id=author_id, name=author_dir.name, meta={}, works=tuple(works))
        )

    return Corpus(
        authors=tuple(authors),
        language=None,
        source_dir=corpus_dir,
        manifest_path=None,
    )


def load_corpus(path: str | Path) -> Corpus:
    """Load a corpus from a directory or a JSON manifest path."""

    path = Path(path).expanduser()
    if not path.exists():
        raise CorpusError(f"corpus path does not exist: {path}")
    if path.is_file():
        if path.suffix.lower() != ".json":
            raise CorpusError(
                f"expected a corpus directory or a JSON manifest, got file: {path}"
            )
        return _load_manifest(path)
    if not path.is_dir():
        raise CorpusError(f"corpus path is neither a directory nor a file: {path}")
    manifest = path / MANIFEST_FILENAME
    if manifest.is_file():
        return _load_manifest(manifest)
    return _load_directory(path)


def corpus_fingerprint(corpus: Corpus) -> str:
    """Return a stable SHA-256 fingerprint of author/work names and text."""

    digest = hashlib.sha256()
    for author in corpus.authors:
        digest.update(author.name.encode("utf-8"))
        digest.update(b"\x00")
        for work in author.works:
            digest.update(work.title.encode("utf-8"))
            digest.update(b"\x00")
            digest.update(work.text.encode("utf-8"))
            digest.update(b"\x00")
    return digest.hexdigest()
