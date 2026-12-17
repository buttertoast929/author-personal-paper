"""English paper builder: turns an AnalysisResult into a Document."""

from __future__ import annotations

from .analysis import AnalysisResult, AuthorProfile, DimensionScore
from .document import (
    BulletList,
    Document,
    EquationBlock,
    FigureBlock,
    Paragraph,
    Section,
    TableBlock,
)
from .features import FEATURE_BY_KEY, FEATURE_SPECS, GROUP_LABELS
from .paper_common import (
    DEFAULT_KICKERS,
    FILENAMES,
    KEYWORDS,
    build_figures,
    distance_pairs,
    feature_extreme,
    format_ci,
    format_int,
    format_paper_date,
    format_percent,
    fmt,
    interval_coverage,
    ngrams_by_author,
    resolve_metadata,
    score_contributions,
    sorted_references,
)
from .rubrics import DIMENSIONS, DIMENSION_BY_KEY

LANG = "en"

BOUNDARY_NOTE = (
    "This paper analyses not the real author but an “implied author” constructed from the corpus. "
    "The five dimensions are exploratory, Big-Five-inspired scales specified in advance by this "
    "project, and their weights are not calibrated on the corpus. All indices are relative only to "
    "the authors in this corpus. The results must not be used for psychological diagnosis, hiring, "
    "insurance, education tracking, surveillance, or other automated decisions about individuals, "
    "nor should they be treated as claims about an author's actual personality, mental health, or "
    "moral character."
)


# ---------------------------------------------------------------------------
# Language helpers
# ---------------------------------------------------------------------------

def _en_join(items: list[str] | tuple[str, ...]) -> str:
    values = [item for item in items if item]
    if not values:
        return ""
    if len(values) == 1:
        return values[0]
    if len(values) == 2:
        return f"{values[0]} and {values[1]}"
    return ", ".join(values[:-1]) + f", and {values[-1]}"


def _authors_inline(names: list[str], limit: int = 5) -> str:
    if len(names) <= limit:
        return _en_join(names)
    return _en_join(names[:limit]) + ", and others"


def _p_text(p_value: float) -> str:
    if p_value < 0.001:
        return "p < 0.001"
    return f"p = {p_value:.3f}"


def _fmt_z(value: float) -> str:
    return fmt(value, 2).replace("-", "−")


def _pct(value: float, digits: int = 0) -> str:
    return format_percent(value, digits)


def _unit_word(result: AnalysisResult) -> str:
    return "characters" if result.language == "zh" else "words"


def _language_name(result: AnalysisResult) -> str:
    return {"zh": "Chinese", "en": "English"}.get(result.language, result.language)


def _works_cell(author: AuthorProfile) -> str:
    parts = []
    for work in author.works:
        title = f"“{work.title}”"
        if work.year:
            title += f" ({work.year})"
        parts.append(title)
    return "; ".join(parts)


def _extreme_phrase(names: list[str], value_text: str) -> str:
    if len(names) == 1:
        return f"{names[0]} ({value_text})"
    return _en_join(names) + f" (tied at {value_text})"


def _leader_sentence(result: AnalysisResult) -> str:
    by_author: dict[str, list[str]] = {author.author_id: [] for author in result.authors}
    for dimension in DIMENSIONS:
        scores = result.scores_for_dimension(dimension.key)
        top = min(item.rank for item in scores)
        for score in scores:
            if score.rank == top:
                by_author[score.author_id].append(dimension.en_name)
    clauses = []
    for author in result.authors:
        dims = by_author.get(author.author_id, [])
        if dims:
            clauses.append(f"{author.name} ranked first on {_en_join(dims)}")
    return "; ".join(clauses) + "." if clauses else ""


def _top_dimension(result: AnalysisResult, author_id: str) -> DimensionScore:
    return result.author_ranked_scores(author_id)[0]


# ---------------------------------------------------------------------------
# Tables
# ---------------------------------------------------------------------------

def _table(
    label: str,
    caption: str,
    headers: tuple[str, ...],
    rows: list[tuple[str, ...]],
    note: str | None = None,
    align: tuple[str, ...] | None = None,
) -> TableBlock:
    return TableBlock(
        label=label,
        caption=caption,
        headers=headers,
        rows=tuple(rows),
        note=note,
        align=align,
    )


def _corpus_table(result: AnalysisResult) -> TableBlock:
    rows: list[tuple[str, ...]] = []
    for author in result.authors:
        rows.append(
            (
                author.name,
                _works_cell(author),
                str(len(author.works)),
                format_int(author.tokens),
                format_int(author.segments),
                format_int(author.sentences),
            )
        )
    rows.append(
        (
            "Total",
            "—",
            str(result.total_works),
            format_int(result.total_tokens),
            format_int(result.total_segments),
            format_int(result.total_sentences),
        )
    )
    return _table(
        "Table 1",
        "Corpus composition and per-author sample size",
        ("Author", "Works (year)", "Works", "Analysis units", "Segments", "Sentences"),
        rows,
        note=(
            "An analysis unit is a Chinese character or an English word. Counts are based on body text "
            "after removing page headers/footers and Markdown decoration. Work years come from corpus "
            "metadata and are omitted when unavailable."
        ),
        align=("left", "left", "right", "right", "right", "right"),
    )


def _rubric_table() -> TableBlock:
    rows: list[tuple[str, ...]] = []
    for dimension in DIMENSIONS:
        parts = []
        for component in dimension.components:
            sign = "+" if component.direction > 0 else "−"
            parts.append(
                f"{FEATURE_BY_KEY[component.feature].en_label} {component.weight:.2f} ({sign})"
            )
        rows.append((dimension.en_name, "; ".join(parts), dimension.en_description))
    return _table(
        "Table 2",
        "A-priori composition, weights and directions of the five dimensions",
        ("Dimension", "Components (absolute weight; direction)", "Scale description"),
        rows,
        note=(
            "Absolute weights within a dimension sum to 1; “−” marks reverse scoring. Weights and "
            "directions were specified by the researchers in advance and were neither estimated nor "
            "validated on this corpus."
        ),
    )


