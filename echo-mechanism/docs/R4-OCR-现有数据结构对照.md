# R4-OCR · 墨河计划与 Echo Mechanism 数据结构对照

日期：2026-12-20。只读分析；路径占位符：`<MOH_ROOT>`=墨河计划存储处理程序目录，`<OCR_PROOF>`=`<MOH_ROOT>\ocr_proof`，`<OCR_DATA>`=`<OCR_PROOF>\data`，`<ECHO>`=`echo-mechanism`。

核对基线：远程 main `03391670a9eb27cae60805d2598092245b2e54e7`（含 R1.1）与当前运行中的 R3 体验分支相关导入/模型/工作台代码；两者在 OCR 导入、页面模型、校对模型、前端 OCR 空态上同一实现。没有读取或使用任何真实正文进行本对照；Echo 侧只读代码，墨河侧只读文件结构和统计。

## 1. 墨河计划侧（来源）

### 1.1 活动 OCR 结果 `<OCR_DATA>\pages\<page>.json`

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `page_id` | string | 页面业务编号；当前 98/98 与文件名 stem 相同；可含中文、无空格/点号，长度3–8（全部98）；报告不列举私人编号 |
| `image` | string | 页图文件名；98/98 指向 `data/images` 中实际文件；扩展名真实页 `.jpeg`、demo `.png` |
| `source` | string | `json`（真实93）、`demo`（演示3）、`image-only`（无文本2）；不是模型名 |
| `blocks[]` | array | 真实327 blocks：`id,bbox,bbox_approx,text`；演示12 blocks：另有 `conf,raw_qwen,raw_glm`；真实 blocks 没有 raw_qwen/raw_glm |
| `merged_text` | string | 原始识别整页合并文本；96页非空、2页空（image-only 无 blocks） |
| `meta` | object | 真实页 `{}`；演示页含 author/page_type/auth_level；是数据元信息，不是授权事实 |
| `raw_qwen`/`raw_glm`（block内） | string | 两份识别文本线索，仅3个 demo 页有；真实活动页0；不属于当前数据库 |

### 1.2 人工校对 `<OCR_DATA>\annotations\<page>.json`

| 字段 | 类型/取值 | 说明 |
| --- | --- | --- |
| `page_id` | string | 95个；均与 activity pages 对应，无孤立文件 |
| `text` | string | 人工校对文本；93非空，2空（image-only）；**不是 OCR 原文** |
| `status` | `done` | 95全部 done；代码支持 saved/doubt/done |
| `meta` | object | `author,date,page_type,auth_level,sensitive,note`；95全部 date 有值（含“未知”文本等）；sensitive/note 95条全空 |
| `updated_at` | datetime string | 校对更新时间 |

### 1.3 校对归档快照 `<OCR_DATA>\archives\batch_*\page_id.json`

- 2 批（batch_001 121、batch_002 8），共 **129** 个唯一 page_id，每个 page_id 只有 1 份快照。
- 字段：`page_id, archived_at, kind="bundle", status="done", meta, image, text`。
- **只有校对后文本 `text` 和元数据，没有 `blocks`，没有 `raw_qwen/raw_glm`**；不是 OCR 原始输出。
- 本批10页 `木一1..木一10` 只出现在这里（batch_001），**不在**活动 `data/pages`、`data/annotations`、`data/images` 或 `archive.db` 的 `pages` 中。

### 1.4 SQLite `<OCR_DATA>\archive.db`

- `pages` 95条（真实活动页；非98）：字段含 `page_id,image,source,author,date,page_type,auth_level,sensitive,note,status,updated_at,merged_text,final_text,indexed_at`。
- `segments` 1567条、distinct page 93：`id,page_id,seg_index,block_id,bbox,raw_qwen,raw_glm,merged,final`。
- `segments_fts`（FTS5 trigram）1567条；`meta` 表仅 `fts_tokenizer`。
- 实测：`pages.merged_text` 非空93，`final_text`非空93；`segments.merged`非空327（对应源 blocks），`final`非空1567（人工文本分段）；`segments.raw_qwen/raw_glm` 非空均 **0**。即 DB 是校对检索库，不是多版本 OCR 引擎库。

### 1.5 路径/编号规律

- 预处理 `page_id = input_path.stem`（保留中文和数字、去掉扩展名）；页/分区：`pages/<page_id>.png`、`regions/<page_id>/<page_id>_rNN.png`（NN 从01，`region_source` automatic/manual/full_page，默认 `--max-regions 4`）。
- 人工校对导入 `page_id = prefix + img.stem`（`safe_id` 把空白/文件系统特殊字符换 `_`）；其 JSON `page_id` 显式值优先。
- 墨河 `page_id` 与 Echo manifest `page_id` 必须相同；**墨河 `data/pages` 是原始结果库，`ocr_proof/pages` 是 Streamlit 脚本目录，同名不同义**（本问题关键）。

