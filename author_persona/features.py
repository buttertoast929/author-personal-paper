"""Language features and feature metadata.

Every feature is computed on a *segment* (see :mod:`author_persona.text`).
Lexicon-based features and punctuation are expressed as rates per 1,000 tokens;
ratios and sentence-length features are in their natural units.  Feature
metadata lives in one place so that the CSV export, appendix tables and paper
text always agree.
"""

from __future__ import annotations

import re
import statistics
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache

from .lexicons import EN_LEXICON, ZH_LEXICON, ZH_STOP_TERMS
from .text import (
    CJK_CHAR_RE,
    count_tokens,
    prepare_for_analysis,
    split_sentences,
    tokenize,
)


@dataclass(frozen=True)
class FeatureSpec:
    key: str
    zh_label: str
    en_label: str
    group: str  # structure | lexical | punctuation | psycholinguistic
    unit: str  # tokens | ratio | per_1k | index
    zh_desc: str
    en_desc: str


FEATURE_SPECS: tuple[FeatureSpec, ...] = (
    FeatureSpec(
        "sentence_len_mean",
        "平均句长",
        "Mean sentence length",
        "structure",
        "tokens",
        "每个句子的平均分析单位数：中文为汉字数，英文为词数。",
        "Average number of analysis units per sentence: Chinese characters or English words.",
    ),
    FeatureSpec(
        "sentence_len_cv",
        "句长变异系数",
        "Sentence-length coefficient of variation",
        "structure",
        "ratio",
        "句子长度的标准差除以平均句长，衡量句长起伏。",
        "Standard deviation of sentence lengths divided by their mean.",
    ),
    FeatureSpec(
        "ttr",
        "类符形符比",
        "Type–token ratio",
        "lexical",
        "ratio",
        "去重后的类符数除以总形符数。对文本长度敏感，仅作描述。",
        "Number of unique types divided by all tokens. Length-sensitive; descriptive only.",
    ),
    FeatureSpec(
        "mattr",
        "移动平均类符形符比",
        "Moving-average type–token ratio (MATTR)",
        "lexical",
        "ratio",
        "滑动窗口内类符形符比的平均值；中文窗口为 100 字，英文为 50 词。",
        "Average type–token ratio across sliding windows (100 characters for Chinese, 50 words for English).",
    ),
    FeatureSpec(
        "hapax_ratio",
        "单次词比例",
        "Hapax ratio",
        "lexical",
        "ratio",
        "仅出现一次的类符占全部类符的比例。",
        "Share of types that occur exactly once.",
    ),
    FeatureSpec(
        "yule_k",
        "Yule 的 K",
        "Yule's K",
        "lexical",
        "index",
        "词汇重复度指标；数值越高表示词汇越重复、多样性越低。",
        "Lexical repetition index; higher values indicate more repetition and lower diversity.",
    ),
    FeatureSpec(
        "comma_rate",
        "逗号率",
        "Comma rate",
        "punctuation",
        "per_1k",
        "每 1,000 个分析单位中的逗号数。",
        "Commas per 1,000 tokens.",
    ),
    FeatureSpec(
        "question_rate",
        "问号率",
        "Question-mark rate",
        "punctuation",
        "per_1k",
        "每 1,000 个分析单位中的问号数。",
        "Question marks per 1,000 tokens.",
    ),
    FeatureSpec(
        "exclamation_rate",
        "感叹号率",
        "Exclamation-mark rate",
        "punctuation",
        "per_1k",
        "每 1,000 个分析单位中的感叹号数。",
        "Exclamation marks per 1,000 tokens.",
    ),
    FeatureSpec(
        "ellipsis_rate",
        "省略号率",
        "Ellipsis rate",
        "punctuation",
        "per_1k",
        "每 1,000 个分析单位中的省略号序列数（…… 或 ...）。",
        "Ellipsis sequences (…… or ...) per 1,000 tokens.",
    ),
    FeatureSpec(
        "dash_rate",
        "破折号率",
        "Dash rate",
        "punctuation",
        "per_1k",
        "每 1,000 个分析单位中的破折号序列数（——、– 或 --）。",
        "Dash sequences (——, – or --) per 1,000 tokens.",
    ),
    FeatureSpec(
        "quote_rate",
        "引号率",
        "Quotation-mark rate",
        "punctuation",
        "per_1k",
        "每 1,000 个分析单位中的成对引号数。",
        "Pairs of quotation marks per 1,000 tokens.",
    ),
    FeatureSpec(
        "pronoun_i",
        "第一人称单数",
        "First-person singular pronouns",
        "psycholinguistic",
        "per_1k",
        "中文：我；英文：I, me, my, mine, myself 及常见缩写。",
        "Chinese: 我; English: I, me, my, mine, myself and contractions.",
    ),
    FeatureSpec(
        "pronoun_we",
        "第一人称复数",
        "First-person plural pronouns",
        "psycholinguistic",
        "per_1k",
        "中文：我们、咱们、我辈等；英文：we, us, our 等。",
        "Chinese: 我们, 咱们, 我辈; English: we, us, our, etc.",
    ),
    FeatureSpec(
        "pronoun_you",
        "第二人称代词",
        "Second-person pronouns",
        "psycholinguistic",
        "per_1k",
        "中文：你、您、你们等；英文：you, your 等。",
        "Chinese: 你, 您, 你们; English: you, your, etc.",
    ),
    FeatureSpec(
        "pronoun_third",
        "第三人称代词",
        "Third-person pronouns",
        "psycholinguistic",
        "per_1k",
        "中文：他、她、它、他们、别人等；英文：he, she, it, they 及其变体。",
        "Chinese: 他, 她, 它, 他们, 别人; English: he, she, it, they and variants.",
    ),
    FeatureSpec(
        "positive_emotion",
        "积极情绪词",
        "Positive-emotion words",
        "psycholinguistic",
        "per_1k",
        "快乐、温暖、希望、美好等表达积极情感的词。",
        "Words expressing positive affect such as happy, warm, hope and beautiful.",
    ),
    FeatureSpec(
        "negative_emotion",
        "消极情绪词",
        "Negative-emotion words",
        "psycholinguistic",
        "per_1k",
        "悲伤、痛苦、孤独、绝望等表达消极情感的词。",
        "Words expressing negative affect such as sad, pain, lonely and despair.",
    ),
    FeatureSpec(
        "anxiety",
        "焦虑词",
        "Anxiety words",
        "psycholinguistic",
        "per_1k",
        "焦虑、不安、恐惧、担忧、紧张等词。",
        "Words such as anxious, uneasy, fear, worry and tension.",
    ),
    FeatureSpec(
        "anger",
        "愤怒词",
        "Anger words",
        "psycholinguistic",
        "per_1k",
        "愤怒、憎恨、厌恶、指责、咒骂等词。",
        "Words such as angry, hate, disgust, blame and curse.",
    ),
    FeatureSpec(
        "cognitive",
        "认知词",
        "Cognitive words",
        "psycholinguistic",
        "per_1k",
        "思考、认为、明白、发现、回忆、想象等心理活动词。",
        "Mental-process words such as think, believe, understand, discover, remember and imagine.",
    ),
    FeatureSpec(
        "causal",
        "因果词",
        "Causal words",
        "psycholinguistic",
        "per_1k",
        "因为、所以、因此、导致等表示因果与推断的词。",
        "Causal and inferential words such as because, therefore, thus and cause.",
    ),
    FeatureSpec(
        "tentative",
        "推测/犹豫词",
        "Tentative words",
        "psycholinguistic",
        "per_1k",
        "也许、可能、似乎、大概等表示不确定或推测的词。",
        "Hedging words such as maybe, perhaps, seem, likely and suppose.",
    ),
    FeatureSpec(
        "certainty",
        "确定性词",
        "Certainty words",
        "psycholinguistic",
        "per_1k",
        "一定、必然、确实、显然等表示确定性的词。",
        "Words expressing certainty such as always, definitely, certain and obvious.",
    ),
    FeatureSpec(
        "negation",
        "否定词",
        "Negation words",
        "psycholinguistic",
        "per_1k",
        "不、没有、无法、并非等否定表达。",
        "Negation words such as no, not, never, without and cannot.",
    ),
    FeatureSpec(
        "achievement",
        "成就/工作词",
        "Achievement and work words",
        "psycholinguistic",
        "per_1k",
        "成功、努力、完成、责任、计划、工作等词。",
        "Words such as achievement, effort, complete, responsibility, plan and work.",
    ),
    FeatureSpec(
        "social",
        "社交与关系词",
        "Social and relational words",
        "psycholinguistic",
        "per_1k",
        "朋友、家人、社会、交往、帮助等指涉人际关系与群体的词。",
        "Words referring to relationships and groups such as family, friend, society, help and together.",
    ),
    FeatureSpec(
        "sensory",
        "感官与自然意象词",
        "Sensory and nature words",
        "psycholinguistic",
        "per_1k",
        "看、听、声音、颜色、风雨、花草、山水等感官与自然词。",
        "Sensory and nature words such as see, hear, sound, colour, rain, flower, mountain and river.",
    ),
)

