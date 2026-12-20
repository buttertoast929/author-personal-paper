# R4-OCR · 墨河计划程序盘点（只读）

盘点日期：2026-12-20（Asia/Shanghai）
盘点范围：项目所有者明确提供的 **`<MOH_ROOT>`**（墨河计划存储处理程序目录）及其子目录；未扫描其他私人目录。
隐私约束：报告只保留程序结构、字段名、类型、编号模式与记录数量；不含任何私人手写正文、私人图片、真实姓名、凭据或本机私人绝对路径。所有路径以占位符表示。

占位符：

- `<MOH_ROOT>`：所有者提供的墨河计划存储处理程序目录
- `<OCR_PROOF>`：`<MOH_ROOT>\ocr_proof`
- `<OCR_DATA>`：`<OCR_PROOF>\data`
- `<ECHO>`：Git 仓库中的 `echo-mechanism`

## 1. 访问结果与目录树（脱敏）

**访问成功。** 指定目录在本次沙箱内可读；仅做了目录枚举、元数据统计、代码/提示词文档只读分析、JSON/SQLite 只读查询。没有运行墨河程序、没有写任何文件，也没有调用任何模型 API。

```text
<MOH_ROOT>/
├─ ocr_proof/                           ← OCR 人工校对/导入/导出/归档程序（Streamlit）
│  ├─ app.py                           主校对界面（约 672 行）
│  ├─ apply_exported_status.py         批量打“已导出”状态补丁（约 220 行）
│  ├─ archive.py                       校对快照归档/恢复
│  ├─ export.py                        命令行导出/入库/检索入口
│  ├─ import_pages.py                  图片+OCR文本导入（可导入 qwen/glm 双份文本）
│  ├─ make_demo_data.py                生成 3 页演示校对数据
│  ├─ pdf_export.py                    PDF/HTML 导出
│  ├─ pipeline.py                      SQLite、FTS5 检索、Markdown/ZIP/PDF 导出
│  ├─ README.md                        工具说明（98 行）
│  ├─ requirements.txt                 streamlit/pillow/plotly/reportlab
│  ├─ pages/                           Streamlit 多页脚本（不是 OCR JSON 数据！）
│  │  ├─ 1_📥_导入.py
│  │  └─ 2_📤_导出与检索.py
│  ├─ __pycache__/                     （忽略）
│  └─ data/
│     ├─ config.json                   下拉选项：4个列表字段
│     ├─ archive.db                    SQLite（pages/segments/FTS5）
│     ├─ images/                       98（95 jpeg + 3 演示 png；私人文件名省略）
│     ├─ pages/                        98 个 OCR 结果 JSON（3 演示 +95 真实/非演示）
│     ├─ annotations/                  95 个人工校对 JSON
│     └─ archives/
│        ├─ index.json                  2 个批次、129 个已归档 page_id
│        ├─ batch_001/                  121 个校对快照 JSON（含本批木一10页）
│        └─ batch_002/                  8 个校对快照 JSON
├─ 预处理扫描文档/
│  ├─ 预处理扫描文档.py                  OpenCV 预处理 + manifest 生成（约 859 行）
│  └─ 预处理扫描文档.py.original-20261218.bak  旧备份
├─ archive_update.zip                   2 个当前程序文件 + 1 个页面脚本的补丁快照
├─ ocr_proof_v6.zip                     9 个校对工具旧快照文件
├─ 千问提示词.docx                       OCR 提示词/输出结构说明
└─ 神奇小咒语.docx                      本地启动/预处理命令草稿
```

**文件类型实计（不在忽略目录中的普通文件，含 data 数据文件）**：`.py` 11、`.md` 1、`.txt` 1、`.json` 324、`.db` 1、`.png` 3、`.jpeg` 95、`.zip` 2、`.docx` 2、`.bak` 1。
在**程序代码/说明**中未发现 `.bat`、`.ps1`、`.jsonl`、`.yaml`、`.toml`、`.html`、`.js`、`.vue`；`requirements.txt` 存在。没有发现 `.env`、API Key/Token/密码配置文件；`data/config.json` 只有下拉选项列表（authors 4项、page_types 8项、auth_levels 4项、sensitive_tags 7项），**不是模型或凭据配置**。没有发现虚拟环境目录（`.venv/venv/env/node_modules` 均无）。