## 2. Echo Mechanism 当前实现

### 2.1 导入表单与请求

- 前端 `ArchiveImportView.vue`：字段 **OCR 校对数据目录（可选）**（`ocr_data_dir`），placeholder 示例 `D:\虚构资料\ocr_proof`。帮助文字当前写“可填 `ocr_proof` 或 `ocr_proof\data`，按 page_id 匹配 pages 与 annotations；没有就留空。”——**对普通 ocr_proof 结构成立，对墨河这种 `ocr_proof/pages` 也是 Streamlit 脚本目录的结构不成立**（见 §3）。
- API 预览/导入请求字段：`manifest_path`（必需）、`output_dir`（必需）、`input_dir`（可选覆盖）、`ocr_data_dir`（可选）；服务文件 `backend/app/services/archive_import.py`。

### 2.2 OCR 目录解析优先级（实际代码）

`_prepare_manifest_context`：

1. `supplied = _resolve_existing_dir(request.ocr_data_dir)`；
2. **先**判断 `(supplied / "pages").is_dir()` → 直接把 `supplied` 当 data root；
3. **否则**才判断 `(supplied / "data" / "pages").is_dir()` → 用 `supplied / "data"`；
4. 二者都不是 → 422 “找不到 pages 子目录”。

所以：

- 对于墨河，传 **`<OCR_PROOF>`** 会命中第2条：`<OCR_PROOF>\pages` 存在，但里面是两个 Streamlit `.py` 脚本，`_load_ocr_json_dir` 只读 `*.json` → **empty OCR index**，不会报错。
- 传 **`<OCR_DATA>`** 会命中第2条：`<OCR_DATA>\pages` 存在（98个JSON）→ 正确 data root。
- 传 `<OCR_DATA>\pages` 会失败（该目录下没有 `pages` 子目录）→ 422。
- `ocr_data_dir` 留空则 `ocr_index=None`；导入页面无 OCR 原始文本，也不会补写。

### 2.3 Echo 读取的字段（导入当时）

- 原始文本索引：`<data_root>\pages\*.json` → 以 JSON 顶层 `page_id`（缺省用文件 stem）为键；不是按图片文件名、不是按 `image` 字段、不是按扩展名。
- 人工校对索引：`<data_root>\annotations\*.json` → 同一 `page_id` 为键。
- 归档校对后备：`<data_root>\archives\<batch>*\*.json` 扁平扫描，按 `page_id` 取得（同名时活动 annotations 优先；多个归档批次按目录排序后者覆盖）；**只进入 annotations/proofread，不进入 raw OCR**。
- 无模糊匹配、无前后缀自动拼接、无大小写/全半角/去扩展名/去序号归一化；两边 `page_id` 都只做首尾空白裁剪。
- 扩展名：Echo 对 OCR JSON 只认 `.json`（要求同目录有 `pages`）；不要求 JSON 里的 `image` 与 processed 文件名一致。墨河真实 `.jpeg`、预处理输出 `.png` 的差异不会直接导致 OCR JSON 失效（但图像文件仍须各自路径存在）。
- 中文：Python Path/UTF-8(-sig) JSON 支持中文 `page_id`/文件名；本次当前 Echo 已成功导入 `木一1..10`（10页，证明中文文件名/ID可导入）；活动墨河有95个中文 page_id，结构可读。前端编码不是本次失败原因。

### 2.4 Echo 数据模型

| Echo 对象/字段 | 类型/约束 | 与墨河的关系 |
| --- | --- | --- |
| `archive_sources` | 每次导入批次；含 `manifest_path,input_dir,output_dir,ocr_data_dir,manifest_pages,imported_pages,duplicate_pages,failed_pages` | 记录实际传入的 OCR 目录（本次为 `<OCR_PROOF>`，被解析后存成该值）；后续可据此诊断 |
| `archive_pages.page_id` | string(≤200)，非空；**普通索引，不是唯一键** | 对应 manifest `page_id`；多次 manifest 版本可出现相同 page_id 的新记录 |
| `archive_pages.content_fingerprint` | 64位 SHA-256，**唯一** | 由页面计划规范化 JSON（含图/分区/OCR/校对文本全部）计算；同指纹跳过为 duplicate |
| `archive_pages.proofread_status` | missing/draft/needs_review/done | 没有 OCR/校对文本时 `missing`；本次10页都是 missing |
| `archive_text_versions` | `archive_page_id,kind,text,blocks,engine,external_status,upstream_updated_at,created_at`；唯一 `(archive_page_id,kind)` | `kind` 仅 `ocr_raw` / `manual_proofread` 各最多1条。本次10页两 kind均0条 |
| `archive_proofread_revisions` | `version_no,status,text,notes,uncertain_marks,created_by...,restored_from...` | 人工校对工作台版本链；本次10页0条；它不能存 OCR 原始文本 |
| `archive_files` | role original/page/region, ordinal, storage_key… | 本次10页：每页 original+page，9页×1region+1页×3region，共32文件；图片存在不等于 OCR 文本存在 |