def _feature_table(result: AnalysisResult) -> TableBlock:
    feature_keys = [
        "sentence_len_mean",
        "mattr",
        "pronoun_i",
        "cognitive",
        "sensory",
        "positive_emotion",
        "negative_emotion",
        "social",
    ]
    headers = ("Author",) + tuple(FEATURE_BY_KEY[key].en_label for key in feature_keys)
    rows: list[tuple[str, ...]] = []
    for author in result.authors:
        cells = [author.name]
        for key in feature_keys:
            value = author.features[key]
            if key in ("sentence_len_mean", "mattr"):
                cells.append(fmt(value, 1 if key == "sentence_len_mean" else 3))
            else:
                cells.append(fmt(value, 1))
        rows.append(tuple(cells))
    return _table(
        "Table 3",
        "Author means for eight representative linguistic features",
        headers,
        rows,
        note=(
            "Mean sentence length is in analysis units (Chinese characters or English words); MATTR "
            "is a proportion; the remaining six columns are rates per 1,000 analysis units."
        ),
        align=("left",) + tuple("right" for _ in feature_keys),
    )


def _dimension_table(result: AnalysisResult) -> TableBlock:
    rows: list[tuple[str, ...]] = []
    n_authors = len(result.authors)
    for author in result.authors:
        for score in result.author_scores(author.author_id):
            rows.append(
                (
                    author.name,
                    score.dimension_name_en,
                    fmt(score.score, 1),
                    format_ci(score.ci_low, score.ci_high, 1),
                    f"{score.rank}/{n_authors}",
                    _pct(score.top1_frequency, 0),
                )
            )
    return _table(
        "Table 4",
        "Five-dimensional relative indices, 95% confidence intervals and rank stability",
        ("Author", "Dimension", "Relative index", "95% CI", "Within-corpus rank", "Top-1 frequency"),
        rows,
        note=(
            "Relative index = 100 × Φ(dimension score); 50 corresponds to the corpus-average raw "
            "tendency. The 95% CI comes from a segment bootstrap (B = "
            f"{result.bootstrap_replicates}) with fixed feature centres, scales and rubric "
            "parameters. “Top-1 frequency” is the proportion of bootstrap samples in which the "
            "author ranked first on that dimension."
        ),
        align=("left", "left", "right", "center", "center", "right"),
    )


def _distance_table(result: AnalysisResult) -> TableBlock:
    authors = result.authors
    fd = result.distances.feature_distance
    dd = result.distances.dimension_distance
    rows: list[tuple[str, ...]] = []
    for i in range(len(authors)):
        for j in range(i + 1, len(authors)):
            rows.append(
                (
                    f"{authors[i].name}–{authors[j].name}",
                    fmt(fd[i][j], 2),
                    fmt(dd[i][j], 1),
                )
            )
    rows.sort(key=lambda row: (float(row[1]), row[0]))
    return _table(
        "Table 5",
        "Pairwise linguistic-feature and persona-profile distances",
        ("Author pair", "Linguistic-feature distance", "Persona-profile distance"),
        rows,
        note=(
            f"Linguistic-feature distance is the Euclidean distance between the {len(result.distances.mapped_features)} "
            "mapped-feature z-scores; persona-profile distance is the Euclidean distance between the "
            "five relative indices. Smaller values indicate greater similarity. The two distances "
            "have different units and should not be compared directly."
        ),
        align=("left", "right", "right"),
    )


def _ngram_table(result: AnalysisResult) -> TableBlock | None:
    grouped = ngrams_by_author(result)
    rows: list[tuple[str, ...]] = []
    for author in result.authors:
        for finding in grouped.get(author.author_id, [])[:6]:
            rows.append(
                (
                    author.name,
                    str(finding.rank),
                    finding.ngram,
                    str(finding.author_count),
                    str(finding.other_count),
                    fmt(finding.z, 2),
                )
            )
    if not rows:
        return None
    unit = "character bigrams from contiguous Chinese text" if result.language == "zh" else "word unigrams"
    return _table(
        "Table 6",
        "Most distinctive language fragments per author (up to six)",
        ("Author", "Rank", "Fragment", "Author count", "Other-author count", "Weighted log-odds z"),
        rows,
        note=(
            f"Chinese uses {unit}; English uses word unigrams. Scores follow the weighted log-odds "
            "method of Monroe et al. (2008) with a symmetric Dirichlet prior (α = 0.5); candidates "
            f"below an author count of {result.ngram_min_count} are excluded. The measure is a "
            "descriptive ranking, not a significance test."
        ),
        align=("left", "right", "left", "right", "right", "right"),
    )


def _feature_dictionary_table() -> TableBlock:
    rows: list[tuple[str, ...]] = []
    for spec in FEATURE_SPECS:
        rows.append(
            (
                f"{spec.en_label} ({spec.key})",
                GROUP_LABELS[spec.group][1],
                spec.en_desc,
            )
        )
    return _table(
        "Table A1",
        "Complete feature dictionary",
        ("Feature (code)", "Group", "Definition"),
        rows,
        note=(
            "The lexicon was written for this project and is conceptually inspired by LIWC-style "
            "psycholinguistic tools, but it is not the official LIWC dictionary and has not been "
            "calibrated against it. Chinese matching is character-based and approximate."
        ),
    )


# ---------------------------------------------------------------------------
# Narrative helpers
# ---------------------------------------------------------------------------

def _abstract_paragraphs(result: AnalysisResult) -> tuple[str, ...]:
    names = _authors_inline([author.name for author in result.authors])
    top_fragments = []
    for author in result.authors[:5]:
        top = _top_dimension(result, author.author_id)
        top_fragments.append(
            f"{author.name}'s {top.dimension_name_en} ({fmt(top.score)}, 95% CI "
            f"{format_ci(top.ci_low, top.ci_high)})"
        )
    if len(result.authors) > 5:
        top_text = "; ".join(top_fragments) + "; and others"
    else:
        top_text = "; ".join(top_fragments)
    work_word = "work" if result.total_works == 1 else "works"
    author_word = "author" if result.total_authors == 1 else "authors"
    first = (
        "This paper presents a reproducible workflow for textual persona profiling: a multi-author "
        "corpus is segmented into passages, structural, lexical and psycholinguistic features are "
        "extracted, and the features are mapped onto five Big-Five-inspired dimensions with explicit "
        f"weights. The corpus contains {result.total_works} {work_word} by {result.total_authors} "
        f"{author_word} ({names}), with {format_int(result.total_tokens)} analysis units and "
        f"{format_int(result.total_segments)} segments."
    )
    second = (
        "Under the present scales, the relatively strongest dimensions within the authors' "
        f"profiles were: {top_text}. A segment-level permutation MANOVA found that author identity explained "
        f"{result.permanova.r2 * 100:.1f}% of the variance in the mapped features "
        f"(R² = {result.permanova.r2:.3f}, {_p_text(result.permanova.p_value)})."
    )
    covering, total_cells = interval_coverage(result)
    third = (
        "The 95% intervals for the relative indices come from segment resampling; "
        f"{covering} of {total_cells} author–dimension intervals covered 50. These profiles "
        "are relative to the present corpus and describe an implied author constructed from the "
        "texts; they are not a psychological diagnosis of the real writers."
    )
    return first, second, third