## 2. `ocr_proof` 实际是什么

**结论：`ocr_proof` 是“OCR 人工校对 + 数据导入 + 校对记录/归档 + 导出”的 Streamlit 工具及其数据目录，不是 OCR 识别主程序，也不是“识别+校对一体化自动识别程序”。**

按题目的分类：**属于 B（OCR 人工校对程序）并包含 C（校对数据存储目录）；其余导入、归档、检索、导出均为校对后处理。**

- `app.py`：三栏人工校对界面（原图、可编辑文本、元数据）；读取 `data/pages` 中已有的 `merged_text` 预填编辑框，读取/保存 `data/annotations`；状态为 `saved` / `doubt` / `done`；可以导出 TXT/CSV/JSON/ZIP、从网页上传导入、OCR 结果合并、调用 `pipeline` 同步数据库。
- `import_pages.py`：把**已有的**图片和 OCR 文本文件导入 `data/images`/`data/pages`。支持 `X.png + X.txt`、`X.png + X.qwen.txt + X.glm.txt`（逐行对齐合并，分歧用 `⟦qwen/glm⟧` 标记，原文进 `raw_qwen`/`raw_glm`）、`X.png + X.json`、仅图片留空。它是“导入外部 OCR 结果”，不产生 OCR。
- `pipeline.py`/`export.py`/`archive.py`/`pdf_export.py`/`pages/2_导出与检索.py`：入库、FTS5 检索、Markdown/ZIP/PDF 导出、冻结校对快照。`pipeline.py` 里的 `subprocess` 只用于本机 `git` 提交；**没有网络/模型调用**。
- `make_demo_data.py`：生成 3 页演示校对数据；不是识别程序。
- 两个 zip 是校对工具旧源码快照，不是额外的 OCR 引擎：`archive_update.zip` 内 3 个文件：其中 `ocr_proof/archive.py`、`pdf_export.py` 与当前文件相同，`pages/2_...py` 与当前相同；`ocr_proof_v6.zip` 内 9 个文件，除 `pages/2_...py` 为较旧版本外其余与当前相同。没有新增识别调用代码。

## 3. 真正负责图片识别的程序在哪里

**在本次明确授权的 `<MOH_ROOT>` 及其所有子目录内，未找到真正的 OCR 识别主程序、模型 API 调用程序、识别批量执行器或本地模型加载器。**

证据：

- 对 `<OCR_PROOF>` 的 10 个 `.py`（含 `pages` 子目录）及 `<MOH_ROOT>\预处理扫描文档` 的 1 个 `.py` 做了导入/关键词扫描：未发现 `requests`、`httpx`、`urllib.request`、`openai`、`dashscope`、`zhipu`/`bigmodel`、Anthropic、SDK 或任何 API Key/Token 调用；`imports` 仅标准库、Pillow、OpenCV、NumPy、Streamlit、Plotly、ReportLab 和本目录模块。
- `<MOH_ROOT>` 内没有 `.env`、模型配置、识别服务启动脚本、CLI 入口或独立虚拟环境。只有两份 `.docx` 提示/命令说明和校对工具。
- `预处理扫描文档.py` 只做 OpenCV 图像处理与版面分类并生成 manifest；它输出的每页 `model_ocr_status` 固定写为 `"pending"`，没有任何识别执行逻辑。仅生成 manifest 的工具不能当作 OCR 文字识别程序。

**真正的识别可能在所有者尚未提供的外部位置或网页控制台中完成。** `千问提示词.docx` 的文字提到“大模型服务平台百炼控制台”，像是准备在百炼控制台里上传图片、粘贴提示词并取回 JSON 的手工流程；`ocr_proof` 则接收这些外部结果。但这只能说明线索，不能证明具体调用程序/模型，也没有发现任何本地“一键识别”代码。若要继续查清，需所有者另行指出真正的 OCR 调用脚本/目录（本次不越界扫描其他私人目录）。

## 4. 15 类组件识别结果

