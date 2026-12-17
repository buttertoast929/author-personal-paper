"""Chinese paper builder: turns an AnalysisResult into a Document."""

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
    feature_label,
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

LANG = "zh"

BOUNDARY_NOTE = (
    "本文分析的不是真实作者本人，而是语料所建构的“隐含作者”。五个维度是受大五人格启发、"
    "由本项目预先设定的探索性量尺，权重未在本语料上校准；所有指数仅在本语料作者之间具有"
    "相对意义。结果不得用于心理诊断、招聘、保险、教育分流、监控或其他对个人的自动化决策，"
    "也不应被当作对作者真实人格、精神状态或道德品质的断言。"
)


# ---------------------------------------------------------------------------
# Language helpers
# ---------------------------------------------------------------------------

def _zh_join(items: list[str] | tuple[str, ...]) -> str:
    values = [item for item in items if item]
    if not values:
        return ""
    if len(values) == 1:
        return values[0]
    if len(values) == 2:
        return f"{values[0]}与{values[1]}"
    return "、".join(values[:-1]) + "与" + values[-1]


def _authors_inline(names: list[str], limit: int = 5) -> str:
    if len(names) <= limit:
        return _zh_join(names)
    return _zh_join(names[:limit]) + "等"


def _p_text(p_value: float) -> str:
    if p_value < 0.001:
        return "p < 0.001"
    return f"p = {p_value:.3f}"


def _p_text_paren(p_value: float) -> str:
    if p_value < 0.001:
        return "p < 0.001"
    return f"p = {p_value:.3f}"


def _fmt_z(value: float) -> str:
    return fmt(value, 2).replace("-", "−")


def _pct(value: float, digits: int = 0) -> str:
    return format_percent(value, digits)


def _unit_word(result: AnalysisResult) -> str:
    return "字" if result.language == "zh" else "词"


def _language_name(result: AnalysisResult) -> str:
    return {"zh": "中文", "en": "英文"}.get(result.language, result.language)


def _works_cell(author: AuthorProfile) -> str:
    parts = []
    for work in author.works:
        if work.year:
            parts.append(f"《{work.title}》（{work.year}）")
        else:
            parts.append(f"《{work.title}》")
    return "、".join(parts)


def _extreme_phrase(names: list[str], value_text: str) -> str:
    if len(names) == 1:
        return f"{names[0]}（{value_text}）"
    return "、".join(names) + f"（并列，{value_text}）"