def _feature_overview_paragraph(result: AnalysisResult) -> str:
    unit = _unit_word(result)

    def rate_phrase(feature_key: str) -> str:
        label = FEATURE_BY_KEY[feature_key].en_label
        high_names, high_value = feature_extreme(result, feature_key, highest=True)
        low_names, low_value = feature_extreme(result, feature_key, highest=False)
        return (
            f"{label} frequency was highest for {_extreme_phrase(high_names, fmt(high_value))} "
            f"and lowest for {_extreme_phrase(low_names, fmt(low_value))}"
        )

    high_mattr, high_mattr_value = feature_extreme(result, "mattr", highest=True)
    low_mattr, low_mattr_value = feature_extreme(result, "mattr", highest=False)
    high_sent, high_sent_value = feature_extreme(result, "sentence_len_mean", highest=True)
    low_sent, low_sent_value = feature_extreme(result, "sentence_len_mean", highest=False)
    return (
        "Table 3 summarizes eight representative features. In terms of lexical diversity, MATTR was "
        f"highest for {_extreme_phrase(high_mattr, fmt(high_mattr_value, 3))} and lowest for "
        f"{_extreme_phrase(low_mattr, fmt(low_mattr_value, 3))}; mean sentence length (in {unit}) "
        f"was longest for {_extreme_phrase(high_sent, fmt(high_sent_value))} and shortest for "
        f"{_extreme_phrase(low_sent, fmt(low_sent_value))}. "
        f"All lexicon rates in the following sentences are per 1,000 analysis units. "
        f"For pronouns, {rate_phrase('pronoun_i')}. "
        f"Among psycholinguistic categories, {rate_phrase('cognitive')}; {rate_phrase('sensory')}; "
        f"{rate_phrase('positive_emotion')}; {rate_phrase('negative_emotion')}; and "
        f"{rate_phrase('social')}. These contrasts describe language choices, not personality "
        "differences per se; the next section organises them into five scales, and Section 5 "
        "subjects them to alternative explanations."
    )


def _portrait_paragraph(result: AnalysisResult, author: AuthorProfile) -> str:
    ranked = result.author_ranked_scores(author.author_id)
    top, second, bottom = ranked[0], ranked[1], ranked[-1]
    n_authors = len(result.authors)
    top_items = score_contributions(result, top, "en")[:2]
    bottom_items = list(reversed(score_contributions(result, bottom, "en")))[:2]

    def contribution_phrase(items: list[tuple[str, float, float]]) -> str:
        return _en_join(
            [f"{label} (z = {_fmt_z(z)})" for label, _contribution, z in items]
        )

    top_ci = format_ci(top.ci_low, top.ci_high)
    bottom_ci = format_ci(bottom.ci_low, bottom.ci_high)
    return (
        f"**{author.name}.** The relatively strongest dimension in this author's five-dimensional "
        f"profile was {top.dimension_name_en} (index {fmt(top.score)}, 95% CI {top_ci}; rank "
        f"{top.rank}/{n_authors} within the corpus, bootstrap top-1 frequency "
        f"{_pct(top.top1_frequency)}), followed by {second.dimension_name_en} (index "
        f"{fmt(second.score)}). The relatively weakest was {bottom.dimension_name_en} (index "
        f"{fmt(bottom.score)}, 95% CI {bottom_ci}; rank {bottom.rank}/{n_authors}). In terms of "
        f"scale composition, the two largest contributors to {top.dimension_name_en} were "
        f"{contribution_phrase(top_items)}; the two smallest contributors to "
        f"{bottom.dimension_name_en} were {contribution_phrase(bottom_items)}."
    )


def _uncertainty_paragraph(result: AnalysisResult) -> str:
    combos: list[tuple[AuthorProfile, DimensionScore]] = []
    for author in result.authors:
        for score in result.author_scores(author.author_id):
            combos.append((author, score))
    total = len(combos)
    covering = sum(1 for _author, score in combos if score.ci_low <= 50.0 <= score.ci_high)
    widest_author, widest_score = max(
        combos, key=lambda item: item[1].ci_high - item[1].ci_low
    )
    most_stable_author, most_stable = max(
        combos, key=lambda item: item[1].top1_frequency
    )
    width = widest_score.ci_high - widest_score.ci_low
    return (
        f"Across all {total} author–dimension combinations, {covering} had 95% intervals covering "
        f"50. The widest interval belonged to {widest_author.name}'s "
        f"{widest_score.dimension_name_en} ({format_ci(widest_score.ci_low, widest_score.ci_high)}, "
        f"width {fmt(width)}). The highest bootstrap top-1 frequency was for "
        f"{most_stable_author.name}'s {most_stable.dimension_name_en} "
        f"({_pct(most_stable.top1_frequency)}). These numbers show that point estimates provide a "
        "readable ordering, but interval width and rank stability caution against treating that "
        "ordering as certain, let alone translating it directly into claims about real personality."
    )


def _distance_paragraph(result: AnalysisResult) -> str:
    n_authors = len(result.authors)
    feature_pairs = distance_pairs(result, "feature")
    dimension_pairs = distance_pairs(result, "dimension")
    if n_authors == 2:
        return (
            "The corpus has only two authors, so there is a single author pair: the "
            f"linguistic-feature distance is {fmt(feature_pairs[0][0], 2)} and the persona-profile "
            f"distance is {fmt(dimension_pairs[0][0], 1)}. With two authors, relative indices are "
            "necessarily mirrored, and the distance values are descriptive only; they do not "
            "support inferences about the structure of similarity."
        )
    close_f = feature_pairs[0]
    far_f = feature_pairs[-1]
    close_d = dimension_pairs[0]
    far_d = dimension_pairs[-1]
    return (
        f"Using the standardised distance across the {len(result.distances.mapped_features)} mapped "
        f"features, the closest pair was {close_f[1]}–{close_f[2]} ({fmt(close_f[0], 2)}) and the "
        f"farthest was {far_f[1]}–{far_f[2]} ({fmt(far_f[0], 2)}). Using the five-dimensional index "
        f"distance, the closest pair was {close_d[1]}–{close_d[2]} ({fmt(close_d[0], 1)}) and the "
        f"farthest was {far_d[1]}–{far_d[2]} ({fmt(far_d[0], 1)}). The two rankings need not agree: "
        "the former retains more feature-level detail, whereas the latter retains only positions on "
        "the five dimensions."
    )