| # | 组件 | 实际文件/函数或结论 | 真实功能判断 |
| --- | --- | --- | --- |
| 1 | 原始图片读取 | `预处理扫描文档.py` 的 `read_image`；`ocr_proof/import_pages.py`、`app.py` 的图片读取 | 真实实现；用 Pillow/OpenCV/Streamlit 本地读取 |
| 2 | 图片预处理 | `预处理扫描文档.py`：暗边裁剪、旋转/透视、分类、OpenCV | 真实实现；**不是 OCR** |
| 3 | 页面裁剪与矫正 | `预处理扫描文档.py`：`detect_page_quad`、`four_point_transform`、`estimate_skew_angle`、`rotate_image`、`preprocess_page` | 真实实现；输出处理后页图 |
| 4 | 图片分区 | `预处理扫描文档.py`：`detect_regions`、`get_manual_regions`、`crop_rect`、`--boxes`、`--max-regions` | 真实实现；输出 `regions/<page_id>/<page_id>_rNN.png` |
| 5 | manifest.json 生成 | `预处理扫描文档.py` 的 `main`/`process_one`，`version=1.0`、`pages[]`、`model_ocr_status=pending` | 真实实现；输出给 Echo 导入；**无识别** |
| 6 | OCR 图片识别执行 | 授权目录内**未发现** | 未发现可执行识别入口；不能把校对工具误报为 OCR |
| 7 | 多模态大模型调用 | 授权目录内**未发现** HTTP/SDK/API 调用代码。`raw_qwen`/`raw_glm` 只是结果字段名；`千问提示词.docx` 是提示词文本 | 历史调用可能在别处/人工控制台；当前证据不足 |
| 8 | OCR 提示词 | `千问提示词.docx`（29段、约754字符；无模型ID）；`神奇小咒语.docx`（本地校对/预处理命令草稿） | 提示词是真实文档，不是可执行程序；详见 §5 |
| 9 | OCR 结果解析 | `ocr_proof/import_pages.py`：`merge_two`、`build_page`、`normalize_json`、`read_text_any`、`strip_bboxes`；`app.py`/`pipeline.py` 读取 JSON | 真实实现；解析已有 OCR 文本/JSON、等比生成近似 bbox |
| 10 | OCR 人工校对 | `ocr_proof/app.py`（Streamlit 校对界面：标记/高亮/改字/保存） | 真实实现；人工而非模型 |
| 11 | OCR 数据保存 | `app.py save_annotation` 写 `data/annotations`；`import_pages` 写 `data/pages`、`data/images`；`pipeline` 写 `data/archive.db` | 真实实现；原图/OCR 原文/校对分开 |
| 12 | 校对记录与标注 | `annotations/*.json`（95）、`archives/batch_*/*.json`（129 快照）；`app.py` 的 `saved/doubt/done`、`collect_export` | 真实实现；当前归档每个 page_id 只有一份快照，无多版版本链 |
| 13 | OCR 批量执行 | 未发现 OCR 批量执行程序；`import_pages.import_folder` 仅批量导入已有结果；`pipeline.build_db` 批量入库 | 不是 OCR 批量执行 |
| 14 | OCR 结果导出 | `export.py`、`pipeline.py`（SQLite/Markdown/bundle/search/PDF）、`archive.py`、`pages/2_导出与检索.py` | 真实实现；导出的是**校对后**文本/归档快照 |
| 15 | 启动脚本/依赖 | 无 `.bat/.ps1`；README 写 `pip install -r requirements.txt`、`python make_demo_data.py`、`streamlit run app.py`；无 venv。`requirements.txt`：streamlit>=1.35、pillow>=10、plotly>=5.18、reportlab>=4.0（未锁定小版本） | 校对工具可手动启动；OCR 识别无启动入口 |

补充：`make_demo_data.py` 是合成演示（生成 `data/images/page_001..003.png`、12 个带 `raw_qwen`/`raw_glm` 的演示 block、demo annotations），不是真实识别；`apply_exported_status.py` 是给校对工具打状态补丁的脚本（备份/文本替换），不是 OCR。

## 5. 提示词和命令线索（不复制无关样例正文）

- `千问提示词.docx`：标题“千问提示词”，开头给出“大模型服务平台百炼控制台”文字；角色设定是逐字转写中文手写漂流本，要求：
  - 严格按原文，不改写、不润色、不补全、不纠正语法；
  - 保留分段、换行、原有标点/符号/括号；
  - 繁体、英文、日文、韩文按原样；
  - 无法辨认用 `▢` 占位，猜测用 `⟦猜测字⟧`，划掉用 `~~文字~~`；
  - 便签/批注/他人留言单独成段并标注；图画/贴纸/照片/印章用 `[图：简短描述]`；
  - 输出 JSON（示例结构字段：`page_id`、`page_type`、`segments[{idx,kind,text}]`、`author_guess`、`date_guess`、`confidence`、`uncertain_chars`）；
  - 文档中的示例正文只是提示词示例，本次没有复制，也不作为真实档案内容。