### 2.5 墨河字段 → Echo 导入转换

| 来源（墨河） | Echo 落点 | 转换/限制 |
| --- | --- | --- |
| `data/pages/<id>.json` 顶层 `page_id` | 匹配 manifest `page_id` | 完全同字串才命中；未命中的页不产生 OCR_RAW，也不令导入失败 |
| `merged_text` | `archive_text_versions.text`（kind=ocr_raw） | 缺失或非 string 才会作为页面 OCR 错误；`None` 不是合法 raw |
| `blocks` | `archive_text_versions.blocks` | JSON 原样（限制为 list；真实 blocks 保留 `id/bbox/bbox_approx/text`；若 block 带 `raw_qwen/raw_glm/conf` 也留在 JSON 里，但前端 OCR 工作台主要展示 merged_text） |
| `source`（顶层） | `engine`（截100字符） | `json`/`demo`/`image-only` 等只是来源字符串；不证明用了哪个模型 |
| `data/annotations/<id>.json` `text` | `manual_proofread`及 v1 校对版本（导入时） | 人工校对，不作为 OCR 原文；不能替代 raw OCR |
| `annotations.status` → `proofread_status` | done→done；doubt→needs_review；saved→draft；未知→draft | 状态仅是校对状态，不自动审核/授权 |
| `annotations.meta.date` | 页面历史日期 precision/year/month/day | 仅 `YYYY`/`YYYY-MM`/`YYYY-MM-DD`/空/`unknown`/`不详` 可解析；`None`→unknown；非法会报 OCR 错误 |
| `annotations.meta.auth_level` | `upstream_auth_label`（仅上游文字，≤64） | **只是标签，不等于 Echo 的授权记录** |
| `archives/batch_*/<id>.json` | annotations 后备（无活动 annotation 时） | `text`→manual_proofread，`engine=ocr_proof_archive`，`upstream_updated_at`取 `archived_at`；`status/date/auth_level`同上；**无 blocks，无 raw_qwen/raw_glm** |
| `data/images`、`data/archive.db`、`data/config.json`、`archives/index.json` | Echo **不读** | 图片以 manifest/preproc 的输入、输出、分区为准；审计/导出库不进入 Echo 导入 |

### 2.6 Echo 当前没有的能力（与结构直接相关）

- 没有“为已有 `archive_page_id` 导入/追加 OCR 原始文本”的 API 或 UI；`/api/v1/admin/archive` 只有导入预览/确认、页面/文件读取、人工校对 drafts/submit/restore、条目/审核授权/原声相关接口。`archive_text_versions` 由导入服务内部创建，没有写 OCR_RAW 的公开端点。
- 没有“识别本页/本分区/识别全书/重新识别”的接口、任务表、模型适配器或识别历史表；当前 `archive_text_versions` 的 `(archive_page_id,kind)` 唯一约束本身也只能存一条 `ocr_raw`，要做多次重新识别需新增“识别批次/运行历史”模型，而不是覆盖旧原文。
- `proofread` 工作台能打开无 OCR 页并手写提交，但不会把人工文本写回 `ocr_raw`（这是防止“人工冒充 OCR”的明确设计；本次前端空态文案与数据库事实一致，不是前端漏显示）。

## 3. 当前 10 页的匹配结果（元数据）

只读快照（2026-12-20 上午）：运行中的 R3 模式 A 独立库中：