FEATURE_BY_KEY: dict[str, FeatureSpec] = {spec.key: spec for spec in FEATURE_SPECS}
FEATURE_KEYS: tuple[str, ...] = tuple(spec.key for spec in FEATURE_SPECS)
RATE_FEATURE_KEYS: frozenset[str] = frozenset(
    key for key, spec in FEATURE_BY_KEY.items() if spec.unit == "per_1k"
)
LEXICON_CATEGORIES: tuple[str, ...] = tuple(ZH_LEXICON.keys())

GROUP_LABELS: dict[str, tuple[str, str]] = {
    "structure": ("句子结构", "Sentence structure"),
    "lexical": ("词汇丰富度", "Lexical diversity"),
    "punctuation": ("标点使用", "Punctuation"),
    "psycholinguistic": ("心理语言特征", "Psycholinguistic lexicons"),
}


def _moving_average_ttr(tokens: list[str], window: int) -> float:
    n = len(tokens)
    if n == 0:
        return 0.0
    if n <= window:
        return len(set(tokens)) / n
    counts = Counter(tokens[:window])
    unique = len(counts)
    total = unique / window
    n_windows = n - window + 1
    for i in range(1, n_windows):
        outgoing = tokens[i - 1]
        incoming = tokens[i + window - 1]
        counts[outgoing] -= 1
        if counts[outgoing] == 0:
            del counts[outgoing]
            unique -= 1
        if incoming in counts:
            counts[incoming] += 1
        else:
            counts[incoming] = 1
            unique += 1
        total += unique / window
    return total / n_windows


