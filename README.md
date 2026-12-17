# Author Persona Lab

> **输入不同作者的作品，生成一篇关于“文本人格画像”的可复现研究论文。**

![Python](https://img.shields.io/badge/python-3.10%2B-2f5679)
![License](https://img.shields.io/badge/license-MIT-9c4a2a)
![Dependencies](https://img.shields.io/badge/runtime%20dependencies-none-4f7c62)
![Status](https://img.shields.io/badge/status-v0.1.0%20alpha-c08a2c)
![Tests](https://img.shields.io/badge/tests-71%20passing-2f5679)

Author Persona Lab 是一个**离线的、确定性的、零第三方依赖**的 Python 工具：把若干作者的作品按目录或 JSON 清单输入，它会完成分段、语言特征提取、五维人格画像映射、不确定性估计与文体区分度检验，最后生成一篇带图表、表格、参考文献和复现说明的中文或英文研究论文草稿。

它不调用大模型，不需要 API Key，也不把作者“诊断”成某种人格。所有数字都能从代码、语料和参数中复算出来。

![论文首屏预览](docs/preview.png)

> 预览来自示例输出 [paper.html](examples/demo_output/paper.html) 的首屏；完整示例见 [paper.md](examples/demo_output/paper.md)、[paper.pdf](examples/demo_output/paper.pdf)。

---

## 它做什么

- **输入**：多作者语料。每位作者可有多篇 `.txt` / `.md` 作品；目录结构和编码要求见 [docs/corpus_format.md](docs/corpus_format.md)。
- **特征**：每个段落计算 28 个特征，覆盖句子结构、词汇丰富度、标点使用和 16 类心理语言词典。
- **画像**：把 18 个映射特征按**预先设定、可审查的权重**组合成五个受大五人格启发的维度：开放性、尽责性、外向性、宜人性、情绪敏感性。
- **不确定性**：对段落做 Bootstrap（默认 400 次），给出 95% 区间与“排名第一频率”，让读者看到排序有多稳。
- **区分度**：段落级置换多元方差分析（PERMANOVA，默认 999 次置换）；作者两两之间的语言特征距离与人格画像距离。
- **语言指纹**：中文连续汉字的字二元组、英文词；用加权对数优势比（Dirichlet 先验）排序。
- **论文**：自动生成摘要、引言、相关工作、方法、结果、讨论、局限、伦理、结论、附录和经过核对的参考文献；支持中文与英文论文输出。
- **产物**：Markdown、自包含 HTML（内联 SVG 和 CSS）、可选 PDF、三幅 SVG 图、七份 CSV、一份 `results.json`、一份 BibTeX 文献库。
- **可复现**：固定随机种子、固定分段策略，论文中记录语料指纹、版本与全部关键参数。

**它不做什么**

- 它不测量真实作者的人格，也不提供心理诊断、招聘筛选、信贷、保险、教育分流或监控用途。
- 它不把文本特征说成“人格本身”：画像的对象是语料所建构的**隐含作者**（implied author）。
- 它不宣称五维权重经过心理测量学验证。它们是一组明示假设的探索性量尺，可修改、可否定、可复核。

---

## 快速开始

要求 **Python 3.10 或更高版本**，不需要安装任何第三方运行依赖。

```bash
# 在仓库根目录运行
python -m author_persona analyze --corpus corpus/demo --out out/demo --pdf
```

然后打开：

- `out/demo/paper.html`（浏览器阅读）
- `out/demo/paper.pdf`（如果本机有 Edge / Chrome / Chromium，并使用了 `--pdf`）
- `out/demo/paper.md`（便于继续编辑或提交到论文平台）
- `out/demo/data/results.json`（完整可机读结果）

Windows 上如果 `python` 不在 PATH，可以把 `python` 换成 `py`，或改用你的 Python 3.10+ 解释器路径。`--pdf` 只依赖本机已有的 Chromium 系浏览器；如果没有浏览器，程序会给出警告并仍然生成 HTML、Markdown 与全部数据。

也可以安装后使用命令行入口：

```bash
python -m pip install -e .
persona-paper analyze --corpus corpus/demo --out out/demo --pdf
```

查看子命令与参数：

```bash
python -m author_persona analyze --help
python -m author_persona validate --corpus corpus/demo
```

### 常用参数

| 参数 | 默认 | 说明 |
| --- | --- | --- |
| `--corpus PATH` | 必填 | 语料目录（可有 `manifest.json`）或某个 JSON manifest 文件路径 |
| `--out DIR` | `out` | 输出目录 |
| `--language auto\|zh\|en` | `auto` | 分析语言；`auto` 会自动检测，并拒绝混合语言语料（可用显式语言覆盖） |
| `--paper-language zh\|en` | 语料语言 | 论文语言；可与语料语言不同（没有 manifest 标题时使用该语言的默认标题） |
| `--paper-title` / `--paper-subtitle` / `--paper-authors` | manifest 或默认 | 覆盖论文标题、副标题、作者行 |
| `--segment-size N` | `220` | 每个段落的目标分析单位数（中文汉字数 / 英文词数） |
| `--bootstrap N` | `400` | Bootstrap 重复次数；至少 20 |
| `--permutations N` | `999` | PERMANOVA 置换次数；至少 19 |
| `--seed N` | `42` | 随机种子 |
| `--ngram-top-n N` / `--ngram-min-count N` | `8` / `3` | 每位作者储存的区分性片段数 / 最低作者频次 |
| `--pdf` / `--browser PATH` | 关闭 / 自动检测 | 用本机 Edge/Chrome/Chromium 生成 PDF，或指定浏览器路径 |
| `--quiet` | 关闭 | 不打印进度摘要（错误和 PDF 警告仍会输出） |

`persona-paper validate` 会在真正生成论文之前检查目录结构、语言一致性、最小样本量，并打印风险提示。

### 作为 Python 库使用

```python
from author_persona import analyze_corpus, build_document, load_corpus, write_outputs

result = analyze_corpus(load_corpus("my_corpus"), segment_size=220, seed=42)
document = build_document(result, "zh")
report = write_outputs(document, result, "out/my_paper", pdf=False)
print(report.files)
```

`analyze_corpus` 返回一个可序列化的 `AnalysisResult`；`build_document` 支持 `zh` / `en`；`write_outputs` 负责论文、图表与数据导出。所有关键字参数与命令行选项一一对应。

---

## 输入自己的语料

最省事的方式是准备这样的目录：

```text
my_corpus/
├── 鲁迅/
│   ├── 从百草园到三味书屋.txt
│   └── 藤野先生.md
├── 朱自清/
│   ├── 背影.txt
│   └── 儿女.txt
└── 郁达夫/
    └── 灯蛾埋葬之夜.txt
```

每个一级子目录是一位作者，其中的每个 `.txt` / `.md` 文件是一篇作品；文件名（去掉扩展名）默认作为作品标题。根目录的 `README.md` 等文件会被忽略；一级作者目录或作品文件名以 `.` 或 `_` 开头时会被忽略。

如果要记录年份、自定义显示名，或保存论文标题与来源说明，使用 `manifest.json`：

下面的 manifest 只演示字段结构；实际使用时请确保每位作者至少达到上文的最低样本量（通常需要多篇作品）。

```json
{
  "language": "zh",
  "paper_title": "文字中的侧影：作者文本人格画像研究",
  "paper_subtitle": "一项探索性分析",
  "paper_authors": "你的名字",
  "provenance": "语料为作者发表于 1922–1928 年的公版散文，来源见 SOURCES.md。",
  "authors": [
    {
      "name": "鲁迅",
      "meta": { "lifespan": "1881–1936" },
      "works": [
        { "path": "鲁迅/从百草园到三味书屋.txt", "title": "从百草园到三味书屋", "year": 1926 }
      ]
    },
    {
      "name": "朱自清",
      "works": [{ "path": "朱自清/背影.txt", "title": "背影", "year": 1925 }]
    }
  ]
}
```

最低要求：**至少两位作者**；每位作者至少有 2 个段落和 300 个分析单位（中文为汉字，英文为词）。建议每位作者至少 3,000 个分析单位、8 个段落、2 篇作品；不足时 `validate` 会警告，增加或减少 `--segment-size` 也会影响段落数。完整规则、编码支持与错误排查见 [docs/corpus_format.md](docs/corpus_format.md)。

---

## 输出文件

```text
out/demo/
├── paper.md                    # Markdown 论文，带相对图片链接
├── paper.html                  # 自包含 HTML（内联 CSS 与 SVG，可离线打开/打印）
├── paper.pdf                   # 使用 --pdf 且本机有浏览器时生成
├── references.bib              # 18 条经过元数据核对的参考文献
├── figures/
│   ├── fig1_pipeline.svg       # 分析流程
│   ├── fig2_radar.svg          # 五维雷达图
│   └── fig3_dimension_ci.svg   # 维度指数 + 95% 置信区间
└── data/
    ├── author_summary.csv      # 每位作者的样本规模
    ├── features_by_author.csv  # 每位作者 28 个特征的均值
    ├── feature_zscores.csv     # 每位作者特征的语料内 z 分数
    ├── segments.csv            # 段落级特征矩阵（不含原文）
    ├── dimension_scores.csv    # 五维指数、区间、排序、第一位频率
    ├── distinctive_ngrams.csv  # 区分性语言片段
    ├── profile_distances.csv   # 作者两两之间的距离
    └── results.json            # 完整结果、参数、特征/维度定义与复现信息
```

每次运行都会覆写上述文件；输出目录中的其他文件不会被删除。PDF 导出失败只会记为警告，不会中断其他产物。

---

## 示例结果与其含义

仓库内置的演示语料位于 [corpus/demo](corpus/demo)：鲁迅、朱自清、郁达夫三位于 1922–1928 年发表/写作的 12 篇（组）散文，共 35,293 个分析单位、151 个段落。来源、年份与权利说明见 [SOURCES.md](corpus/demo/SOURCES.md)。仓库同时提交了默认参数（`segment-size=220`、`bootstrap=400`、`permutations=999`、`seed=42`）下的完整示例输出：[examples/demo_output](examples/demo_output)。

在示例输出中：

- 按先验量尺，鲁迅在开放性与尽责性上相对居首，朱自清在外向性与宜人性上相对居首，郁达夫在情绪敏感性上相对居首。
- 但 15 个作者—维度组合的 95% 区间**全部覆盖 50**，且多数排序的第一位频率远低于 100%。
- 段落级 PERMANOVA 的 R² 为 0.060（p = 0.001，999 次置换）：作者间差异可检测，但大部分变异在作者内部。
- 这组结果恰好演示了本项目想强调的两点：**可读的排序不等于确定的断言**；**文本画像不是真实人格的诊断**。

这些结果只对应该演示语料、该量尺和该组篇目，不构成对三位作家的心理学结论。

---

## 方法概览与科学边界

完整方法、公式、权重与扩展方式见 [docs/methodology.md](docs/methodology.md)。核心流程：

1. 按作品独立分段（目标长度 220 个分析单位；尾部并入前一段），每段保留句子与标点。
2. 计算 28 个特征；词频和标点率按每 1,000 个分析单位计。
3. 在作者之间对映射特征做 z 标准化，按固定权重与方向求和得到五个维度分，再映射为相对指数 `100 × Φ(维度分)`。
4. 对段落做 Bootstrap，给出 95% 区间与第一位频率；对段落级特征做 PERMANOVA。
5. 用加权对数优势比对中文二元组/英文词做区分性排序。
6. 用同一份结果与文档模型同时生成 Markdown、HTML 和论文中的表格/图。

| 维度 | 正向/反向线索（括号内为绝对权重） |
| --- | --- |
| 开放性 Openness | 认知词 .35；MATTR .30；感官与自然意象词 .20；问号率 .15 |
| 尽责性 Conscientiousness | 成就/工作词 .35；确定性词 .25；否定词 .20（反向）；句长变异系数 .20（反向） |
| 外向性 Extraversion | 积极情绪词 .30；社交与关系词 .25；第一人称复数 .15；感叹号率 .15；平均句长 .15（反向） |
| 宜人性 Agreeableness | 积极情绪词 .30；社交与关系词 .20；第一人称复数 .15；否定词 .20（反向）；愤怒词 .15（反向） |
| 情绪敏感性 Emotional Sensitivity | 消极情绪词 .35；焦虑词 .25；第一人称单数 .25；推测/犹豫词 .15 |

**边界声明**

- 词典为本项目自建，概念上受 LIWC 传统启发，但不是 LIWC 官方词典，也未经其校准。
- 五个维度的权重是先验假设，没有在本语料上学习，也没有自评/他评效标验证。
- 指数是**语料内相对量**：换作者、换篇目、换分段长度，数值都会变；不同语料的指数不可直接比较。
- Bootstrap 只重采样段落，不涵盖作品/主题聚类、作者抽样或量尺选择的不确定性；PERMANOVA 忽略作品层聚类，p 值偏乐观。
- 结果不得用于对真实个人的自动化决策，也不应被当作对作者人格、精神状态或道德品质的断言。

更完整的伦理讨论见 [ETHICS.md](ETHICS.md)。

---

## 测试与开发

```bash
python -m unittest discover -s tests -v
```

测试套件仅使用标准库，覆盖：

- 中英文分词、句子切分、Markdown 清理、编码读取；
- 词典最长匹配、停用词与词边界；
- 目录与 manifest 两种语料加载方式、错误处理、语料指纹；
- 特征计算、维度映射、Bootstrap 确定性、PERMANOVA、序列化；
- 中英文论文文档结构、HTML 转义、SVG 合法性；
- 输出文件集合、CSV/JSON 导出与 PDF 失败降级；
- CLI 的 `analyze`、`validate`、错误退出码和论文语言覆盖。

仓库不依赖任何测试框架或第三方运行库，因此测试也就是：

```bash
python -m unittest discover -s tests
```

开发约定、如何添加词典条目/特征/维度，请见 [CONTRIBUTING.md](CONTRIBUTING.md)。

---

## 项目结构

```text
author-persona-paper/
├── author_persona/
│   ├── text.py             # 语言检测、分词、句子切分、段落划分、Markdown 清理
│   ├── lexicons.py         # 中英文自建词典、停用词与一致性检查
│   ├── features.py         # 28 个特征的定义、计算与元数据
│   ├── rubrics.py          # 五个维度、权重、方向与理论说明
│   ├── stats.py            # 分位数、cosine/欧氏距离、PERMANOVA
│   ├── corpus.py           # 目录 / manifest 加载、编码与语料指纹
│   ├── validation.py       # 语言解析、最小样本量、警告与错误
│   ├── analysis.py         # 全流程：分段、特征、画像、Bootstrap、片段
│   ├── references.py       # 18 条参考文献、APA 与 BibTeX 格式化
│   ├── figures.py          # 纯 SVG 图表：流程图、雷达图、森林图
│   ├── style.py            # HTML/打印 CSS
│   ├── document.py         # 文档模型与 Markdown/HTML 渲染器
│   ├── paper_common.py     # 两个论文生成器的共享逻辑
│   ├── paper_zh.py         # 中文论文生成器
│   ├── paper_en.py         # 英文论文生成器
│   ├── paper.py            # build_document / write_outputs
│   ├── pdf.py              # 可选：Headless Chromium PDF 导出
│   └── cli.py              # persona-paper 命令行
├── corpus/demo/            # 三作者公版演示语料与 SOURCES.md
├── examples/demo_output/   # 已生成的完整示例（含 paper.pdf）
├── tests/                  # 标准库 unittest 测试套件
├── docs/                   # 方法、语料格式、预览图
├── .github/                # CI 与 issue/PR 模板
├── ETHICS.md
├── CONTRIBUTING.md
├── CITATION.cff
├── LICENSE
└── pyproject.toml
```

---

## 路线图

- [ ] 作品层与段落层的多层模型 / 作者内聚类稳健标准误
- [ ] 可选的中文分词后端（如 jieba）与可替换词典校准流程
- [ ] 使用自评或他评数据校准特征权重，并报告信度/效度
- [ ] Notebook 与轻量 Web 界面（本地运行）
- [ ] 跨语言语料的分语言分层分析
- [ ] 带引用约束和人工审阅的生成式“讨论”模块（不替代透明统计量）
- [ ] DOCX/LaTeX 模板导出

---

## 参与、引用与许可

- 欢迎提交词典、特征、维度、文档与测试。提交前请阅读 [CONTRIBUTING.md](CONTRIBUTING.md)。
- 引用本项目时可以使用 [CITATION.cff](CITATION.cff)。
- 代码、词典、模板与文档采用 [MIT License](LICENSE)；演示语料的文本权利状态见 [corpus/demo/SOURCES.md](corpus/demo/SOURCES.md)。
- 本项目的论文生成器会产出一份**研究草稿**。正式发表、教学评估或任何对外报告前，请由人类研究者核查方法、数据、引用与解释。

---

## English overview

**Author Persona Lab** turns a multi-author corpus into a reproducible, publication-style research paper draft on *textual persona profiles*. It segments each work, extracts 28 structural, lexical and psycholinguistic features, maps 18 of them onto five Big-Five-inspired dimensions with explicit a-priori weights, and reports bootstrap confidence intervals, rank stability, a segment-level PERMANOVA, pairwise profile distances and distinctive n-grams.

- **Zero runtime dependencies, no LLM, no API key.** Everything runs offline and deterministically from a fixed seed.
- **Inputs:** a directory of author folders containing `.txt`/`.md` works, or a JSON manifest with metadata. See [docs/corpus_format.md](docs/corpus_format.md).
- **Outputs:** `paper.md`, self-contained `paper.html`, optional `paper.pdf`, three SVG figures, seven CSVs, `results.json`, and `references.bib` in the selected output directory.
- **Languages:** Chinese and English corpora and papers.
- **Scope:** profiles describe an *implied author* constructed from the corpus, not the real person's personality. The weights are exploratory, the indices are relative only to the current corpus, and results must not be used for psychological diagnosis, hiring, surveillance or other decisions about individuals.

Quick start:

```bash
python -m author_persona analyze --corpus corpus/demo --out out/demo --pdf
python -m unittest discover -s tests -v
```

or after `python -m pip install -e .`:

```bash
persona-paper analyze --corpus corpus/demo --out out/demo
```

Read the full methodology in [docs/methodology.md](docs/methodology.md), the ethical boundaries in [ETHICS.md](ETHICS.md), and the generated demo paper in [examples/demo_output/paper.md](examples/demo_output/paper.md) or [paper.pdf](examples/demo_output/paper.pdf).
