"""Language detection, light text cleaning, tokenisation and segmentation.

The project deliberately avoids third-party NLP dependencies.  English is
tokenised into words; Chinese is analysed at the character level, which is a
common, transparent choice in stylometry when a word segmenter is unavailable.
All quantities that enter a comparison are defined relative to the chosen
language so that Chinese and English corpora can each be analysed internally.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

# CJK Unified Ideographs (including Extension A and the supplementary planes)
# are counted as Chinese tokens.  Kana and Hangul are intentionally not
# included: the analyser supports Chinese and English.
CJK_CHAR_CLASS = "\u3400-\u4dbf\u4e00-\u9fff\U00020000-\U0002a6df"
CJK_CHAR_RE = re.compile(f"[{CJK_CHAR_CLASS}]")
CJK_RUN_RE = re.compile(f"[{CJK_CHAR_CLASS}]+")
LATIN_LETTER_RE = re.compile(r"[A-Za-z]")
WORD_RE = re.compile(r"[A-Za-z]+(?:['’][A-Za-z]+)?")
CJK_CHAR_RE_STR = CJK_CHAR_CLASS

ZH_SENTENCE_ENDERS = set("。！？!?…")
CLOSING_MARKS = set("”’」』）】》〉\"')]}")

_EN_ABBREVIATIONS = {
    "mr", "mrs", "ms", "dr", "prof", "sr", "jr", "st", "mt", "etc", "e.g",
    "i.e", "vs", "v", "fig", "figs", "no", "nos", "vol", "vols", "pp", "p",
    "ed", "eds", "al", "inc", "ltd", "co", "corp", "dept", "univ", "approx",
    "jan", "feb", "mar", "apr", "jun", "jul", "aug", "sep", "sept", "oct",
    "nov", "dec", "rev", "gen", "col", "lt", "sgt", "capt", "pres",
}

_SENTENCE_CANDIDATE_RE = re.compile(r"([.!?]+)([\"’')\]]*)(\s+)(?=\S)")


@dataclass(frozen=True)
class LanguageGuess:
    """Result of a simple script-based language check."""

    language: str
    cjk_chars: int
    latin_letters: int
    score: float  # fraction of CJK characters among CJK + Latin letters


def guess_language(text: str, threshold: float = 0.2) -> LanguageGuess:
    """Guess whether *text* is primarily Chinese (``zh``) or English (``en``).

    ``threshold`` is the share of CJK ideographs among CJK ideographs and Latin
    letters.  The rule is intentionally simple and transparent.  An explicit
    language in a manifest always overrides this guess.
    """

    cjk = len(CJK_CHAR_RE.findall(text))
    latin = len(LATIN_LETTER_RE.findall(text))
    total = cjk + latin
    if total == 0:
        return LanguageGuess("und", cjk, latin, 0.0)
    score = cjk / total
    if score >= threshold:
        return LanguageGuess("zh", cjk, latin, score)
    return LanguageGuess("en", cjk, latin, score)


def detect_language(text: str, threshold: float = 0.2) -> str:
    """Return ``zh``, ``en`` or ``und`` for *text*."""

    return guess_language(text, threshold=threshold).language


def normalize_newlines(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def prepare_for_analysis(text: str) -> str:
    """Normalise whitespace while preserving punctuation and wording."""

    text = unicodedata.normalize("NFC", normalize_newlines(text))
    text = text.replace("\ufeff", "").replace("\u00a0", " ")
    return re.sub(r"\s+", " ", text).strip()


def strip_markdown(text: str) -> str:
    """Remove common Markdown decoration while keeping the prose.

    This is deliberately conservative: only syntax that would otherwise be
    counted as content is removed (headings, list bullets, quote markers,
    emphasis markers, inline code ticks, simple links, images, HTML tags, and
    YAML front matter).  URLs inside Markdown links are dropped with the link.
    """

    text = normalize_newlines(text)
    # YAML front matter at the very start of a file.
    text = re.sub(r"\A---\s*\n.*?\n---\s*\n", "", text, flags=re.S)
    # Images are not prose.  Link labels are kept.
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    # Fenced code markers (we keep the code text itself).
    text = re.sub(r"(?m)^\s*```[^\n]*$", "", text)
    text = re.sub(r"</?[A-Za-z][^>]*>", "", text)
    out_lines: list[str] = []
    for line in text.split("\n"):
        line = re.sub(r"^\s{0,3}#{1,6}\s*", "", line)
        line = re.sub(r"^\s{0,3}>\s?", "", line)
        line = re.sub(r"^\s{0,3}[-*+]\s+", "", line)
        line = re.sub(r"^\s{0,3}\d+\.\s+", "", line)
        line = line.replace("**", "").replace("__", "").replace("*", "")
        line = line.replace("`", "")
        out_lines.append(line)
    text = "\n".join(out_lines)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip() + "\n"


def tokenize(text: str, language: str) -> list[str]:
    """Return analysis tokens.

    Chinese: each CJK ideograph is one token (punctuation is excluded).
    English: case-folded words, retaining internal apostrophes.
    """

    if language == "zh":
        return CJK_CHAR_RE.findall(text)
    if language == "en":
        return [m.group(0).lower().replace("’", "'") for m in WORD_RE.finditer(text)]
    raise ValueError(f"unsupported language: {language!r}")


def count_tokens(text: str, language: str) -> int:
    return len(tokenize(text, language))


def _split_sentences_zh(text: str) -> list[str]:
    text = prepare_for_analysis(text)
    if not text:
        return []
    sentences: list[str] = []
    buf: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        buf.append(ch)
        i += 1
        if ch in ZH_SENTENCE_ENDERS:
            # Absorb runs such as "？！", "……" and immediately following
            # closing quotation marks / brackets.
            while i < n and (text[i] in ZH_SENTENCE_ENDERS or text[i] in CLOSING_MARKS):
                buf.append(text[i])
                i += 1
            sentence = "".join(buf).strip()
            if sentence:
                sentences.append(sentence)
            buf = []
    tail = "".join(buf).strip()
    if tail:
        sentences.append(tail)
    return sentences


def _split_sentences_en(text: str) -> list[str]:
    text = prepare_for_analysis(text)
    if not text:
        return []
    sentences: list[str] = []
    start = 0
    for match in _SENTENCE_CANDIDATE_RE.finditer(text):
        punctuation, _closers, _space = match.groups()
        before = text[start:match.start()]
        word_match = re.search(r"([A-Za-z]+)$", before)
        word = word_match.group(1) if word_match else ""
        lower_word = word.lower()
        if "." in punctuation:
            # Avoid the most common abbreviation and initial traps.  A final
            # period at the end of the text is still handled by the tail.
            if lower_word in _EN_ABBREVIATIONS:
                continue
            if len(word) == 1 and word.isalpha():
                continue
        end = match.end()
        sentence = text[start:end].strip()
        if sentence:
            sentences.append(sentence)
        start = end
    tail = text[start:].strip()
    if tail:
        sentences.append(tail)
    return sentences


def split_sentences(text: str, language: str) -> list[str]:
    """Split prose into sentences without external tokenizers."""

    if language == "zh":
        return _split_sentences_zh(text)
    if language == "en":
        return _split_sentences_en(text)
    raise ValueError(f"unsupported language: {language!r}")


def split_segments(
    text: str,
    language: str,
    target_tokens: int = 220,
    tail_min_tokens: int = 40,
) -> list[str]:
    """Split a work into roughly equal segments of whole sentences.

    A new segment is started after the accumulator reaches ``target_tokens``.
    A short final fragment is merged into the previous segment when possible.
    Segmentation is deterministic and happens inside a single work, so segments
    never cross work boundaries.
    """

    if target_tokens < 2:
        raise ValueError("target_tokens must be at least 2")
    sentences = [s for s in split_sentences(text, language) if s.strip()]
    if not sentences:
        return []
    chunks: list[list[str]] = []
    current: list[str] = []
    current_tokens = 0
    for sentence in sentences:
        current.append(sentence)
        current_tokens += count_tokens(sentence, language)
        if current_tokens >= target_tokens:
            chunks.append(current)
            current = []
            current_tokens = 0
    if current:
        if chunks and current_tokens < tail_min_tokens:
            chunks[-1].extend(current)
        else:
            chunks.append(current)
    joiner = "" if language == "zh" else " "
    segments = [joiner.join(chunk).strip() for chunk in chunks]
    return [s for s in segments if count_tokens(s, language) > 0]