- `archive_sources` 1 条：`imported_pages=10, duplicate_pages=0, failed_pages=0`；记录的 `ocr_data_dir` = **`<OCR_PROOF>`**（不是 `<OCR_DATA>`）。
- `archive_pages` 10 条：`page_id` 为 `木一1..木一10`，对应 `source_file` 为 `木一1.jpg..木一10.jpg`（用户截图的 `木一9.jpg` 对应 `木一9`）；`proofread_status=missing`、`review_status=pending`、`authorization_status=missing`；每页 original+page 图都存在，共32个档案文件。
- `archive_text_versions` **0 条**（没有 `ocr_raw`，也没有 `manual_proofread`）；`archive_proofread_revisions` **0**；`archive_import_failures` **0**；没有 OCR/校对/条目/审核/授权记录（当前该库另有1个 collection（这10页已入）、1个用户自建 origin，不是 OCR 来源）。
- 墨河 `<OCR_PROOF>\data\pages` 活动98个 page_id 中 **0 个**属于 `木一1..木一10`；annotations 95个中0；`data/images` 中0；`archive.db.pages` 中0。
- `<OCR_PROOF>\data\archives\batch_001` 中有 **10 个** `木一1..木一10` 的校对归档快照（kind=bundle,done,只有最终校对 text，无 blocks/raw_qwen/raw_glm）。
- 结论：源库没有存下 OCR_RAW；无法从现有 snapshot 补出 raw OCR。详见 `R4-OCR-当前档案缺失原因.md`。

## 4. 兼容性结论

| 关注点 | 当前结论 |
| --- | --- |
| Echo 是否已支持 ocr_proof 目录 | 是，**但只兼容 `ocr_proof` 下直接有 pages JSON，或 `ocr_proof\data` 这种真实数据目录**；墨河同时有 `ocr_proof\pages` 源码目录，必须填 `…\ocr_proof\data` 才能命中 |
| 应当填 ocr_proof 还是 data | 墨河：填 **`<OCR_PROOF>\data`**；填 `<OCR_PROOF>` 会被 Streamlit `pages` 脚本目录抢判为数据根 |
| 自动搜索/手动 | 不自动搜索；必须管理员在“OCR 校对数据目录”手动填写（可选留空→无 OCR） |
| OCR↔扫描页关联 | `manifest.page_id == OCR JSON.page_id`（以及 annotations/archives 同名键）；不是按 image 文件名/扩展名/扫描像素哈希 |
| 是否依赖 page_id 完全相同 | 是，逐字完全相同（两端仅 strip 空白）；无模糊/别名/前缀/后缀规则 |
| 中文文件名 | Echo 与墨河都可读；当前10页已成功导入证明路径与 PNG/JPEG 中文文件名可处理；不是本次原因 |
| 扩展名 | OCR JSON 路径只读 `.json`；图像 `.jpeg/.png` 差异不影响按 page_id 匹配；但图像文件内容/路径必须各自有效 |
| 图片处理前后编号变化 | preproc `page_id=原图 stem`；如果后来改名/加前缀，两边必须同步；当前10页的 manifest 与 OCR 档案一致（都是木一1..10），不是编号不匹配；问题是无活动 OCR 记录且目录传错层 |
| 已导入页追加 OCR | **当前不支持**；见原因文档重复/原指纹分析 |
| 重复检测是否会挡补充 | 同 manifest 加 OCR 会改变含 OCR 的内容指纹，旧页仍无文本；计划新指纹不在 existing_fingerprints，但同 manifest 已有同名 page_id → `page_changed_without_manifest_change`，不会追加。重新生成 manifest 可能另建一个同名 page_id 的新记录，旧记录仍不变（现有测试明确“新版本追加、旧版保留”），不是原地补录。 |
| 原 OCR 能否直接载入编辑器 | 若历史 OCR 原文已在导入时匹配进 `archive_text_versions ocr_raw`，`/proofreading` 工作台直接返回；但对于当前10页库内无任何文本版本，只能人工录入，不能凭空载入 |

## 5. 对照样例（全部脱敏）

墨河：

```json
{
  "page_id": "<PAGE_ID>",
  "image": "<PAGE_ID>.jpeg",
  "source": "json",
  "blocks": [{"id": "b1", "bbox": [0, 0, 1, 1], "bbox_approx": true, "text": "<省略>"}],
  "merged_text": "<省略>",
  "meta": {}
}
```

Echo 导入后（有匹配 OCR 时）：

```json
{
  "archive_pages": {"page_id": "<PAGE_ID>", "proofread_status": "done"},
  "archive_text_versions": [
    {"kind": "ocr_raw", "text": "<merged_text 原值>", "blocks": "<blocks 原 JSON>"},
    {"kind": "manual_proofread", "text": "<annotations.text>", "engine": null}
  ]
}
```

实际当前10页：以上 `archive_text_versions` 数组为空；`archive_pages.proofread_status` 为 `missing`。人工校对文本只能另建 `archive_proofread_revisions`，不会成为 `ocr_raw`。