def _permanova_paragraph(result: AnalysisResult) -> str:
    perm = result.permanova
    p_text = _p_text(perm.p_value)
    if perm.pseudo_f is None:
        stats_text = (
            "Within-group variation was close to zero, so a stable pseudo-F could not be computed "
            f"(R² = {perm.r2:.3f}, {p_text})"
        )
    else:
        stats_text = (
            "A segment-level PERMANOVA found that author identity explained "
            f"R² = {perm.r2:.3f} of the variance in the mapped features (pseudo-F = "
            f"{perm.pseudo_f:.2f}, {p_text})"
        )
    if perm.p_value > 0.05:
        interpretation = (
            "At the 0.05 level, the null of no author difference was not rejected; author labels "
            "have limited ability to separate the feature space."
        )
    elif perm.r2 < 0.10:
        interpretation = (
            "Author differences are detectable, but author labels explain only a small share of "
            "segment-level variation. Most variation lies within authors—across works, topics and "
            "passages."
        )
    elif perm.r2 < 0.30:
        interpretation = (
            "Author differences explain a substantial share of segment-level variation, although "
            "within-author variation remains visible."
        )
    else:
        interpretation = "Author differences are the main source of segment-level linguistic variation."
    return (
        f"{stats_text}. {interpretation} Note that the test treats multiple segments from the same "
        "work as exchangeable observations and ignores clustering at the work level; its p-value is "
        "therefore an optimistic, exploratory piece of evidence rather than a strict test of "
        "population-level differences between real authors."
    )


def _ngram_narrative(result: AnalysisResult) -> str | None:
    grouped = ngrams_by_author(result)
    clauses = []
    for author in result.authors:
        findings = grouped.get(author.author_id, [])[:3]
        if not findings:
            continue
        fragments = ", ".join(f"“{finding.ngram}”" for finding in findings)
        clauses.append(f"Distinctive fragments for {author.name} included {fragments}")
    if not clauses:
        return None
    return (
        "; ".join(clauses)
        + ". These fragments mix content words, function-word collocations and orthographic habits: "
        "some point directly to a topic, whereas others are simply frequent grammatical combinations. "
        "They support the descriptive conclusion that the authors' language choices are "
        "distinguishable, but no single fragment is evidence about personality."
    )


# ---------------------------------------------------------------------------
# Document assembly
# ---------------------------------------------------------------------------

