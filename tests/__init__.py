"""Shared helpers for the test-suite (stdlib only)."""

from __future__ import annotations

import shutil
from pathlib import Path

from author_persona import analyze_corpus, load_corpus

ZH_A = (
    "我们一家人很喜欢在一起。我们爱朋友，也爱家人。今天大家很快乐，我们笑得很开心。"
    "我们希望明天更美好，也感谢身边的人。"
)
ZH_B = (
    "我常常感到孤独。我很难过，也很害怕。我担心未来，夜里睡不着。"
    "我觉得没有人爱我，我哭了很多次。"
)
ZH_C = (
    "我认为这件事需要认真分析。因为证据不足，所以结论并不确定。"
    "我回想过去，也思考未来。研究发现，理解一个问题需要时间。"
)

EN_A = (
    "I love coming home in the evening. My family greets me, and we talk together. "
    "It is a simple joy and it makes me happy. My friends help me and I am grateful. "
    "We smile, we share, and we care for one another. Why is kindness so beautiful?"
)
EN_B = (
    "The question requires careful analysis. Because the evidence is limited, the "
    "conclusion remains uncertain. Researchers should consider alternative explanations "
    "and estimate uncertainty. It is not obvious that these patterns reflect stable "
    "dispositions rather than conventions. Consequently, any claim must be tested."
)


def write_text(path: Path, text: str, encoding: str = "utf-8") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode(encoding))


def make_zh_corpus(root: Path) -> Path:
    """Create a three-author Chinese corpus with clearly different styles."""

    root.mkdir(parents=True, exist_ok=True)
    (root / "README.md").write_text("# ignored root file\n", encoding="utf-8")
    authors = {
        "甲作者": ZH_A,
        "乙作者": ZH_B,
        "丙作者": ZH_C,
    }
    for name, base in authors.items():
        folder = root / name
        for number in (1, 2):
            # Repetition is intentional: it creates enough analysis units and
            # repeated fragments for the n-gram statistics.
            write_text(folder / f"作品{number}.txt", (base + "\n") * 6)
            (folder / f"_notes{number}.txt").write_text("ignored\n", encoding="utf-8")
    return root


def make_en_corpus(root: Path) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    for name, base in (("Alice", EN_A), ("Bob", EN_B)):
        for number in (1, 2):
            write_text(root / name / f"essay{number}.txt", (base + "\n") * 6)
    return root


def sample_markdown_document(root: Path) -> Path:
    """A small corpus with Markdown works used by loader tests."""

    root.mkdir(parents=True, exist_ok=True)
    (root / "Author One").mkdir()
    write_text(
        root / "Author One" / "essay.md",
        (
            "# Title\n\nThis is **important** prose with [a link](https://example.org).\n\n"
            "It contains enough words to be a work.\n\n"
        )
        * 12,
    )
    (root / "Author Two").mkdir()
    write_text(
        root / "Author Two" / "essay.txt",
        "Another author writes different prose. " * 30,
    )
    return root


def refresh_dir(path: Path) -> Path:
    if path.exists():
        shutil.rmtree(path)
    path.mkdir(parents=True, exist_ok=True)
    return path


def analyze_zh(root: Path, *, bootstrap: int = 30, permutations: int = 29):
    corpus = load_corpus(make_zh_corpus(root))
    return analyze_corpus(
        corpus,
        segment_size=80,
        bootstrap_replicates=bootstrap,
        permutations=permutations,
        generated_at="2026-01-02T03:04:05+00:00",
    )


def analyze_en(root: Path, *, bootstrap: int = 20, permutations: int = 19):
    corpus = load_corpus(make_en_corpus(root))
    return analyze_corpus(
        corpus,
        segment_size=80,
        bootstrap_replicates=bootstrap,
        permutations=permutations,
        generated_at="2026-01-02T03:04:05+00:00",
    )