def _yule_k(tokens: list[str]) -> float:
    n = len(tokens)
    if n == 0:
        return 0.0
    counts = Counter(tokens)
    return 10_000.0 * (sum(c * c for c in counts.values()) - n) / (n * n)


@lru_cache(maxsize=2)
def _zh_lexicon_pattern() -> tuple[re.Pattern[str], dict[str, str | None]]:
    mapping: dict[str, str | None] = {}
    for category, terms in ZH_LEXICON.items():
        for term in terms:
            mapping[term] = category
    for term in ZH_STOP_TERMS:
        # Stop terms are guaranteed not to shadow a category (see lexicons.py).
        mapping.setdefault(term, None)
    entries = sorted(mapping, key=len, reverse=True)
    pattern = re.compile("|".join(re.escape(entry) for entry in entries))
    return pattern, mapping


@lru_cache(maxsize=2)
def _en_lexicon_pattern() -> tuple[re.Pattern[str], dict[str, str]]:
    mapping = {
        term: category
        for category, terms in EN_LEXICON.items()
        for term in terms
    }
    entries = sorted(mapping, key=len, reverse=True)
    body = "|".join(re.escape(entry) for entry in entries)
    pattern = re.compile(
        rf"(?<![A-Za-z])(?:{body})(?![A-Za-z])",
        flags=re.IGNORECASE,
    )
    return pattern, mapping


