# R4-OCR · 当前 10 页档案没有 OCR 的原因

调查日期：2026-12-20（Asia/Shanghai）。只读调查，没有修改任何数据库、档案或墨河文件。
路径占位符：`<MOH_ROOT>`=墨河计划存储处理程序目录，`<OCR_PROOF>`=`<MOH_ROOT>\ocr_proof`，`<OCR_DATA>`=`<OCR_PROOF>\data`，`<ECHO_DEMO_A_DB>`=R3 体验模式 A 当前独立数据库（实际路径也以本机 runtime 为准，不写入 Git 文档）。

## 1. 先给结论

**主要原因归 H：导入时 OCR 目录填了 `<OCR_PROOF>`（上移了一层），而不是 `<OCR_DATA>`；同时此目录下恰好有一个名为 `pages` 的 Streamlit 源码目录，Echo 的目录解析优先把 `<OCR_PROOF>` 当数据根，只找 `*.json` 得到零条 OCR。于是导入成功但 10 页都没有保存 OCR_RAW 或人工校对版本。**

更具体地说，这是三层叠加：

1. **路径层级错误（直接原因）**：R3 模式 A 的 `archive_sources.ocr_data_dir` 记录是 `<OCR_PROOF>`，不是 `<OCR_DATA>`。
2. **目录歧义处理缺陷（Echo 侧应修）**：Echo 先检查 `supplied/pages` 是否存在，再检查 `supplied/data/pages`。墨河的 `<OCR_PROOF>\pages` 是 Streamlit 脚本目录（两个 `.py`，没有 `.json`），却先被当作 OCR pages 根；`_load_ocr_json_dir` 扫描 `*.json` 为空，不报错。`<OCR_PROOF>\data\pages` 的 98 个 JSON 根本未被读取。
3. **该批对应的原始 OCR 文本在允许的墨河活动数据目录里也不存在（第二层原因）**：就算改填 `<OCR_DATA>`，`data/pages` 的 98 个 page_id 也不含 `木一1..木一10`；非演示活动页只有 95 个（93 有文本 +2 仅图片），无 `木一` 前缀。`data/annotations` 同样没有。只有 `data/archives/batch_001` 有这 10 页的**校对归档快照**（最终校对文本，不是 OCR 原始文本）。因此“改输入框再点一次”最多可能读到校对快照（且已有页仍不支持追加），**不可能凭空找回 OCR 原文**。

归类时的排除：

- **不是 B（OCR 已跑但导入时没填目录）**：`archive_sources.ocr_data_dir` 确实填了，非空；只是填到了错误的父目录。
- **不是 G（数据库有 OCR 但前端不显示）**：`archive_text_versions` 和 `archive_proofread_revisions` 均为 0；页面详情 API 只能返回空；前端“这页没有 OCR 原始记录；不会用人工文本冒充 OCR 原文，也不会自动补写”是与数据库一致的诚实空态，不是渲染漏掉。
- **不是初次导入时的 E（重复检测挡住）**：本次 `imported_pages=10, duplicate_pages=0, failed_pages=0`，10页是首次新增，不是被去重跳过。
- **不是 C（已有 OCR 数据 page_id 轻微不匹配）**：`木一1..10` 在允许的 `<OCR_DATA>\pages`/annotations/images/DB 中连 0 条都没有；不是大小写/汉字编码/扩展名差异。活动其他 page_id 的中文名/编号格式与 manifest 同规则，Echo 中文兼容也已被本次10页成功导入所证明。
- **不是 D（普通 OCR JSON 格式与 Echo 不兼容）**：Echo 解析器支持墨河 `merged_text`/`blocks`/`page_id` 的 JSON 结构（只要求 merged_text 为 string；blocks 为 list）；问题是这些 JSON 没被解析器读到。真正要修的是目录解析/提示（见方案）。
- **也不是通过删除重导就能立即解决**：原始 OCR 记录缺失；并且当前 Echo 不支持给已有页面追加 OCR 文本，直接重导不会更新现有10页（见 §4）。`A 从未执行过 OCR`：不能确定；可访问目录只证明没有“保存下来的原始 OCR 活动记录”，但归档中有这10页的人工校对快照，说明此前做过资料整理/校对；是否曾用模型识别、结果存在他处，现有证据不足以断定。

## 2. 只读证据

### 2.1 当前运行/读取的档案库状态

读取对象为 R3 模式 A 的独立库（不是正式数据库/真实资料库；默认 `echo-mechanism\data\echo-mechanism.db` 未动）。快照时该库被项目所有者实际使用，读取为 SQLite `mode=ro`。