- `神奇小咒语.docx`：记录本地校对/导出的启动命令草稿（`py -m streamlit run app.py`、`py make_demo_data.py`、`py export.py ...`、预处理命令示例）。属于人工操作说明，不是自动识别程序。
- 未发现 API Key、环境变量名、模型调用 SDK 或模型 ID/版本。**不能确认“之前使用的具体识别模型”**；只能从文件名/字段线索说：提示词面向**通义千问/Qwen 家族**（百炼平台），数据字段保留 `raw_qwen` 和 `raw_glm` 两个来源，真实结果中 **`raw_qwen`/`raw_glm` 并未保存在活动记录里**（仅 3 个 demo 页有）。

## 6. 现有人工校对执行机制（非识别）

| 项目 | 实际证据/行为 |
| --- | --- |
| 入口 | `<OCR_PROOF>\app.py`（Streamlit）；`pages/1_导入.py`、`pages/2_导出与检索.py` 多页 |
| 启动方式 | README/命令说明：`py -m streamlit run app.py`；或 `streamlit run app.py`（默认 Streamlit 本地端口，代码未写固定端口） |
| 命令行参数 | `app.py` 无 argparse；`export.py`、`import_pages.py`、`apply_exported_status.py` 有 argparse 子命令/参数；`预处理扫描文档.py` 需 `input_dir output_dir [--boxes PATH] [--max-regions 4]` |
| Python/依赖 | 未发现独立 venv，未锁 Python 版本；requirements 4 行仅下限；`预处理扫描文档.py` 直接 import cv2、numpy（本次目录无单独 requirements） |
| 输入图片 | 人工校对：`data/images` 或 Streamlit 导入上传/文件夹；预处理：`input_dir` 任意图片目录（`.jpg/.jpeg/.png/.tif/.tiff/.bmp/.webp`） |
| 输出目录/格式 | `data/pages/<page>.json`、`data/annotations/<page>.json`、`data/archives/batch_*/<page>.json`、`data/archive.db`；manifest 在预处理 `output_dir` |
| manifest 读取 | `ocr_proof` **不读** preproc manifest；`import_pages.py` 直接按图片文件夹/文本文件导入，`app.py` 用 data 工作目录。Echo 才读 manifest。 |
| page_id | 预处理：`input_path.stem`（保留中文、数字、去扩展名）；校对导入：`prefix + img.stem`、`safe_id`（替换空白/文件系统字符为 `_`）；JSON 显式 `page_id` 优先，当前 98/98 文件 page_id == 文件名 stem |
| region_id | 不是字段名；分区文件 `<page_id>_rNN.png`（NN 从 01 开始）；`imgs.page_id`/blocks 无 region_id 概念；Echo 中用 `role=region, ordinal=NN` 与 `region_file_id` 引用 |
| 整页/分区识别 | 校对工具按整页显示与编辑，支持点击/框选 blocks 高亮；**没有识别执行**。blocks 有近似 bbox（`bbox_approx` 在真实 JSON blocks 中出现）；不代表真实 OCR 坐标 |
| 批量执行/跳过/重试/断点 | OCR 识别无执行器，不能确认这些能力。`import_pages` 批量导入已有文件、`--overwrite` 覆盖导入页；`pipeline.build_db` 可批量入库；`pipeline` FTS 重建；校对工具有保存/存疑/完成状态。 |
| 识别历史 | 无识别调用历史表；校对侧有 `archives` 冻结快照（每 page_id 仅 1 份）和 SQLite `pages/segments` 最终入库，不是多次模型调用版本。 |
| 本地模型 | 未发现 |
| 外部 API/多模态 | 未发现调用代码/依赖；存在 Qwen/GLM 结果字段与“百炼控制台”提示词说明，说明历史可能通过外部模型/人工控制台产生结果；不能确认自动调用路径 |
| 当前模型名称 | **无法确认具体模型/版本**（无 SDK 调用、模型配置、请求日志；仅有“千问提示词”与 raw_qwen/raw_glm 字段线索） |
| 附加费用 | 授权目录内代码不调用付费 API，所以这里的校对/导入不会产生模型费；若按提示词到百炼控制台手工调用，平台计费由外部账户决定，无法从代码判断；本次未调用/未上传 |
| 真实/演示区分 | `make_demo_data.py` 仅生成 3 个演示 page（有 raw_qwen/raw_glm）；真实活动页 95 个（93 有文本 +2 仅图片）；归档 129 个校对快照（非原始 OCR）。 |