def build_en_document(
    result: AnalysisResult,
    *,
    title: str | None = None,
    subtitle: str | None = None,
    paper_authors: str | None = None,
) -> Document:
    final_title, final_subtitle, final_authors = resolve_metadata(
        result, LANG, title=title, subtitle=subtitle, paper_authors=paper_authors
    )
    figures = build_figures(result, LANG)
    date = format_paper_date(result.generated_at, LANG)
    authors = result.authors
    n_authors = len(authors)
    names = _authors_inline([author.name for author in authors], limit=6)
    language_name = _language_name(result)
    ngram_table = _ngram_table(result)

    stats = (
        ("Authors", str(result.total_authors)),
        ("Works", str(result.total_works)),
        ("Analysis units", format_int(result.total_tokens)),
        ("Segments", format_int(result.total_segments)),
        ("Dimensions", str(len(DIMENSIONS))),
    )
    footer_note = (
        f"This file was generated automatically by Author Persona Lab v{result.version} at "
        f"{result.generated_at}; the corpus fingerprint is `{result.corpus_fingerprint}`. "
        "Generated text, tables and figures must be reviewed by a human researcher for method, "
        "data and interpretation before formal publication or decision-making."
    )

    sections: list[Section] = []

    # ---- 1 Introduction ----
    sections.append(
        Section(
            "1 Introduction",
            (
                Paragraph(
                    "The intuition that “the style is the man” is old: readers readily infer "
                    "temperament, experience and an inner life from prose. Modern stylometry gives "
                    "this intuition a testable form. Word frequencies, function words, syntax and "
                    "punctuation are not irrelevant noise but relatively stable individual "
                    "differences (Mosteller & Wallace, 1964; Pennebaker & King, 1999; "
                    "Stamatatos, 2009)."
                ),
                Paragraph(
                    "Computational linguistics and psycholinguistics further link linguistic "
                    "features to social and psychological variables. Studies of social-media text "
                    "show that word choice predicts self-reported personality traits with limited "
                    "but replicable accuracy (Kosinski et al., 2013; Park et al., 2015; "
                    "Schwartz et al., 2013), while dictionary tools such as LIWC make categories "
                    "for affect, cognition, social reference and pronoun use operational "
                    "(Tausczik & Pennebaker, 2010; Boyd et al., 2022)."
                ),
                Paragraph(
                    "However, moving from “language correlates with personality” to “a paper that "
                    "profiles the personality of an author from a text” raises several questions "
                    "that cannot be skipped. First, the speaker in a text is not the author: "
                    "fiction, dialogue, pastiche and ventriloquism all complicate attribution. "
                    "Second, personality dimensions are not written directly into text; they "
                    "require transparent feature selection and explicit weights. Third, small "
                    "corpora, short texts and topic differences create substantial sampling "
                    "uncertainty, yet many demonstrations of personality prediction report only "
                    "point estimates or classification accuracy."
                ),
                Paragraph(
                    "This paper does not attempt to diagnose real individuals or to train another "
                    "opaque predictor. It adopts a more modest object—the “implied author” "
                    "constructed by a corpus—and formalises it as a reproducible, auditable "
                    "descriptive profile. To that end we developed the open-source tool Author "
                    "Persona Lab, which starts from a multi-author corpus and performs "
                    "segmentation, feature extraction, dimension mapping, uncertainty estimation, "
                    "stylistic-distinctiveness testing and paper typesetting."
                ),
                Paragraph("The study addresses three research questions:"),
                BulletList(
                    (
                        "RQ1: Where do the authors stand, relatively, on five a-priori persona "
                        "dimensions in this corpus, and how uncertain are those positions?",
                        "RQ2: How distinguishable are the authors on the underlying linguistic "
                        "features, and which language fragments form distinctive “fingerprints”?",
                        "RQ3: How should these profiles be interpreted, and where do their "
                        "construct-validity and ethical boundaries lie?",
                    )
                ),
                Paragraph(
                    "The contribution is fourfold: (1) an analysis and paper-generation workflow "
                    "that runs offline without third-party dependencies; (2) five explicit scales "
                    "with stated weights, signs and rationales; (3) an integration of confidence "
                    "intervals, rank stability and permutation tests into persona reporting; and "
                    "(4) an executable demonstration corpus with reproducible outputs for "
                    "discussing what textual persona profiles can and cannot claim."
                ),
            ),
        )
    )

    # ---- 2 Related work ----
    sections.append(Section("2 Related Work", ()))
    sections.append(
        Section(
            "2.1 Stylometry and Authorship Attribution",
            (
                Paragraph(
                    "Authorship attribution has a long tradition. Mosteller and Wallace's statistical "
                    "analysis of the Federalist Papers is an early landmark (Mosteller & Wallace, "
                    "1964). Later work developed features such as function-word frequencies, lexical "
                    "richness, sentence length and punctuation, as well as stylistic distances such "
                    "as Delta (Burrows, 2002; Stamatatos, 2009; Koppel et al., 2009). Argamon et al. "
                    "showed systematic links between language features and social variables such as "
                    "age and gender (Argamon et al., 2007). This literature establishes that "
                    "authors differ in statistically detectable ways, but typically requires "
                    "sufficiently long texts and features that are robust across topics."
                ),
            ),
            level=3,
        )
    )
    sections.append(
        Section(
            "2.2 Language Use and Personality Cues",
            (
                Paragraph(
                    "The Big Five model has support across instruments and observers (McCrae & "
                    "Costa, 1987; Goldberg, 1990). Psycholinguistic research then asks how people "
                    "say things, not only what they say: pronoun, emotion, cognitive and "
                    "function-word use is associated with individual differences, social context "
                    "and mental health (Pennebaker & King, 1999; Pennebaker et al., 2003; "
                    "Tausczik & Pennebaker, 2010). On social media, open-vocabulary analysis can "
                    "predict self-reported Big Five traits, but effect sizes are usually modest "
                    "and depend on platform, sample and language (Schwartz et al., 2013; Park et "
                    "al., 2015). Youyou et al. found that computer-based judgments from digital "
                    "footprints can outperform the average judgment of human friends on some "
                    "tasks (Youyou et al., 2015), and Boyd and Pennebaker showed how "
                    "psycholinguistic features can be organised into “psychological signatures” "
                    "for testing authorship (Boyd & Pennebaker, 2015)."
                ),
            ),
            level=3,
        )
    )
    sections.append(
        Section(
            "2.3 Positioning of This Study",
            (
                Paragraph(
                    "This literature justifies textual persona profiling but leaves two practical "
                    "gaps. First, feature selection, dimension weights and uncertainty are often "
                    "buried in code or models, so readers cannot see which linguistic choices "
                    "produce a “profile”. Second, profiles of real authors are easily misread as "
                    "psychological diagnosis, especially in literary texts where narrators, themes "
                    "and genre conventions systematically shape language. This study prioritises "
                    "transparency, auditability and limited claims; it offers an open workflow for "
                    "research drafts, not a psychometrically validated assessment instrument."
                ),
            ),
            level=3,
        )
    )

    # ---- 3 Data and methods ----
    corpus_para = (
        f"The corpus contains {result.total_works} works by {n_authors} authors ({names}), with "
        f"{format_int(result.total_tokens)} analysis units, {format_int(result.total_segments)} "
        f"segments and {format_int(result.total_sentences)} sentences (Table 1). The authors are "
        f"{_en_join([author.name for author in authors])}; the working language of the corpus is "
        f"{language_name}. Table 1 also reports each author's sample size and work years."
    )
    preprocess_para = (
        "Each work is processed independently, so segments never cross work boundaries. Line "
        "endings and whitespace are normalised, web headers/footers and Markdown decoration (when "
        "present) are removed, and punctuation, quotation marks and original wording are retained. "
        "No stop-word removal or part-of-speech tagging is used: Chinese is tokenised into "
        "characters and English into words, keeping internal apostrophes. Sentence boundaries "
        "follow sentence-final punctuation and closing quotes/brackets in Chinese, and "
        "sentence-final punctuation in English while avoiding common abbreviations and initials. "
        f"Each work is split into whole-sentence segments of about {result.segment_size} analysis "
        "units; a short final fragment is merged into the preceding segment when possible. Each "
        "author-level feature is the unweighted mean of that feature across all of the author's "
        "segments."
    )
    pipeline_figure = FigureBlock(
        label="Figure 1",
        caption=(
            "The analysis pipeline: from a multi-author corpus through segmentation, feature "
            "extraction, dimension mapping and uncertainty assessment to paper and data outputs."
        ),
        svg=figures.pipeline,
        filename=FILENAMES["pipeline"],
        alt="Analysis pipeline diagram",
    )
    sections.append(Section("3 Data and Methods", ()))
    sections.append(
        Section(
            "3.1 Corpus and Preprocessing",
            (
                Paragraph(corpus_para),
                Paragraph(preprocess_para),
                _corpus_table(result),
                pipeline_figure,
            ),
            level=3,
        )
    )
    sections.append(
        Section(
            "3.2 Linguistic Features",
            (
                Paragraph(
                    "We compute 28 features per segment in four groups: sentence structure (2), "
                    "lexical diversity (4), punctuation (6) and psycholinguistic lexicons (16). "
                    "Table A1 gives complete definitions. Type–token ratio (TTR), moving-average "
                    "type–token ratio (MATTR), hapax ratio and Yule's K describe lexical richness; "
                    "MATTR uses a 100-character window for Chinese and a 50-word window for English "
                    "to reduce the length dependence of TTR."
                ),
                Paragraph(
                    "Lexicon categories cover first-person singular, first-person plural, "
                    "second-person and third-person pronouns, as well as positive emotion, "
                    "negative emotion, anxiety, anger, cognition, causation, tentativeness, "
                    "certainty, negation, achievement/work, social relations and sensory/nature "
                    "words; lexicon rates are expressed per 1,000 analysis units. The lexicon was "
                    "written for this project and is conceptually inspired by the LIWC tradition, "
                    "but it is not the official LIWC dictionary and was not calibrated against it. "
                    "Categories are mutually exclusive; Chinese is scanned with longest-match-first "
                    "rules and a stop list that blocks some common non-category compounds, while "
                    "English uses whole-word matching. Chinese lexical hits should therefore be "
                    "read as approximations. Limited coverage, polysemy and negation all introduce "
                    "measurement error."
                ),
            ),
            level=3,
        )
    )
    equation = EquationBlock(
        (
            ("z(a, f) = [x̄(a, f) − μ(f)] / σ(f)", "1"),
            ("R(a, d) = Σ w(d, f) × s(d, f) × z(a, f)", "2"),
            ("I(a, d) = 100 × Φ(R(a, d))", "3"),
        )
    )
    sections.append(
        Section(
            "3.3 Dimension Mapping and Relative Indices",
            (
                Paragraph(
                    "Part of the feature set is mapped onto five Big-Five-inspired dimensions. This "
                    "is not a psychometric scale but an operational probe with explicit assumptions. "
                    "Table 2 lists the composition, weights and directions of each dimension."
                ),
                equation,
                Paragraph(
                    "Here x̄(a, f) is author a's mean for feature f; μ(f) and σ(f) are the mean "
                    "and population standard deviation of that feature across the authors of the "
                    "corpus (the current authors are treated as the population); s(d, f) ∈ {+1, −1} "
                    "is the direction; and w(d, f) is the absolute weight, with Σw = 1 within a "
                    "dimension. The dimension score R(a, d) is therefore a weighted sum of "
                    "standardised feature scores. The relative index is I(a, d) = 100 × Φ(R(a, d)), "
                    "where Φ is the standard normal cumulative distribution function; an index of "
                    "50 corresponds to the corpus-average raw tendency. To avoid a second "
                    "standardisation amplifying sampling noise when there are very few authors, we "
                    "do not rescale the dimension score by its between-author standard deviation."
                ),
                Paragraph(
                    "The indices are relative only to this corpus and are not percentiles of a "
                    "general population. The five dimensions are Openness (cognition, aesthetic "
                    "engagement and experience seeking), Conscientiousness (goal orientation and "
                    "self-regulation), Extraversion (social engagement and expressive energy), "
                    "Agreeableness (cooperation, warmth and low hostility) and Emotional Sensitivity "
                    "(the Big Five Neuroticism dimension, relabelled in more neutral terms). The "
                    "Conscientiousness scale in particular is exploratory: links involving sentence "
                    "length and negation are weak, and its weights rest mainly on prior judgement."
                ),
                _rubric_table(),
                Paragraph(
                    "Importantly, the weights in Table 2 are not learned from the data and have not "
                    "been validated against an external criterion in this corpus. Their role is to "
                    "organise interpretable features into a set of checkable, modifiable "
                    "assumptions; changing the weights or dropping a dimension can change the "
                    "profile."
                ),
            ),
            level=3,
        )
    )
    sections.append(
        Section(
            "3.4 Uncertainty and Statistical Tests",
            (
                Paragraph(
                    "To express sampling uncertainty in author-level estimates, we resample each "
                    "author's segments with replacement B = "
                    f"{result.bootstrap_replicates} times. Within each replicate, feature centres, "
                    "scales, rubric weights and signs remain fixed while segment means, dimension "
                    "scores and indices are recomputed; the 2.5th and 97.5th percentiles form a 95% "
                    "interval. This interval reflects segment sampling only; it does not cover "
                    "author sampling, work sampling, topic variation or the choice of scale. We "
                    "also record how often the author ranks first on a dimension in the "
                    "bootstrap—a direct indicator of rank stability."
                ),
                Paragraph(
                    "Overall stylistic distinctiveness is tested with a permutation multivariate "
                    "analysis of variance based on Euclidean distance (PERMANOVA; Anderson, 2001). "
                    f"The distance space is defined by segment-level z-scores on the "
                    f"{len(result.distances.mapped_features)} mapped features; author-between and "
                    "author-within variation yield a pseudo-F and R², and shuffling author labels "
                    f"across segments {result.permutations} times gives an approximate p-value. The "
                    "test treats segments from the same work as exchangeable and ignores work-level "
                    "clustering, so its p-value is exploratory. Pairwise profile distances are "
                    "defined both as Euclidean distances between mapped-feature z-vectors and as "
                    "Euclidean distances between the five-dimensional index vectors; the former "
                    "retains feature-level detail and the latter describes overall profile "
                    "separation."
                ),
                Paragraph(
                    "Distinctive language fragments follow the weighted log-odds method of Monroe "
                    "et al. (2008). Chinese uses character bigrams from contiguous Chinese text and "
                    "English uses word unigrams; each fragment receives a z-score under a symmetric "
                    "Dirichlet prior (α = 0.5), and only fragments with an author count of at least "
                    f"{result.ngram_min_count} are retained. The measure is a descriptive ranking, "
                    "not a significance test. No correction for multiple comparisons is applied; "
                    "all inference is exploratory."
                ),
            ),
            level=3,
        )
    )
    sections.append(
        Section(
            "3.5 Reproducibility",
            (
                Paragraph(
                    f"The analysis was performed with Author Persona Lab v{result.version}, random "
                    f"seed {result.seed}, target segment length {result.segment_size}, "
                    f"{result.bootstrap_replicates} bootstrap replicates and {result.permutations} "
                    f"permutations. The corpus fingerprint (SHA-256) at the time of generation is "
                    f"`{result.corpus_fingerprint}`. With the same corpus and parameters, results "
                    "and figures should reproduce exactly apart from the generation date. Outputs "
                    "include the Markdown and self-contained HTML papers, three SVG figures, "
                    "author- and segment-level CSV data, a complete JSON result and a BibTeX "
                    "library; Appendix C lists the files."
                ),
            ),
            level=3,
        )
    )

    # ---- 4 Results ----
    sections.append(Section("4 Results", ()))
    sections.append(
        Section(
            "4.1 Corpus Overview and Representative Features",
            (
                Paragraph(_feature_overview_paragraph(result)),
                _feature_table(result),
            ),
            level=3,
        )
    )
    profile_blocks: list[Paragraph | FigureBlock | TableBlock] = [
        Paragraph(
            "Figure 2 displays the five-dimensional profiles as a radar chart, Table 4 reports all "
            "point estimates, 95% intervals and rank stability, and Figure 3 draws the intervals as "
            "horizontal error bars. In the author-by-author reports below, z denotes a feature's "
            "standardised score relative to the corpus authors (positive above the corpus mean, "
            "negative below it)."
        ),
        Paragraph(
            _leader_sentence(result)
            + " Recall that this means “relatively first within this corpus”, not high or low in a "
            "general population."
        ),
        FigureBlock(
            label="Figure 2",
            caption=(
                "Five-dimensional textual persona radar chart. Axes show within-corpus relative "
                "indices (0–100), with 50 corresponding to the corpus mean; 95% intervals for the "
                "point estimates appear in Table 4."
            ),
            svg=figures.radar,
            filename=FILENAMES["radar"],
            alt="Five-dimensional textual persona radar chart",
        ),
        _dimension_table(result),
    ]
    for author in authors:
        profile_blocks.append(Paragraph(_portrait_paragraph(result, author)))
    profile_blocks.extend(
        [
            FigureBlock(
                label="Figure 3",
                caption=(
                    "Dimension indices with 95% confidence intervals. Dots are point estimates; "
                    "horizontal segments are segment-bootstrap intervals "
                    f"(B = {result.bootstrap_replicates})."
                ),
                svg=figures.forest,
                filename=FILENAMES["forest"],
                alt="Dimension indices with confidence intervals",
            ),
            Paragraph(_uncertainty_paragraph(result)),
        ]
    )
    sections.append(Section("4.2 Textual Persona Profiles", tuple(profile_blocks), level=3))
    distance_blocks: list[Paragraph | TableBlock] = [
        Paragraph(_distance_paragraph(result)),
        _distance_table(result),
        Paragraph(_permanova_paragraph(result)),
    ]
    sections.append(
        Section("4.3 Profile Distances and Stylistic Distinctiveness", tuple(distance_blocks), level=3)
    )
    ngram_blocks: list[Paragraph | TableBlock] = []
    narrative = _ngram_narrative(result)
    if ngram_table is not None:
        ngram_blocks.append(
            Paragraph(
                "Table 6 lists each author's most distinctive language fragments (up to six, "
                "ordered by weighted log-odds z)."
            )
        )
        ngram_blocks.append(ngram_table)
        if narrative:
            ngram_blocks.append(Paragraph(narrative))
    else:
        ngram_blocks.append(
            Paragraph(
                "At the current frequency threshold and corpus size, no fragment met the minimum "
                "author-count requirement for the distinctiveness list. This does not imply that "
                "the authors have no stylistic differences; it indicates insufficient power for "
                "single-fragment statistics."
            )
        )
    sections.append(Section("4.4 Distinctive Language Fragments", tuple(ngram_blocks), level=3))

    # ---- 5 Discussion ----
    leader_sentence = _leader_sentence(result).rstrip(".")
    discussion_blocks: list[Paragraph] = [
        Paragraph(
            "The results show that the five scales are not independent personality axes but "
            "overlapping configurations of lexical choices. "
            + (leader_sentence + ". " if leader_sentence else "")
            + "For example, positive-emotion words, social/relational words and first-person "
            "plurals appear in both the Extraversion and Agreeableness scales, and negation enters "
            "both Conscientiousness and Agreeableness with a negative sign. The five indices are "
            "better read as five groups of “linguistic probes”; interpretation must return to the "
            "features rather than stop at the labels."
        )
    ]
    for author in authors:
        top = _top_dimension(result, author.author_id)
        dimension = DIMENSION_BY_KEY[top.dimension_key]
        top_items = score_contributions(result, top, "en")[:2]
        features_text = _en_join(
            [f"{label} (z = {_fmt_z(z)})" for label, _contribution, z in top_items]
        )
        discussion_blocks.append(
            Paragraph(
                f"For {author.name}, for instance, the relatively strongest cue is "
                f"{dimension.en_name}, with the largest scale contributions from {features_text}. "
                f"{dimension.en_high_note}"
            )
        )
    discussion_blocks.append(
        Paragraph(
            "At least four alternative explanations compete with an “author effect”. The first is "
            "topic: memoir, landscape, family and illness systematically change the rates of "
            "cognitive, sensory, social and negative-emotion words. The second is genre and "
            "narrative perspective: dialogue, quotation, letters, monologue and autobiographical "
            "retrospection bring different voices into the counts. The third is period and "
            "publication: orthographic habits, punctuation conventions and editorial intervention "
            "differ across decades. The fourth is sampling: each author contributes only a few "
            "works here; a different selection could change both features and profiles. The "
            "present data cannot decide among these explanations. A stronger design would sample "
            "within authors across topics, genres and periods."
        )
    )
    sections.append(Section("5 Discussion", ()))
    sections.append(
        Section("5.1 Comparing Profiles and Alternative Explanations", tuple(discussion_blocks), level=3)
    )
    sections.append(
        Section(
            "5.2 “The Style Is the Man”? Construct Validity and Ethics",
            (
                Paragraph(
                    "The intuition that style reveals the person contains two distinct claims: "
                    "first, that textual style carries information about authorial identity—which "
                    "stylometry can support; second, that style can directly read off the author's "
                    "real personality—which requires additional construct-validity evidence. This "
                    "study addresses the first claim and remains sceptical about the second."
                ),
                Paragraph(
                    "First, the text comes from an implied author rather than the historical "
                    "person; the “I” of a narrative may be a character, a narrator or a rhetorical "
                    "stance. Second, the scale weights are a-priori and have not been calibrated "
                    "against self-reports, informant ratings or behaviour. Third, associations "
                    "between language and personality in prior work are usually modest and depend "
                    "on language, platform, genre and sample (Pennebaker & King, 1999; Schwartz et "
                    "al., 2013; Park et al., 2015). Finally, predictive accuracy from digital "
                    "footprints does not transfer automatically to literary essays. Bootstrap "
                    "intervals and top-1 frequencies also show that many orderings are unstable "
                    "under segment sampling. Treating profile labels as claims about individuals "
                    "is neither scientifically nor ethically warranted."
                ),
                Paragraph(
                    "A more constructive use is to treat a profile as a set of “testable reading "
                    "hypotheses”: it indicates which linguistic choices deserve a closer look and "
                    "which themes, perspectives and rhetorical strategies might have produced them. "
                    "The value of a profile lies not in labelling an author but in helping "
                    "researchers ask more precise, falsifiable questions."
                ),
            ),
            level=3,
        )
    )
    sections.append(
        Section(
            "5.3 Implications for Reproducible Practice",
            (
                Paragraph(
                    "A reproducible persona workflow should disclose lexicon categories and "
                    "coverage, feature definitions, weights and directions, segmentation, "
                    "standardisation, random seeds and uncertainty estimates. The contribution of "
                    "this paper is not a new “predictor” but a demonstration of how to keep those "
                    "decisions open to scrutiny."
                ),
                Paragraph(
                    "We recommend that comparable reports include at least four things: (1) "
                    "intervals or rank stability alongside point estimates; (2) a distinctiveness "
                    "test together with its non-independence caveats; (3) alternative explanations "
                    "involving topic, genre and narrative perspective; and (4) an explicit "
                    "statement that the object of the profile is the implied author. For teaching "
                    "and early-stage research, such a workflow can be a low-threshold, modifiable "
                    "starting point; for formal publication, larger corpora, pre-registration and "
                    "external validation remain necessary."
                ),
            ),
            level=3,
        )
    )

    # ---- 6 Limitations ----
    limitation_bullets = (
        "Corpus size and composition: the number of authors, works and segments is limited. "
        "Relative indices standardise against the current corpus, so adding or removing an author "
        "changes every index. Indices from different corpora are not comparable.",
        "Confounding of genre, topic and period: subject matter, narrative mode and publication "
        "date systematically affect word frequencies; author effects cannot be separated from "
        "work effects in this design.",
        "Measurement error: the lexicons are hand-curated and suffer from limited coverage, "
        "polysemy, negation and irony. Chinese is analysed at the character level without word "
        "segmentation, adding further approximation.",
        "Scale validity: the weights and signs of the five dimensions are a-priori and have not "
        "been calibrated on this corpus or an external criterion; the dimensions share features "
        "and are not orthogonal.",
        "Scope of uncertainty: the bootstrap resamples segments only and fixes feature centres, "
        "scales and the rubric. It does not capture work/topic clustering, author sampling or "
        "scale choice; intervals should therefore be read as a lower bound on uncertainty at the "
        "segment level.",
        "Inferential tests: PERMANOVA treats segments from the same work as independent, which "
        "makes p-values optimistic; no multiple-comparison correction or confidence intervals for "
        "effect sizes are reported.",
        "Language fragments: n-gram statistics are descriptive and sensitive to edition, "
        "transcription, punctuation and orthography; they cannot by themselves justify authorship "
        "or personality claims.",
    )
    sections.append(Section("6 Limitations", ()))
    sections.append(
        Section(
            "6.1 Methodological Limitations",
            (BulletList(limitation_bullets),),
            level=3,
        )
    )
    sections.append(
        Section(
            "6.2 Ethical Boundaries",
            (
                Paragraph(
                    "Textual persona profiles must not be used for psychological diagnosis, "
                    "hiring, insurance, credit, educational tracking, surveillance or other "
                    "automated decisions about individuals, nor to infer an author's mental "
                    "state, moral character or political views. Research on living authors or "
                    "private texts requires attention to copyright, data protection and informed "
                    "consent. The demonstration corpus bundled with this project consists of "
                    "public-domain texts, but users are responsible for establishing the rights "
                    "and permissions of any corpus they add."
                ),
                Paragraph(
                    "Even when data are public, attributing statistical patterns to a real person "
                    "can stigmatise and can create an illusion of “algorithmic mind-reading”. We "
                    "argue that profiles should always be labelled as corpus-internal, uncertain "
                    "descriptions of an implied author, and that this qualification should remain "
                    "in any outward report."
                ),
            ),
            level=3,
        )
    )

    # ---- 7 Conclusion ----
    sections.append(
        Section(
            "7 Conclusion",
            (
                Paragraph(
                    "This paper has shown how a multi-author corpus can be turned into a "
                    "reproducible research draft about textual persona profiles. The workflow "
                    "combines transparent linguistic features with a-priori scales and constrains "
                    "interpretation through confidence intervals, rank stability, permutation tests "
                    "and distinctive fragments."
                ),
                Paragraph(
                    "The results provide readable author contrasts and also expose the limits of "
                    "textual persona profiling: the clarity of point estimates can mask segment "
                    "sampling, topic and genre uncertainty, and a profile should be read as the "
                    "linguistic stance of an implied author rather than as a diagnosis of a real "
                    "person."
                ),
                Paragraph(
                    "Future work could include more authors and works across genres, multilevel "
                    "models that separate author, work and segment variance, calibration of "
                    "feature weights against self- or informant ratings, pre-registered analysis "
                    "plans, and an optional generative narrator with citation constraints and "
                    "human review."
                ),
                Paragraph(
                    "Code, the demonstration corpus and outputs are released under open licences; "
                    "reproduction, criticism and extension are welcome."
                ),
            ),
        )
    )

    # ---- Appendices ----
    sections.append(
        Section(
            "Appendix A Feature Dictionary",
            (
                Paragraph(
                    "Table A1 lists all linguistic features and their operational definitions in "
                    "this version."
                ),
                _feature_dictionary_table(),
            ),
        )
    )
    provenance_text = result.provenance or (
        "The corpus was supplied by the user; the manifest contains no further provenance note. "
        "Users are responsible for establishing the copyright status, acquisition method and "
        "personal-data compliance of their texts."
    )
    sections.append(
        Section(
            "Appendix B Data Provenance, Licensing, and Ethics",
            (
                Paragraph(provenance_text),
                Paragraph(
                    "The code, lexicons and templates of this project are released under the MIT "
                    "License; the rights status of a corpus remains a property of its texts and is "
                    "not changed by this project's licence. The analysis concerns only the "
                    "linguistic features of published texts and uses no personal data, interviews "
                    "or private material. Formal research should use authoritative editions and "
                    "record the edition, pages and acquisition method."
                ),
            ),
        )
    )
    output_files = BulletList(
        (
            "Papers: paper.md, paper.html and, optionally, paper.pdf;",
            "Figures: figures/fig1_pipeline.svg, fig2_radar.svg, fig3_dimension_ci.svg;",
            "Data: data/author_summary.csv, features_by_author.csv, feature_zscores.csv, "
            "segments.csv, dimension_scores.csv, distinctive_ngrams.csv, profile_distances.csv, "
            "results.json;",
            "Bibliography: references.bib.",
        )
    )
    sections.append(
        Section(
            "Appendix C Reproduction Details and Output Files",
            (
                Paragraph(
                    f"Software version: Author Persona Lab v{result.version}. Random seed: "
                    f"{result.seed}; target segment length: {result.segment_size}; bootstrap "
                    f"replicates: {result.bootstrap_replicates}; permutations: "
                    f"{result.permutations}; minimum fragment count: {result.ngram_min_count}; "
                    f"corpus fingerprint: `{result.corpus_fingerprint}`."
                ),
                Paragraph("Reproduction command (replace angle brackets with local paths):"),
                Paragraph(
                    f"`persona-paper analyze --corpus <corpus> --out <out> --seed {result.seed} "
                    f"--segment-size {result.segment_size} --bootstrap {result.bootstrap_replicates} "
                    f"--permutations {result.permutations}`",
                    no_indent=True,
                ),
                Paragraph("Default output files:"),
                output_files,
            ),
        )
    )

    references = sorted_references()
    return Document(
        lang=LANG,
        title=final_title,
        subtitle=final_subtitle,
        paper_authors=final_authors,
        date=date,
        kicker=DEFAULT_KICKERS[LANG],
        abstract=_abstract_paragraphs(result),
        keywords=KEYWORDS[LANG],
        boundary_title="Scope and boundaries",
        boundary_note=BOUNDARY_NOTE,
        stats=stats,
        sections=tuple(sections),
        references=references,
        footer_note=footer_note,
        version=result.version,
        generated_at=result.generated_at,
        corpus_fingerprint=result.corpus_fingerprint,
        abstract_title="Abstract",
        keywords_label="Keywords",
        authors_label="Author",
        date_label="Date",
        references_title="References",
    )