| 检查项 | 实际值 |
| --- | ---: |
| `archive_sources` | 1 条 |
| 导入配置的 `ocr_data_dir` | **`<OCR_PROOF>`**（非 `<OCR_DATA>`） |
| `manifest_pages` / `imported_pages` / `duplicate_pages` / `failed_pages` | 10 / 10 / 0 / 0 |
| `archive_pages` | **10** |
| 页面 `page_id` | `木一1`…`木一10` |
| `source_file` | `木一1.jpg`…`木一10.jpg`（截图 `木一9.jpg` 对应 `木一9`） |
| 页面 `original`/`page` 图片 | 每页都有；另9页各1个 region、1页3个 region，共32个 archive_files |
| `proofread_status` | 10 页全部 `missing` |
| `review_status` / `authorization_status` | 10 页全部 `pending` / `missing`（尚未进入后续治理） |
| `archive_text_versions`：`ocr_raw` | **0** |
| `archive_text_versions`：`manual_proofread` | **0** |
| `archive_proofread_revisions` | **0** |
| `archive_import_failures` | **0**（没有任何导入错误提示） |
| 当前库里的 collection | 1 个，10页已归入（说明后续可继续使用；不能靠删除该 collection 或重导修复已有页 OCR） |
| 当前库里的 origins | 1 个用户直接创建的 origin；不是 OCR 来源、不影响本结论 |

### 2.2 墨河 `<OCR_PROOF>\data` 的匹配结果（只比较编号/计数，不读正文）

| 位置 | 总数 | 与 `木一1..木一10` 匹配 |
| --- | ---: | ---: |
| `data/pages` 活页 OCR JSON | 98（3 demo +95 真实） | **0** |
| `data/annotations` 人工校对 | 95 | **0** |
| `data/images` | 98 | **0**（无含木一文件名的图） |
| `data/archive.db` 的 `pages` | 95 | **0** |
| `data/archives/batch_001` 校对快照 | 121（其中木一10） | **10**（仅校对文本） |
| `data/archives/batch_002` | 8 | 0 |

墨河活动库合计：95 个真实/非演示页中 93 个有 merged 文本、2 个 image-only 无文本；有 annotations 95（done）；archives 129（每个 page_id 1 份）。**没有“木一原始 OCR 保存在 data/pages 但编号不同”的迹象**；只有10份归档校对快照与这10个编号完全一致。

### 2.3 为什么 `<OCR_PROOF>` 会被读成“有 pages、但 0 个 JSON”

Echo `backend/app/services/archive_import.py` 的 `_prepare_manifest_context` 实际顺序：

```text
if (supplied / "pages").is_dir():        # 先
    data_root = supplied
elif (supplied / "data" / "pages").is_dir():
    data_root = supplied / "data"
else:
    422 找不到 pages 子目录
```

墨河目录：