## 7. `ocr_proof/data` 只读统计

| 对象 | 数量/字段 |
| --- | ---: |
| `data/pages/*.json` | **98**（`source=demo` 3；`source=json` 93；`source=image-only` 2） |
| `data/images` | **98**（`.jpeg` 95 + `.png` 3） |
| 有非空 `merged_text` 的页 | **96**（3 demo +93 真实 JSON）；空文本 2（均 `image-only`，无 blocks） |
| blocks 总数 | **339**（demo12 + 真实327）；demo 3 页有 `raw_qwen`&`raw_glm`；真实页面 blocks 均只有 `bbox/bbox_approx/id/text`，没有 raw_qwen/glm |
| `data/annotations/*.json` | **95**（全部真实页，status 全 `done`；text 非空 93、空 2；带 meta: author/date/page_type/auth_level/sensitive/note；date 非空 95） |
| `data/archives` | **2 批 /129 个唯一 page_id 快照**：batch_001 121、batch_002 8；快照字段 `page_id, archived_at, kind=bundle, status=done, meta, image, text`（只有校对后文本，没有 blocks/raw_qwen/glm） |
| active 与 archived 关系 | active 98、archived 129、交集25、并集202；**active 中无 `木一1..木一10`；archived 中有这10个** |
| `data/archive.db` | SQLite：`pages` **95**（status 全 done；merged/final 非空各93）；`segments` **1567**（distinct page 93；merged 非空327；raw_qwen 非空0；raw_glm 非空0；final 非空1567）；`segments_fts` 1567；meta表一行 `fts_tokenizer=trigram` |
| 多识别版本 | 真实活动页 `raw_qwen`&`raw_glm` 双字段：**0**（仅3个demo）；`archives` 每 page_id 仅1份快照；DB raw_qwen/glm 均0。所以真实数据当前没有可访问的“多模型识别版本”。 |
| 识别失败记录 | 未发现识别失败表/状态字段/日志；2个 `image-only` 页是无文本的图片记录，只能确认空 OCR，不一定是失败。 |
| 配置/凭据 | `data/config.json` 仅4个下拉列表；未见 `.env`/API Key/Token/数据库密码字段。报告不输出任何列表真实值。 |

结构样例（值全部脱敏；不是从私人正文复制）：

```json
{
  "page_id": "<PAGE_ID>",
  "image": "<文件名>.<扩展名>",
  "source": "<json|demo|image-only>",
  "blocks": [{"id": "b1", "bbox": [0, 0, 1, 1], "text": "<省略>", "conf": 0.9}],
  "merged_text": "<省略>",
  "meta": {}
}
```

归档快照/人工校对 JSON 的核心键：`page_id:text/status/meta`；归档另有 `archived_at/kind/image`；`text` 是人工校对后的最终文本，不属于 OCR 原始文本。

## 8. 盘点结论

1. `<OCR_PROOF>` 是校对/导入/存储/导出工具，不是 OCR 主程序；真正的识别执行器和模型调用代码在授权目录内**缺失**。
2. `<OCR_PROOF>\data` 中有 98 个活动 OCR 结果（3 个演示 +95 个真实/非演示）及 129 个校对快照；真实 raw OCR 与人工校对文本分开；只有 demo 有 raw_qwen/raw_glm 双版本。
3. 具体识别模型/版本与 API 调用方式 **不能从现有文件确认**；只能确认 Qwen 提示词、百炼控制台线索与 qwen/glm 结果字段。需要所有者提供实际 OCR 调用程序/结果日志后再做执行器接入。
4. 没有修改任何墨河文件；没有打开/调用任何模型；报告与后续文档未复制私人正文或真实路径。
