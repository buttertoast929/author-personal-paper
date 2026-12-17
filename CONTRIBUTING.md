# 参与贡献

感谢你愿意改进 Author Persona Lab。项目优先考虑：**透明、可复现、零运行依赖、谨慎措辞**。在提交之前，请阅读 [ETHICS.md](ETHICS.md) 与 [docs/methodology.md](docs/methodology.md)。

## 开发环境

- Python 3.10 或更高版本。
- 运行时不依赖第三方库；测试也只使用标准库。
- 常用命令：

```bash
python -m unittest discover -s tests -v
python -m author_persona validate --corpus corpus/demo
python -m author_persona analyze --corpus corpus/demo --out build/demo_output --pdf
```

- 不需要 Node.js、数据库或外部 API。`--pdf` 仅可选地调用本机 Edge/Chrome/Chromium。

## 代码约定

- 使用 `from __future__ import annotations`；保持 Python 3.10+ 兼容。
- 新增依赖需要充分理由；运行时必须保持零第三方依赖。**不要**引入需要网络、API Key 或大型模型的功能作为默认路径。
- 保留类型标注与解释“为什么这样做”的注释，尤其是权重、方向、统计假设和不确定性范围。
- 不要为了“让结果显著”而调整权重、词典或默认参数。若默认值改变，需说明理由并更新示例输出。
- 所有用户可见文本（模板、README、说明、错误信息）都应准确、克制，避免把画像说成诊断。
- 不要用 `print` 调试库代码；命令行输出集中在 `cli.py`。

## 测试

- 每次改动都请运行 `python -m unittest discover -s tests -v`。
- 涉及统计、词典或序列化的改动，请添加或更新测试。
- 测试不应该需要联网、浏览器或真实的外部语料；使用 `tests/__init__.py` 里的合成语料辅助函数。
- Windows 上如果 Python 的临时目录清理出现权限问题，可在一个你有完全控制权的目录中运行测试，或先在普通终端中重试；CI 使用 Linux 环境。

## 添加或修改词典

1. 在 `author_persona/lexicons.py` 的对应类别中添加词条。
2. 类别之间必须互不重叠；重复词条会在导入时触发 `validate_lexicons()` 错误。
3. 如果中文词条会与停用词冲突，需同时调整 `ZH_STOP_TERMS` 并说明原因。
4. 词典不是专有资源的复制品：不要复制 LIWC 或任何受版权/许可限制的词典内容。可以参考公开的心理学概念，但请用自己的语言、例子和词表实现。
5. 添加至少一个覆盖新词条的单元测试；如果新词条代表新的语义现象，考虑补充文档。

## 添加特征

1. 在 `author_persona/features.py` 的 `FeatureSpec` 中定义键、中文/英文标签、分组、单位和说明；在 `extract_segment_features` 中实现计算。
2. 如果特征进入维度，在 `author_persona/rubrics.py` 中添加 `RubricComponent`，并确保同一维度内权重之和为 1。
3. 更新 `docs/methodology.md`、`README.md` 的必要内容。
4. 运行测试并重新生成 `examples/demo_output`；把生成方法的改变写进提交说明。

## 添加维度

- 当前雷达图按五个维度布局。添加第六维会同时要求更新 `figures.radar_svg` 的轴布局、表格列数与测试；请先开 issue 描述设计。
- 维度必须包含 `zh_name`、`en_name`、说明、组成权重和解释文案；中英文论文生成器都应支持。
- 新维度必须有可辩护的理论依据，同时在论文中保留“探索性、未校准”的限定。

## 修改统计方法

- 说明估计目标（段落抽样、作者抽样、作品层聚类还是量尺选择）、假设与局限。
- 同时更新 `docs/methodology.md`、论文方法段、`results.json` 的字段和测试。
- 保留 `seed` 对结果的确定性。Bootstrap 与置换的随机数流应分别由固定种子派生，避免一个参数变化影响另一个检验的随机序列。

## 修改论文模板

- 中英文论文的产品应保持结构对应：摘要、引言、相关工作、数据与方法、结果、讨论、局限、结论、附录、参考文献。
- 不要添加未经核实的引用或断言。参考文献元数据请用 Crossref/OpenAlex 或出版方页面核对，并更新 `references.py`。
- HTML 必须保持自包含（内联 CSS/SVG，不引用外部字体、脚本或图片）。
- 修改 CSS 时尽量在桌面和窄屏（约 390px 宽）各检查一次；打印版式使用 A4。

## 示例输出

`examples/demo_output/` 是可运行的展示，不是 CI 的临时产物。若你的改动会影响结果，请用默认参数重新生成：

```bash
python -m author_persona analyze --corpus corpus/demo --out examples/demo_output --pdf
```

如果本机没有浏览器，可以不使用 `--pdf`，但请说明示例 PDF 未更新。默认参数为：`seed=42`、`segment-size=220`、`bootstrap=400`、`permutations=999`。

## 提交信息与 PR 检查清单

- 提交信息使用祈使句，说明“为什么”而不只是“改了什么”。
- 一个 PR 尽量聚焦一件事；如包含多个不相关改动，请拆分。
- PR 描述中写明：改动目的、对结果/论文的影响、是否改变示例输出、运行过的测试。
- 检查清单：
  - [ ] 测试通过（`python -m unittest discover -s tests -v`）
  - [ ] `docs/` 和 README 已按需更新
  - [ ] 未引入第三方运行时依赖
  - [ ] 没有提交未授权的全文、个人数据或密钥
  - [ ] 没有把画像结论写成诊断或对真实个人的断言
  - [ ] 若改变了示例输出，已提交更新后的 `examples/demo_output/`（如包含 PDF，请确认已重新生成）

## 发布流程（维护者）

1. 更新 `author_persona/_version.py` 与 `pyproject.toml` 的版本号（及 `CITATION.cff`）。
2. 重新生成示例输出与预览图。
3. 在干净环境中运行测试。
4. 打 tag 并发布 GitHub Release；在 release notes 中说明方法或默认参数的变更。