- `<OCR_PROOF>\pages\` 存在 → 是 **Streamlit 多页脚本目录**，只有 `.py`（没有 `.json`）；
- `<OCR_PROOF>\data\pages\` 才是 JSON 数据目录（98）。

传入 `<OCR_PROOF>` → `data_root=<OCR_PROOF>` → `_load_ocr_json_dir(<OCR_PROOF>\pages)` 只 glob `*.json`，得到 `{}`；`annotations`/`archives` 也是照 `<OCR_PROOF>\annotations`、`<OCR_PROOF>\archives` 找，均不存在 → 索引全空。因为传入了OCR目录且目录存在，不触发“没有 pages 子目录”的422；缺少匹配 OCR 不会让某页在导入计划里失败，所以 `_plan_valid_page` 生成 `texts=[]`，页面成功导入、`failed_pages=0`、`archive_text_versions=0`。

### 2.4 输入框帮助文字也有现实冲突

前端 `ArchiveImportView.vue` 和 API 的提示都写“可填 `ocr_proof` 或 `ocr_proof\data`”；对普通目录结构这句话通常成立，但墨河同时存在 Streamlit `pages` 目录和真实数据 `data/pages` 目录，**填父目录 `ocr_proof` 在本项目会得到静默空 OCR**。这是需要修复的用户体验/匹配缺陷，不是项目所有者操作错误怪用户。

### 2.5 即使填对目录，这10页的 raw OCR 仍没有

允许目录的活动 `data/pages` 中没有木一10页；`data/annotations`也没有；只有：

- `data/archives/batch_001/木一1.json`…`木一10.json`：`kind=bundle,status=done,archived_at,meta,image,text`；
- 每个快照只有人工校对后的文本（无 `blocks`、无 `raw_qwen`/`raw_glm`、无原图）。

若这些归档在**新导入**时从正确 `<OCR_DATA>` 被读取，Echo 的 `_load_ocr_archive_snapshots` 会把它当 annotation 后备，生成 `manual_proofread` 初始校对文本（engine=`ocr_proof_archive`，历史日期按 meta.date 解析；本批 meta.date 为 None → unknown）——**不是 `ocr_raw`**。当前已导入的10页没有任何追加接口，不能直接套用这一行为。

## 3. 对能否直接补充的判断

1. **原始 OCR 文本（ocr_raw）**：在授权目录中找不到这10页的 raw 记录；当前无 API 可把它写到已有 page 上。**不能直接补充**。需要先找到/重新产生原始 OCR 结果（或确认哪些历史输出还在外部平台），并做正式“补录到已有页”的能力。
2. **归档校对文本（manual_proofread 初始稿）**：已有10份可用的冻结校对快照；它们可以在新导入时作为校对初稿（不是 OCR raw）。但对当前已导入10页，**当前代码同样没有追加/导入校对初稿到已有页的接口**，故当前也不能直接补进这10页；只能先手工通过校对工作台提交（会进 `archive_proofread_revisions`，但仍没有 ocr_raw）。若后续开发补录能力，这10份快照可优先用于“载入人工校对编辑器”。
3. **重新运行 OCR 程序**：若目标是“有 OCR 原始文本可校对”，在允许目录内没有可执行的识别程序，因此不能从这里直接重跑；需找到真正的外部识别入口/程序或提供原识别结果。若仅需“把这10页已有校对稿放进 Echo”，无需重跑 OCR（也用不到模型费用），但需要补录功能；当前只能人工粘贴/新建版本。

## 4. 为什么不能靠“重新导入同一批”给现有页补 OCR（代码分析，未对真实库执行）

- Echo 的 `content_fingerprint` 是对整个页面计划（包含 OCR raw、annotations/校对文本、文件哈希、元数据）计算的；最初导入无 OCR 的10页指纹与“带 OCR”的计划不同。
- 同一 manifest 未变化时，带 OCR 的计划：
  - `existing_fingerprints` 不匹配（旧指纹=无OCR）；
  - `same_manifest_pages` 能查到同 page_id（同一 manifest SHA 下旧页）→ 进入 `page_changed_without_manifest_change` failure（预览 `new_pages=0, duplicate_pages=0, failed_pages=10`；不会覆盖/追加旧页）。
- 若重新生成 manifest（哪怕只改描述导致 SHA 变化），同 page_id 新指纹会作为 **新 `archive_pages` 记录** 被导入（旧版保留；现有测试 `test_reimport_is_deduplicated_and_changed_manifest_creates_new_version` 明确这一点）。这不是“把 OCR 补到现有10页”：旧记录仍 missing/无 OCR，新记录是新 page 版本，还需要重新归入 collection/重建来源关系；可能造成同名 page_id 双记录与档案/审计混淆。**不要在真实库上靠删页重导或改 manifest 绕行。**
- 直接写 SQLite/手工塞 `archive_text_versions` 也会绕过正式审核/版本链和审计；本轮明确不做，未来也应走正式服务。

## 5. 对修复的验收建议（后续实现，不是本轮代码改动）

1. 修正 OCR 目录解析：如果传入目录同时有 `pages` 和 `data/pages`，应优先把含 JSON 的真正数据目录解析为 data root，或明确要求 `<OCR_DATA>` 并拒绝歧义目录；UI 帮助不再无条件说“可填 `ocr_proof`”而误导墨河用户。
2. 预览/导入时统计并明确显示“OCR 目录已读取：pages N、annotations M、archives K；匹配到本批 page_id 数、未匹配数”。若管理员填了 OCR 目录但一条未命中，必须给出显著警告/确认（或直接阻止），不能静默显示 0 错误完成。
3. 正式新增“给已有页面补录 OCR 原始文本 / 校对初稿”服务与界面：不删页、不改图片、不改 page_id；保留 raw OCR 原文 provenance；已有条目/审核/授权/collection 关系保持；需幂等/可回滚/审计。
4. 本批修复验收应看到：现有10页 `archive_text_versions` 出现 `ocr_raw`（仅当找到原始 OCR 且来源标注真实，不冒充）或明确“本批无 raw，只可导入归档校对”；`archive_proofread_revisions` 可载入初始校对稿；再打开校对工作台原始 OCR 区与人工文本区分清楚，管理审核/授权状态不自动变化。

## 6. 需要项目所有者补充以完成根因闭环

- 这10页的**原始 OCR 结果**现在在哪里（若曾生成）：原始模型输出 JSON/文本/导出包、所在目录，或说明当时如何得到；如没有保存，则确认需要重新 OCR。
- **真正的 OCR 调用程序/脚本**（生成 `data/pages` 的程序）路径与启动方式；本授权目录内没有它，不能继续猜。
- 可选：原始识别调用日志（只提供模型名、时间、请求参数结构/输出格式），**不要提供 API Key 或完整私人正文**；我们只需要字段/结构。