def lexicon_counts(text: str, language: str) -> dict[str, int]:
    """Count lexicon hits per category using longest-match-first scanning."""

    counts = {category: 0 for category in LEXICON_CATEGORIES}
    if language == "zh":
        pattern, mapping = _zh_lexicon_pattern()
        for match in pattern.finditer(text):
            category = mapping.get(match.group(0))
            if category is not None:
                counts[category] += 1
        return counts
    if language == "en":
        pattern, mapping = _en_lexicon_pattern()
        scan_text = text.replace("’", "'")
        for match in pattern.finditer(scan_text):
            category = mapping[match.group(0).lower()]
            counts[category] += 1
        return counts
    raise ValueError(f"unsupported language: {language!r}")


@dataclass(frozen=True)
class SegmentFeatures:
    tokens: int
    sentences: int
    features: dict[str, float]


def extract_segment_features(text: str, language: str) -> SegmentFeatures:
    """Compute all features for one segment of text.

    ``text`` is expected to be a segment produced by
    :func:`author_persona.text.split_segments`, but the function also accepts
    any raw string.
    """

    if language not in ("zh", "en"):
        raise ValueError(f"unsupported language: {language!r}")
    tokens = tokenize(text, language)
    n_tokens = len(tokens)
    sentences = split_sentences(text, language)
    lengths = [count_tokens(s, language) for s in sentences]
    lengths = [n for n in lengths if n > 0]
    n_sentences = len(lengths)

    if lengths:
        sent_mean = statistics.fmean(lengths)
        sent_cv = statistics.stdev(lengths) / sent_mean if len(lengths) > 1 and sent_mean > 0 else 0.0
    else:
        sent_mean = 0.0
        sent_cv = 0.0

    type_count = len(set(tokens))
    ttr = type_count / n_tokens if n_tokens else 0.0
    mattr = _moving_average_ttr(tokens, window=100 if language == "zh" else 50)
    hapax_ratio = 0.0
    if type_count and n_tokens:
        counts = Counter(tokens)
        hapax_ratio = sum(1 for c in counts.values() if c == 1) / type_count
    yule_k = _yule_k(tokens)

    norm = prepare_for_analysis(text)
    comma_count = len(re.findall(r"[，,]", norm))
    question_count = len(re.findall(r"[？?]", norm))
    exclamation_count = len(re.findall(r"[！!]", norm))
    ellipsis_count = len(re.findall(r"…+|\.{3,}", norm))
    dash_count = len(re.findall(r"—+|–+|--+", norm))
    quote_chars = sum(norm.count(ch) for ch in '"“”「」『』')
    quote_pairs = quote_chars / 2.0

    per_1k = (lambda count: 1000.0 * count / n_tokens) if n_tokens else (lambda count: 0.0)

    values: dict[str, float] = {
        "sentence_len_mean": sent_mean,
        "sentence_len_cv": sent_cv,
        "ttr": ttr,
        "mattr": mattr,
        "hapax_ratio": hapax_ratio,
        "yule_k": yule_k,
        "comma_rate": per_1k(comma_count),
        "question_rate": per_1k(question_count),
        "exclamation_rate": per_1k(exclamation_count),
        "ellipsis_rate": per_1k(ellipsis_count),
        "dash_rate": per_1k(dash_count),
        "quote_rate": per_1k(quote_pairs),
    }
    lex = lexicon_counts(norm, language)
    for category in LEXICON_CATEGORIES:
        values[category] = per_1k(lex[category])

    missing = set(FEATURE_KEYS) - set(values)
    if missing:
        raise RuntimeError(f"feature extraction is missing keys: {sorted(missing)}")

    ordered = {key: float(values[key]) for key in FEATURE_KEYS}
    return SegmentFeatures(tokens=n_tokens, sentences=n_sentences, features=ordered)