def _leader_sentence(result: AnalysisResult) -> str:
    by_author: dict[str, list[str]] = {author.author_id: [] for author in result.authors}
    for dimension in DIMENSIONS:
        scores = result.scores_for_dimension(dimension.key)
        top = min(item.rank for item in scores)
        for score in scores:
            if score.rank == top:
                by_author[score.author_id].append(dimension.zh_name)
    clauses = []
    for author in result.authors:
        dims = by_author.get(author.author_id, [])
        if dims:
            clauses.append(f"{author.name}在{_zh_join(dims)}上居首")
    return "；".join(clauses) + "。" if clauses else ""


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
            "合计",
            "—",
            str(result.total_works),
            format_int(result.total_tokens),
            format_int(result.total_segments),
            format_int(result.total_sentences),
        )
    )
    return _table(
        "表 1",
        "语料构成与作者样本规模",
        ("作者", "作品（年份）", "作品数", "分析单位", "段落", "句子"),
        rows,
        note=(
            "分析单位在中文为汉字、英文为词；各列统计均基于去除页眉页脚与 Markdown 装饰后的正文。"
            "作品列中的年份取自语料元数据，缺省时不显示。"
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
                f"{feature_label(component.feature, 'zh')} {component.weight:.2f}（{sign}）"
            )
        rows.append((dimension.zh_name, "；".join(parts), dimension.zh_description))
    return _table(
        "表 2",
        "五个维度的先验构成、权重与方向",
        ("维度", "构成（绝对权重；方向）", "量尺说明"),
        rows,
        note=(
            "同一维度内绝对权重之和为 1；“−”表示该特征按反向计分。权重和方向由研究者预先设定，"
            "并非在本语料上估计或验证得到。"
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
    headers = ("作者",) + tuple(
        FEATURE_BY_KEY[key].zh_label for key in feature_keys
    )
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
        "表 3",
        "八项代表性语言特征的作者均值",
        headers,
        rows,
        note=(
            "平均句长的单位为分析单位（中文为字，英文为词）；MATTR 为比例；其余六项为每 1,000 个"
            "分析单位的词频（正文简写为“/千”）。"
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
                    score.dimension_name_zh,
                    fmt(score.score, 1),
                    format_ci(score.ci_low, score.ci_high, 1),
                    f"{score.rank}/{n_authors}",
                    _pct(score.top1_frequency, 0),
                )
            )
    return _table(
        "表 4",
        "各作者的五维相对指数、95% 置信区间与排序稳定性",
        ("作者", "维度", "相对指数", "95% CI", "语料内排序", "第一位频率"),
        rows,
        note=(
            f"相对指数 = 100 × Φ(维度分)，50 对应语料内作者的平均原始倾向。95% CI 来自固定特征"
            f"中心、尺度与量尺参数下的段落 Bootstrap（B = {result.bootstrap_replicates}）。"
            "“第一位频率”是在重采样样本中该作者在该维度上排名第一的比例。"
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
        "表 5",
        "作者两两之间的语言特征距离与人格画像距离",
        ("作者对", "语言特征距离", "人格画像距离"),
        rows,
        note=(
            f"语言特征距离是 {len(result.distances.mapped_features)} 个映射特征 z 分数的欧氏距离；"
            "人格画像距离是五维相对指数的欧氏距离。数值越小表示越接近；两组距离量纲不同，"
            "不应直接比较大小。"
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
    unit = "连续汉字的字二元组" if result.language == "zh" else "词"
    return _table(
        "表 6",
        "各作者区分度最高的语言片段（最多前 6 个）",
        ("作者", "排名", "特征片段", "作者频次", "其他作者频次", "加权对数优势 z"),
        rows,
        note=(
            f"中文取{unit}，英文取词；按 Monroe 等（2008）的加权对数优势比方法计算，"
            f"使用对称 Dirichlet 先验（α = 0.5），仅保留作者频次不低于 {result.ngram_min_count} "
            "的候选。该指标为描述性排序，不作显著性推断。"
        ),
        align=("left", "right", "left", "right", "right", "right"),
    )


def _feature_dictionary_table() -> TableBlock:
    rows: list[tuple[str, ...]] = []
    for spec in FEATURE_SPECS:
        group_label = GROUP_LABELS[spec.group][0]
        rows.append(
            (
                f"{spec.zh_label}（{spec.key}）",
                group_label,
                spec.zh_desc,
            )
        )
    return _table(
        "表 A1",
        "完整语言特征词典",
        ("特征（代码）", "所属组", "定义"),
        rows,
        note=(
            "词典为项目自建，概念上受 LIWC 等心理语言学工具启发，但不使用其官方词典，也未在其上"
            "校准；中文匹配未分词，应视为近似计数。"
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
            f"{author.name}的{top.dimension_name_zh}（{fmt(top.score)}，95% CI "
            f"{format_ci(top.ci_low, top.ci_high)}）"
        )
    if len(result.authors) > 5:
        top_text = "；".join(top_fragments) + " 等"
    else:
        top_text = "；".join(top_fragments)

    permanova_text = (
        f"段落级置换多元方差分析显示，作者身份解释了映射特征变异的 "
        f"{result.permanova.r2 * 100:.1f}%（R² = {result.permanova.r2:.3f}，"
        f"{_p_text(result.permanova.p_value)}）。"
    )
    first = (
        "本文提出一个可复现的文本人格画像分析流程：将多作者语料切分为段落，提取结构、词汇与"
        "心理语言特征，并按明示权重映射到五个受大五人格启发的维度。"
        f"语料包含 {result.total_authors} 位作者（{names}）的 {result.total_works} 篇作品，"
        f"共 {format_int(result.total_tokens)} 个分析单位、{format_int(result.total_segments)} 个段落。"
    )
    second = (
        f"按本研究的先验量尺，各作者画像内部相对最强的维度分别为：{top_text}。"
        f"{permanova_text}"
    )
    covering, total_cells = interval_coverage(result)
    third = (
        f"相对指数的 95% 区间由段落重采样得到；在全部 {total_cells} 个作者—维度组合中，"
        f"有 {covering} 个区间覆盖 50。上述画像只在当前语料内具有相对意义；"
        "它们描述的是文本所建构的隐含作者，不是对真实作者人格的心理诊断。"
    )
    return first, second, third


def _feature_overview_paragraph(result: AnalysisResult) -> str:
    unit = _unit_word(result)

    def rate_phrase(feature_key: str) -> str:
        labels = FEATURE_BY_KEY[feature_key].zh_label
        high_names, high_value = feature_extreme(result, feature_key, highest=True)
        low_names, low_value = feature_extreme(result, feature_key, highest=False)
        return (
            f"{labels}频率最高的是{_extreme_phrase(high_names, f'{fmt(high_value)}/千')}，"
            f"最低的是{_extreme_phrase(low_names, f'{fmt(low_value)}/千')}"
        )

    high_mattr, high_mattr_value = feature_extreme(result, "mattr", highest=True)
    low_mattr, low_mattr_value = feature_extreme(result, "mattr", highest=False)
    high_sent, high_sent_value = feature_extreme(result, "sentence_len_mean", highest=True)
    low_sent, low_sent_value = feature_extreme(result, "sentence_len_mean", highest=False)
    phrases = [
        (
            f"表 3 汇总了八项代表性特征。词汇多样性方面，移动平均类符形符比（MATTR）最高的是"
            f"{_extreme_phrase(high_mattr, fmt(high_mattr_value, 3))}，最低的是"
            f"{_extreme_phrase(low_mattr, fmt(low_mattr_value, 3))}；平均句长最长的是"
            f"{_extreme_phrase(high_sent, f'{fmt(high_sent_value)} {unit}')}，最短的是"
            f"{_extreme_phrase(low_sent, f'{fmt(low_sent_value)} {unit}')}。"
        ),
        "代词方面，" + rate_phrase("pronoun_i") + "。",
        "心理语言词方面，"
        + rate_phrase("cognitive")
        + "；"
        + rate_phrase("sensory")
        + "；"
        + rate_phrase("positive_emotion")
        + "；"
        + rate_phrase("negative_emotion")
        + "；"
        + rate_phrase("social")
        + "。",
        "这些对比只说明文本层面的语言选择不同，尚不足以直接证明人格差异；它们将在下一节被组织"
        "进五维量尺，并在第 5 节接受替代解释的检验。",
    ]
    return "".join(phrases)


def _portrait_paragraph(result: AnalysisResult, author: AuthorProfile) -> str:
    ranked = result.author_ranked_scores(author.author_id)
    top, second, bottom = ranked[0], ranked[1], ranked[-1]
    n_authors = len(result.authors)
    top_items = score_contributions(result, top, "zh")[:2]
    bottom_items_all = score_contributions(result, bottom, "zh")
    bottom_items = list(reversed(bottom_items_all))[:2]

    def contribution_phrase(items: list[tuple[str, float, float]]) -> str:
        return _zh_join(
            [f"{label}（z = {_fmt_z(z)}）" for label, _contribution, z in items]
        )

    top_ci = format_ci(top.ci_low, top.ci_high)
    bottom_ci = format_ci(bottom.ci_low, bottom.ci_high)
    return (
        f"**{author.name}**。其五维画像中相对最强的是{top.dimension_name_zh}"
        f"（指数 {fmt(top.score)}，95% CI {top_ci}；语料内排第 {top.rank}/{n_authors}，"
        f"Bootstrap 第一位频率 {_pct(top.top1_frequency)}），其次是{second.dimension_name_zh}"
        f"（指数 {fmt(second.score)}）。相对最弱的是{bottom.dimension_name_zh}"
        f"（指数 {fmt(bottom.score)}，95% CI {bottom_ci}；语料内排第 {bottom.rank}/{n_authors}）。"
        f"从量尺构成看，{top.dimension_name_zh}中贡献最大的两个分量是"
        f"{contribution_phrase(top_items)}；{bottom.dimension_name_zh}中贡献最小的两个分量是"
        f"{contribution_phrase(bottom_items)}。"
    )


def _uncertainty_paragraph(result: AnalysisResult) -> tuple[str, object]:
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
    text = (
        f"在全部 {total} 个作者—维度组合中，有 {covering} 个的 95% 区间覆盖 50；"
        f"最宽的区间属于{widest_author.name}的{widest_score.dimension_name_zh}"
        f"（{format_ci(widest_score.ci_low, widest_score.ci_high)}，宽度 {fmt(width)}）。"
        f"Bootstrap 第一位频率最高的是{most_stable_author.name}的"
        f"{most_stable.dimension_name_zh}（{_pct(most_stable.top1_frequency)}）。"
        "这些数字表明，点估计给出了可读的相对排序，但区间宽度与排序稳定性提醒我们："
        "不能把排序当作确定无疑的事实，更不能把它直接翻译成对真实人格的判断。"
    )
    return text, (total, covering, widest_score, width)


def _distance_paragraph(result: AnalysisResult) -> str:
    n_authors = len(result.authors)
    feature_pairs = distance_pairs(result, "feature")
    dimension_pairs = distance_pairs(result, "dimension")
    if n_authors == 2:
        fd = feature_pairs[0][0]
        dd = dimension_pairs[0][0]
        return (
            "语料只有两位作者，因此只存在一对作者距离："
            f"语言特征距离为 {fmt(fd, 2)}，人格画像距离为 {fmt(dd, 1)}。"
            "在这种情况下，相对指数在两位作者之间必然呈现镜像；距离数值只作描述，"
            "不支持关于“相似性结构”的进一步推断。"
        )
    close_f = feature_pairs[0]
    far_f = feature_pairs[-1]
    close_d = dimension_pairs[0]
    far_d = dimension_pairs[-1]
    return (
        f"按 {len(result.distances.mapped_features)} 个映射特征的标准化距离，最接近的作者对是"
        f"{close_f[1]}–{close_f[2]}（{fmt(close_f[0], 2)}），最远的是"
        f"{far_f[1]}–{far_f[2]}（{fmt(far_f[0], 2)}）；按五维相对指数的距离，最接近的是"
        f"{close_d[1]}–{close_d[2]}（{fmt(close_d[0], 1)}），最远的是"
        f"{far_d[1]}–{far_d[2]}（{fmt(far_d[0], 1)}）。两组距离的排序并不必然一致："
        "前者保留更多特征细节，后者只保留五个维度上的位置。"
    )


def _permanova_paragraph(result: AnalysisResult) -> str:
    perm = result.permanova
    p_text = _p_text(perm.p_value)
    if perm.pseudo_f is None:
        stats_text = (
            f"段落级 PERMANOVA 的组内变异接近零，无法计算稳定的伪 F 统计量"
            f"（R² = {perm.r2:.3f}，{p_text}）"
        )
    else:
        stats_text = (
            f"段落级 PERMANOVA 显示，作者身份对映射特征变异的解释率为 "
            f"R² = {perm.r2:.3f}，伪 F = {perm.pseudo_f:.2f}，{p_text}"
        )
    if perm.p_value > 0.05:
        interpretation = "在 0.05 水平下未拒绝“作者之间无差异”的零假设，作者标签对特征空间的区分有限。"
    elif perm.r2 < 0.10:
        interpretation = (
            "这说明作者间差异可以被检测到，但作者标签只解释了一小部分段落级变异；"
            "大部分变异发生在作者内部，即作品、主题与段落层面。"
        )
    elif perm.r2 < 0.30:
        interpretation = (
            "作者间差异解释了段落级变异的相当一部分，但作者内变异仍然明显。"
        )
    else:
        interpretation = "作者间差异是段落级语言变异的主要来源。"
    return (
        f"{stats_text}。{interpretation}"
        "需要注意，该检验把同一作品的多个段落视为可交换观测，忽略了作品层面的聚类，"
        "因此 p 值应被理解为偏乐观的探索性证据，而不是对真实作者总体差异的严格推断。"
    )


def _ngram_narrative(result: AnalysisResult) -> str | None:
    grouped = ngrams_by_author(result)
    used = {author_id: findings for author_id, findings in grouped.items() if findings}
    if not used:
        return None
    clauses = []
    for author in result.authors:
        findings = grouped.get(author.author_id, [])[:3]
        if not findings:
            continue
        fragments = "、".join(f"“{finding.ngram}”" for finding in findings)
        clauses.append(f"{author.name}的区分性片段包括{fragments}")
    if not clauses:
        return None
    return (
        "；".join(clauses)
        + "。这些片段同时包含内容词、虚词搭配与用字习惯：例如，有的片段直接指向主题，"
        "有的则只是高频语法组合。它们支持“作者在语言选择上可区分”的描述性结论，"
        "但单一片段并不构成人格证据。"
    )


# ---------------------------------------------------------------------------
# Document assembly
# ---------------------------------------------------------------------------

def build_zh_document(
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
        ("作者", str(result.total_authors)),
        ("作品", str(result.total_works)),
        ("分析单位", format_int(result.total_tokens)),
        ("段落", format_int(result.total_segments)),
        ("维度", str(len(DIMENSIONS))),
    )

    footer_note = (
        f"本文件由 Author Persona Lab v{result.version} 自动生成，生成时间为 "
        f"{result.generated_at}；语料指纹为 `{result.corpus_fingerprint}`。"
        "自动生成的文字、表格与图表均需经人类研究者核查方法、数据与解释后，方可用于正式发表或决策。"
    )

    sections: list[Section] = []

    # ---- 1 Introduction ----
    intro_blocks = [
        Paragraph(
            "“文如其人”是一种古老的直觉：人们倾向于从文字中辨认作者的气质、经验与精神世界。"
            "现代文体计量学（stylometry）为这一直觉提供了可检验的形式：词频、功能词、句法与标点"
            "等微观选择并非无关紧要的噪声，而是相对稳定的个体差异"
            "（Mosteller & Wallace, 1964；Pennebaker & King, 1999；Stamatatos, 2009）。"
        ),
        Paragraph(
            "计算语言学与心理语言学进一步把语言特征与社会心理变量联系起来。基于社交媒体文本的"
            "研究表明，词汇选择能够以有限但可重复的精度预测自我报告的人格特质"
            "（Kosinski et al., 2013；Park et al., 2015；Schwartz et al., 2013），"
            "而 LIWC 等词典工具则让情绪、认知、社交与代词语气等类别可操作化"
            "（Tausczik & Pennebaker, 2010；Boyd et al., 2022）。"
        ),
        Paragraph(
            "然而，从“语言与人格统计相关”到“为一篇作品生成作者人格画像论文”，中间隔着几个"
            "不能省略的问题。第一，文本中的说话者不等于作者本人，小说、对话、仿作与代言体写作"
            "尤其如此。第二，人格维度并非直接写在文本里，需要透明的特征选择与权重假设。第三，"
            "小语料、短文本与主题差异会带来可观的抽样不确定性，而许多人格预测展示倾向于只报告"
            "点估计或分类准确率。"
        ),
        Paragraph(
            "本文不试图诊断真实个人，也不训练新的黑箱预测器。我们采用一个更克制的对象——文本所"
            "建构的“隐含作者”（implied author）——并把它形式化为一个可复现、可审计的描述性画像。"
            "为此，我们开发了开源工具 Author Persona Lab，它从多作者语料出发，完成分段、特征"
            "提取、维度映射、不确定性估计、文体区分度检验与论文排版。"
        ),
        Paragraph("本文关注三个研究问题："),
        BulletList(
            (
                "RQ1：在本语料中，各作者在五个先验人格维度上的相对位置如何，其不确定性有多大？",
                "RQ2：作者之间的语言特征差异有多强，哪些语言片段构成区分性的“指纹”？",
                "RQ3：这些画像应当如何解释，其构念效度与伦理边界在哪里？",
            )
        ),
        Paragraph(
            "本文的贡献主要有四点：（1）一个不依赖第三方库、可离线运行的分析与论文生成流程；"
            "（2）一套明示权重、方向与理论依据的五维量尺；（3）把置信区间、排序稳定性与置换检验"
            "纳入画像报告；（4）一个可执行的演示语料与可复现输出，用以讨论“文本人格画像”能说与"
            "不能说什么。"
        ),
    ]
    sections.append(Section("1 引言", tuple(intro_blocks)))

    # ---- 2 Related work ----
    # Build the related-work content as flat subsections for simplicity.
    sections.append(Section("2 相关工作", ()))
    sections.append(
        Section(
            "2.1 文体计量与作者归属",
            (
                Paragraph(
                    "作者归属研究有悠久的传统。Mosteller 与 Wallace 对《联邦党人文集》的统计分析"
                    "是早期里程碑（Mosteller & Wallace, 1964）。此后，研究者发展了函数词频率、"
                    "词汇丰富度、句长与标点等特征，以及 Delta 等风格距离度量"
                    "（Burrows, 2002；Stamatatos, 2009；Koppel et al., 2009）。Argamon 等则展示了"
                    "语言特征与年龄、性别等社会变量的系统联系（Argamon et al., 2007）。这些工作"
                    "说明，作者之间确实存在统计上可检测的风格差异，但通常需要足够长的文本和跨主题"
                    "的稳健特征。"
                ),
            ),
            level=3,
        )
    )
    sections.append(
        Section(
            "2.2 语言使用与人格线索",
            (
                Paragraph(
                    "大五人格模型本身有跨工具、跨观察者的证据支持（McCrae & Costa, 1987；"
                    "Goldberg, 1990）。心理语言学研究进一步关注“人们如何说”，而不仅仅是"
                    "“说了什么”：代词、情绪词、认知词与功能词的使用与个体差异、社会情境和心理健康"
                    "相关（Pennebaker & King, 1999；Pennebaker et al., 2003；"
                    "Tausczik & Pennebaker, 2010）。在社交媒体上，开放词汇分析能够预测自我报告的"
                    "大五特质，但效应量通常有限，且依赖平台、样本与语言"
                    "（Schwartz et al., 2013；Park et al., 2015）。Youyou 等发现，基于数字痕迹的"
                    "自动判断在某些任务上可以超过人类朋友的平均判断（Youyou et al., 2015）；"
                    "Boyd 与 Pennebaker 则展示了如何把心理语言特征组织为检验作者归属的"
                    "“心理签名”（Boyd & Pennebaker, 2015）。"
                ),
            ),
            level=3,
        )
    )
    sections.append(
        Section(
            "2.3 本研究的位置",
            (
                Paragraph(
                    "上述研究为文本人格画像提供了依据，但也留下两个实践空白。其一，特征选择、"
                    "维度权重与不确定性常常隐藏在代码或模型中，读者难以判断一个“画像”由哪些语言"
                    "选择构成。其二，面向真实作者的画像容易被误读为心理诊断，特别是在文学文本中，"
                    "叙述者、主题与文体惯例会系统性地影响语言特征。本研究以透明、可审计和有限主张"
                    "为原则，提供一个面向研究草稿的开源工作流，而不是一个经过心理测量学验证的评估"
                    "工具。"
                ),
            ),
            level=3,
        )
    )

    # ---- 3 Data and methods ----
    corpus_para = (
        f"本研究的语料包含 {n_authors} 位作者（{names}）、{result.total_works} 篇作品，"
        f"总计 {format_int(result.total_tokens)} 个分析单位、{format_int(result.total_segments)} "
        f"个段落和 {format_int(result.total_sentences)} 个句子（表 1）。作者为"
        f"{_zh_join([author.name for author in authors])}；语料的工作语言为{language_name}。"
        "表 1 同时给出每位作者的样本规模与作品年份。"
    )
    preprocess_para = (
        "每篇作品独立处理，段落不跨作品边界。我们统一换行与空白，去除网页页眉页脚及 Markdown "
        "装饰（若有），保留标点、引号与原有用字。分析不使用停用词过滤或词性标注：中文按汉字"
        "切分，英文按词切分并保留内部撇号。句界识别对中文依据句末标点及随后的引号或括号，"
        "对英文依据句末标点，并规避常见缩写与首字母缩写。每篇作品被切分为若干整句段落，"
        f"目标长度约为 {result.segment_size} 个分析单位，过短的尾部并入前一段。作者层面的每个"
        "特征值是其全部段落特征值的未加权平均。"
    )
    pipeline_figure = FigureBlock(
        label="图 1",
        caption="分析流程：从多作者语料出发，经分段、特征提取、维度映射与不确定性评估，生成论文与数据。",
        svg=figures.pipeline,
        filename=FILENAMES["pipeline"],
        alt="分析流程示意图",
    )
    methods_data_blocks = [
        Paragraph(corpus_para),
        Paragraph(preprocess_para),
        _corpus_table(result),
        pipeline_figure,
    ]
    sections.append(Section("3 数据与方法", ()))
    sections.append(Section("3.1 语料与预处理", tuple(methods_data_blocks), level=3))
    sections.append(
        Section(
            "3.2 语言特征",
            (
                Paragraph(
                    "我们为每个段落计算 28 个特征，分为四组：句子结构（2 个）、词汇丰富度（4 个）、"
                    "标点使用（6 个）与心理语言词典（16 个）。表 A1 给出完整定义。类符形符比"
                    "（TTR）、移动平均类符形符比（MATTR）、单次词比例与 Yule 的 K 描述词汇丰富度；"
                    "MATTR 在中文使用 100 字窗口、英文使用 50 词窗口，以降低文本长度对 TTR 的影响。"
                ),
                Paragraph(
                    "词典类别包括第一人称单数、第一人称复数、第二人称与第三人称代词，以及积极情绪、"
                    "消极情绪、焦虑、愤怒、认知、因果、推测/犹豫、确定性、否定、成就/工作、社交与"
                    "关系、感官与自然意象词；词典频率以每 1,000 个分析单位计。词典由本项目自行编写，"
                    "概念上受 LIWC 传统启发，但不使用 LIWC 官方词典，也未在其上校准。类别之间互斥，"
                    "中文按最长匹配扫描并用停用词表屏蔽部分常见非类别复合词，英文按整词匹配；"
                    "因此中文的词典命中应视为近似计数。词表覆盖不足、同词多义与否定结构都会带来"
                    "测量误差。"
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
    rubric_blocks = (
        Paragraph(
            "我们把部分特征映射到五个受大五人格启发的维度。该映射不是心理测量学意义上的量表，"
            "而是一个明示假设的“操作化探针”。表 2 列出每个维度的构成、权重与方向。"
        ),
        equation,
        Paragraph(
            "其中 x̄(a, f) 是作者 a 在特征 f 上的段落均值，μ(f) 与 σ(f) 分别是该特征在语料作者间"
            "的均值与总体标准差（以当前语料作者为总体）；s(d, f) ∈ {+1, −1} 为方向；w(d, f) 为"
            "绝对权重，同一维度内 Σw = 1。维度分 R(a, d) 因此是特征标准化分数的加权和。相对指数 "
            "I(a, d) = 100 × Φ(R(a, d))，其中 Φ 为标准正态累积分布函数；指数 50 对应语料内作者的"
            "平均原始倾向。为避免在极少作者数下进行二次标准化放大抽样噪声，我们不再按维度分的"
            "作者间标准差重新缩放。"
        ),
        Paragraph(
            "指数只具有语料内相对意义，不是一般人群的百分位。五个维度是：开放性（认知、审美与"
            "经验寻求）、尽责性（目标导向与自我约束）、外向性（社交参与与表达能量）、宜人性"
            "（合作、亲近与低敌意）以及情绪敏感性（对应大五人格的神经质，本文采用较中性的标签）。"
            "其中尽责性的量尺尤其具有探索性：句长与否定词的联系较弱，权重主要来自先验判断。"
        ),
        _rubric_table(),
        Paragraph(
            "需要强调，表 2 的权重不是从数据中学习得到的，也未在本语料上做过外部效标验证。"
            "它们的作用是把可解释的语言特征组织为一组可复核、可修改的假设；改变权重或删除某个"
            "维度，都可能改变画像。"
        ),
    )
    sections.append(Section("3.3 维度映射与相对指数", rubric_blocks, level=3))
    uncertainty_blocks = (
        Paragraph(
            "为了表达作者层面估计的抽样不确定性，我们对每位作者的段落进行有放回重采样，重复 "
            f"B = {result.bootstrap_replicates} 次。每次重采样内，在保持特征中心、尺度、量尺权重"
            "与方向不变的前提下重新计算段落均值、维度分与指数，并取 2.5% 与 97.5% 分位数作为 "
            "95% 区间。该区间只反映段落抽样变异，不涵盖作者抽样、作品抽样、主题变化或量尺选择"
            "带来的不确定性。我们同时记录在重采样中该作者在该维度上排名第一的频率，作为排序"
            "稳定性的直观指标。"
        ),
        Paragraph(
            f"作者之间的整体文体区分度使用基于欧氏距离的置换多元方差分析（PERMANOVA；Anderson, 2001）："
            f"以 {len(result.distances.mapped_features)} 个映射特征的段落级 z 分数为距离空间，"
            "计算作者间与作者内变异的伪 F 统计量与 R²；通过对段落作者标签进行 "
            f"{result.permutations} 次随机置换得到近似 p 值。该检验把同一作品的段落视为可交换"
            "观测，忽略了作品层面的聚类，因此 p 值应被理解为探索性证据。作者画像之间的距离分别"
            "定义为映射特征 z 向量的欧氏距离与五维指数的欧氏距离；前者保留更多细节，后者对应"
            "画像层面的整体差异。"
        ),
        Paragraph(
            "区分性语言片段采用 Monroe 等（2008）的加权对数优势比方法：中文取连续汉字的字二元组，"
            "英文取词；对每个片段计算带对称 Dirichlet 先验（α = 0.5）的 z 分数，并只保留作者频次"
            f"不低于 {result.ngram_min_count} 的候选。该指标用于描述性排序，不作显著性推断。"
            "本项目不对多重比较作校正，所有推断均为探索性的。"
        ),
    )
    sections.append(Section("3.4 不确定性与统计检验", uncertainty_blocks, level=3))
    sections.append(
        Section(
            "3.5 可复现性",
            (
                Paragraph(
                    f"分析由 Author Persona Lab v{result.version} 完成，随机种子为 {result.seed}；"
                    f"分段目标长度为 {result.segment_size}，Bootstrap 重复 "
                    f"{result.bootstrap_replicates} 次，置换检验 {result.permutations} 次。生成这篇"
                    f"论文时使用的语料指纹（SHA-256）为 `{result.corpus_fingerprint}`。在同一语料、"
                    "同一参数下，除生成日期外，结果与图表应可逐位重现。输出包括 Markdown 与自包含 "
                    "HTML 论文、三幅 SVG 图、作者与段落级 CSV 数据、完整 JSON 结果及 BibTeX 文献库；"
                    "完整清单见附录 C。"
                ),
            ),
            level=3,
        )
    )

    # ---- 4 Results ----
    sections.append(Section("4 结果", ()))
    sections.append(
        Section(
            "4.1 语料概览与代表性语言特征",
            (
                Paragraph(_feature_overview_paragraph(result)),
                _feature_table(result),
            ),
            level=3,
        )
    )
    authors_section_paragraphs: list[Paragraph | FigureBlock | TableBlock] = [
        Paragraph(
            "图 2 以雷达图呈现五维画像，表 4 给出全部点估计、95% 区间与排序稳定性；图 3 进一步"
            "把区间画成横向误差线。以下逐作者报告时，括号中的 z 表示特征相对语料作者均值的标准化"
            "分数（正值为高于语料均值，负值为低于语料均值）。"
        ),
        Paragraph(
            _leader_sentence(result)
            + "需要记住，这里说的是“在本语料中相对居首”，不是一般人群中的高低。"
        ),
        FigureBlock(
            label="图 2",
            caption="五维文本人格画像雷达图。各轴为语料内相对指数（0–100），50 对应语料均值；"
            "点估计的 95% 区间见表 4。",
            svg=figures.radar,
            filename=FILENAMES["radar"],
            alt="五维文本人格画像雷达图",
        ),
        _dimension_table(result),
    ]
    for author in authors:
        authors_section_paragraphs.append(Paragraph(_portrait_paragraph(result, author)))
    uncertainty_text, _details = _uncertainty_paragraph(result)
    authors_section_paragraphs.extend(
        [
            FigureBlock(
                label="图 3",
                caption=(
                    "各维度相对指数与 95% 置信区间。点表示点估计，横向线段表示分段 Bootstrap "
                    f"区间（B = {result.bootstrap_replicates}）。"
                ),
                svg=figures.forest,
                filename=FILENAMES["forest"],
                alt="维度指数与置信区间森林图",
            ),
            Paragraph(uncertainty_text),
        ]
    )
    sections.append(
        Section(
            "4.2 文本人格画像",
            tuple(authors_section_paragraphs),
            level=3,
        )
    )
    distance_blocks: list[Paragraph | TableBlock] = [
        Paragraph(_distance_paragraph(result)),
        _distance_table(result),
        Paragraph(_permanova_paragraph(result)),
    ]
    sections.append(Section("4.3 画像距离与文体区分度", tuple(distance_blocks), level=3))
    ngram_blocks: list[Paragraph | TableBlock] = []
    narrative = _ngram_narrative(result)
    if ngram_table is not None:
        ngram_blocks.append(
            Paragraph(
                f"表 6 列出每位作者区分度最高的语言片段（最多前 6 个，按加权对数优势 z 排序）。"
            )
        )
        ngram_blocks.append(ngram_table)
        if narrative:
            ngram_blocks.append(Paragraph(narrative))
    else:
        ngram_blocks.append(
            Paragraph(
                "在当前的频次阈值与语料规模下，没有片段达到区分性列表的最低频次要求；"
                "这不意味着作者之间没有风格差异，而是说明单片段统计的功效不足。"
            )
        )
    sections.append(Section("4.4 区分性语言片段", tuple(ngram_blocks), level=3))

    # ---- 5 Discussion ----
    leader_sentence = _leader_sentence(result).rstrip("。")
    discussion_blocks: list[Paragraph] = [
        Paragraph(
            "从结果看，五个量尺并非彼此独立的人格轴线，而是若干组相互重叠的词汇配置。"
            + (leader_sentence + "。" if leader_sentence else "")
            + "例如，积极情绪、社交与关系词和第一人称复数同时出现在外向性与宜人性的量尺中；"
            "否定词同时作为尽责性与宜人性的反向指标。五个指数更像五组“语言探针”，其解释必须"
            "回到具体特征，而不能停留在标签上。"
        )
    ]
    for author in authors:
        top = _top_dimension(result, author.author_id)
        dimension = DIMENSION_BY_KEY[top.dimension_key]
        top_items = score_contributions(result, top, "zh")[:2]
        features_text = _zh_join(
            [f"{label}（z = {_fmt_z(z)}）" for label, _contribution, z in top_items]
        )
        discussion_blocks.append(
            Paragraph(
                f"以{author.name}为例，其相对最强的线索是{dimension.zh_name}，量尺中贡献最大的"
                f"分量为{features_text}。{dimension.zh_high_note}"
            )
        )
    discussion_blocks.append(
        Paragraph(
            "至少有四类替代解释与“作者差异”竞争。第一是主题：回忆、山水、家庭、疾病等题材会"
            "系统性地改变认知词、感官词、社交词与消极情绪词的频率。第二是文体与叙述视角：对话、"
            "引语、书信、独白与自传性回顾会把不同说话者的声音带入统计。第三是时代与出版条件："
            "不同年代的用字、标点习惯与编辑加工会留下痕迹。第四是取样：这里每位作者只有少量作品；"
            "如果换一组篇目，语言特征与画像都可能变化。现有数据不足以在这些解释之间作出决定性"
            "区分；更严格的设计需要跨主题、跨体裁、跨时期的作者内取样。"
        )
    )
    sections.append(Section("5 讨论", ()))
    sections.append(Section("5.1 画像对照与替代解释", tuple(discussion_blocks), level=3))
    sections.append(
        Section(
            "5.2 “文如其人”吗？构念效度与伦理边界",
            (
                Paragraph(
                    "“文如其人”的直觉包含两个不同命题：一是文本风格携带作者身份信息，这可以由"
                    "文体计量学支持；二是文本风格可以直接读出作者的真实人格，这需要额外的构念"
                    "效度证据。本研究只处理第一层，并对第二层持保留态度。"
                ),
                Paragraph(
                    "首先，文本来自隐含作者而不是作者本人；叙事中的“我”可能是人物、叙述者或"
                    "修辞姿态。其次，量尺权重是先验的，未在自评、他评或行为效标上校准。再次，"
                    "既有研究中语言与人格的关联通常是有限效应，且受语言、平台、体裁与样本影响"
                    "（Pennebaker & King, 1999；Schwartz et al., 2013；Park et al., 2015）。"
                    "最后，基于数字足迹的预测精度不能直接迁移到文学散文。Bootstrap 区间与第一位"
                    "频率也表明，即使在本语料内部，不少排序对段落抽样并不稳定。把画像标签当作对"
                    "个人的断言，无论在科学上还是伦理上都缺乏依据。"
                ),
                Paragraph(
                    "更有建设性的用法是把画像当作“可检验的阅读假设”：它指出应当回到文本中查看"
                    "哪些语言选择，以及哪些主题、叙述视角与修辞策略可能产生了这些选择。画像的"
                    "价值不在于给作者贴标签，而在于帮助研究者提出更精确、可被否证的问题。"
                ),
            ),
            level=3,
        )
    )
    sections.append(
        Section(
            "5.3 对可复现实践的启示",
            (
                Paragraph(
                    "一个可复现的文本人格画像流程应当公开词典类别与覆盖、特征定义、权重与方向、"
                    "段落划分、标准化方式、随机种子与不确定性估计。本文的贡献不在于提出一个新的"
                    "“预测器”，而在于展示如何把这些决定放在读者可审查的位置。"
                ),
                Paragraph(
                    "我们建议任何同类报告至少包含四件事：（1）点估计之外的区间或排序稳定性；"
                    "（2）区分度检验及其非独立性局限；（3）与主题、体裁和叙述视角有关的替代解释；"
                    "（4）明确声明画像的对象是隐含作者。对教学与早期研究而言，这样的流程可以成为"
                    "低门槛、可修改的起点；对正式发表而言，仍需扩大语料、预注册分析方案并进行"
                    "外部效度检验。"
                ),
            ),
            level=3,
        )
    )

    # ---- 6 Limitations ----
    limitation_bullets = (
        "语料规模与构成：作者数、作品数与段落数都有限；相对指数以当前语料为标准化总体，增删"
        "作者都会改变所有作者的指数。不同语料的指数不可直接比较。",
        "体裁、主题与年代混淆：所选作品的题材、叙述方式与发表年代会系统影响词频；“作者效应”"
        "与“篇目效应”在本设计中难以分离。",
        "特征测量误差：词典由手工编写，存在覆盖不足、同词多义、否定与反语误计等问题；中文按"
        "汉字分析而未分词，进一步增加了近似性。",
        "量尺效度：五个维度的权重与方向是先验设定，未在本语料或外部效标上校准；维度之间共享"
        "特征，并不正交。",
        "不确定性范围：Bootstrap 只对段落重采样，固定了特征中心、尺度与量尺，未涵盖作品/主题"
        "聚类、作者抽样与量尺选择带来的不确定性；因此区间应被理解为段落层面的最低限度不确定性。",
        "推断性检验：PERMANOVA 将同一作品的段落视为独立观测，p 值偏乐观；分析未对多重比较作"
        "校正，也未报告效应量的置信区间。",
        "语言指纹：n-gram 统计为描述性排序，受版本、转写、标点与用字差异影响，不能单独作为"
        "作者归属或人格判断的依据。",
    )
    sections.append(Section("6 局限", ()))
    sections.append(
        Section(
            "6.1 方法局限",
            (BulletList(limitation_bullets),),
            level=3,
        )
    )
    sections.append(
        Section(
            "6.2 伦理边界",
            (
                Paragraph(
                    "文本人格画像不应被用于心理诊断、招聘、保险、信贷、教育分流、监控或"
                    "其他对个人的自动化决策，也不应被用于推断作者的精神状态、道德品质或"
                    "政治倾向。分析在世作者或私人文本时，应遵守版权、个人数据保护与知情"
                    "同意要求；本项目的演示语料由已进入公有领域的文本组成，但用户自行添加"
                    "的语料需要自行确认权利基础。"
                ),
                Paragraph(
                    "即使数据是公开的，把统计模式归因于真实个人也可能造成污名化或“算法"
                    "读心”的错觉。本文主张把画像明确标记为对隐含作者的、语料内的、不确定"
                    "的描述，并在任何对外报告中保留这一限定。"
                ),
            ),
            level=3,
        )
    )

    # ---- 7 Conclusion ----
    sections.append(
        Section(
            "7 结论",
            (
                Paragraph(
                    "本文展示了如何把多作者语料转化为一篇关于文本人格画像的、可复现的研究草稿。"
                    "流程把透明的语言特征与先验量尺结合起来，并用置信区间、排序稳定性、置换检验"
                    "与区分性片段来约束解释。"
                ),
                Paragraph(
                    "结果给出了可读的作者对照，也清楚暴露了文本人格画像的限度：点估计的清晰性"
                    "可能掩盖段落抽样、主题与体裁层面的不确定性；画像应被理解为隐含作者的语言"
                    "姿态，而非真实人格的诊断。"
                ),
                Paragraph(
                    "后续工作可以包括：纳入更多作者与跨体裁作品；用多层模型分离作者、作品与段落"
                    "方差；以自评或他评数据校准特征权重；预注册分析方案；以及开发可选的、带引用"
                    "约束的生成式叙述模块，同时保留人工审稿与透明度。"
                ),
                Paragraph(
                    "代码、演示语料与输出以开放许可发布，欢迎复现、批评与扩展。"
                ),
            ),
            level=2,
        )
    )

    # ---- Appendices ----
    sections.append(Section("附录 A 特征词典", (Paragraph("表 A1 列出本版本使用的全部语言特征及其操作定义。"), _feature_dictionary_table())))
    if result.provenance:
        provenance_text = result.provenance
    else:
        provenance_text = (
            "语料由运行者提供，manifest 中未记录进一步的数据来源说明。使用者应自行确认文本的"
            "版权状态、获取方式与个人数据合规性。"
        )
    sections.append(
        Section(
            "附录 B 数据来源、许可与伦理说明",
            (
                Paragraph(provenance_text),
                Paragraph(
                    "本项目的代码、词典与模板采用 MIT 许可证；语料的权利状态取决于具体文本，"
                    "不因本项目的许可证而改变。对作者的分析只针对已发表文本的语言特征，不包含"
                    "任何个人数据、访谈材料或非公开文本。正式研究应优先使用权威校勘本，并记录"
                    "版本、页码与文本获取方式。"
                ),
            ),
        )
    )
    output_files = BulletList(
        (
            "论文：paper.md、paper.html，以及可选的 paper.pdf；",
            "图表：figures/fig1_pipeline.svg、fig2_radar.svg、fig3_dimension_ci.svg；",
            "数据：data/author_summary.csv、features_by_author.csv、feature_zscores.csv、"
            "segments.csv、dimension_scores.csv、distinctive_ngrams.csv、profile_distances.csv、results.json；",
            "文献：references.bib。",
        )
    )
    sections.append(
        Section(
            "附录 C 复现信息与输出清单",
            (
                Paragraph(
                    f"软件版本：Author Persona Lab v{result.version}。随机种子：{result.seed}；"
                    f"分段目标长度：{result.segment_size}；Bootstrap 重复：{result.bootstrap_replicates}；"
                    f"置换次数：{result.permutations}；词典片段最低频次：{result.ngram_min_count}；"
                    f"语料指纹：`{result.corpus_fingerprint}`。"
                ),
                Paragraph(
                    "复现命令（将尖括号替换为本地路径）："
                ),
                Paragraph(
                    f"`persona-paper analyze --corpus <corpus> --out <out> --seed {result.seed} "
                    f"--segment-size {result.segment_size} --bootstrap {result.bootstrap_replicates} "
                    f"--permutations {result.permutations}`",
                    no_indent=True,
                ),
                Paragraph("默认输出清单："),
                output_files,
            ),
        )
    )

    references = sorted_references()
    document = Document(
        lang=LANG,
        title=final_title,
        subtitle=final_subtitle,
        paper_authors=final_authors,
        date=date,
        kicker=DEFAULT_KICKERS[LANG],
        abstract=_abstract_paragraphs(result),
        keywords=KEYWORDS[LANG],
        boundary_title="研究边界",
        boundary_note=BOUNDARY_NOTE,
        stats=stats,
        sections=tuple(sections),
        references=references,
        footer_note=footer_note,
        version=result.version,
        generated_at=result.generated_at,
        corpus_fingerprint=result.corpus_fingerprint,
        abstract_title="摘要",
        keywords_label="关键词",
        authors_label="作者",
        date_label="日期",
        references_title="参考文献",
    )
    return document
