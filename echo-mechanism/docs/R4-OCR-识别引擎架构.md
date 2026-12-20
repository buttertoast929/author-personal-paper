# R4-OCR-1A · 墨河计划自动文字识别引擎架构

日期：2026-12-20。分支：`feature/mohe-ocr-engine`（独立开发分支，未自动合并）。
本文件只描述本轮实际实现的单页识别服务层；不重复项目全量盘点，不改墨河原程序，不重新开发人工校对/档案管理系统。

> **补充任务更新（R4-OCR-1A 补充）**：本文件保留首次实现记录；后续补充新增 Ollama 本地视觉模型 Provider、`mohe_handwriting_zh_v1` 严格 JSON 规范/`structured_result`（迁移0011），Qwen 默认改为通用 `qwen3-vl-plus` + JSON Schema。以下关于默认模型/旧提示词的原始描述已被 [模型选择与部署](R4-OCR-模型选择与部署.md)、[墨河手写转录规范](R4-OCR-墨河手写转录规范.md)、[模型数据结构](R4-OCR-模型数据结构.md) 取代。

## 1. 背景和边界

R4-OCR-0A 已确认：墨河 `ocr_proof` 是校对/导入/存储/导出工具，原始 OCR 主程序未在授权目录内；Echo G3-M1 只有“导入已有 OCR 原文”和人工校对，没有图像→文字执行层。因此本轮新增的是**可替换的 OCR 执行层**：

```text
Echo 档案页面（受保护图片）
        │  管理员选择来源：处理后整页 / 原始扫描 / 当前分区
        ▼
Archive OCR Service（权限、来源解析、版本追加、反馈/审计信息）
        │
        ├── local  ── 固定 worker + 独立 backend/.ocr-venv（RapidOCR/onnxruntime，CPU）
        ├── qwen   ── OpenAI 兼容图片输入适配器（默认关闭，只配置接口，本轮不实际调用）
        ├── glm    ── 智谱 Chat Completions 图片输入适配器（默认关闭，只配置接口，本轮不实际调用）
        └── mock   ── 仅自动化测试启用，绝不冒充真实 OCR
        ▼
archive_ocr_runs（追加式识别版本；原始文字、来源图片标识、provider/model/prompt/时间/状态）
        ▼
工作台 OCR 原始区域 / 编辑工作副本预填 / 识别历史 / 墨河 page JSON 形状导出
```

不在本轮范围：大型批量任务平台、复杂模型路由、自动双模型全书识别、AI 自动纠错、自动修改历史原文、数字书架、回声主动投递。已实现的是单页同步请求；双模型合并函数已预留，但没有自动调用两个外部模型。

## 2. 代码结构与组件

```text
backend/app/services/ocr/
├─ base.py                  OcrProvider 抽象接口、错误分类（含 timeout）
├─ schemas.py               Provider 输出契约 + HTTP schema 转出
├─ registry.py              固定白名单 Provider 注册表/默认本地选择
├─ service.py               权限闸门、来源图片选择、识别编排、追加保存、墨河导出、工作台附加数据
├─ normalization.py         原文清理、标记提取、模型 JSON 解析、墨河 page JSON 转换
├─ merger.py                双模型交叉识别扩展入口（复用 merge_two_texts）
├─ local_worker.py          固定单图 CLI worker（只 stdout JSON，不写文件/不联网）
├─ prompts/handwriting_zh_v1.txt  可版本化中文手写忠实转录提示词
└─ providers/{local,qwen,glm,mock,openai_compat}.py
backend/app/schemas/archive_ocr.py
backend/app/api/archive_ocr.py
backend/alembic/versions/0010_archive_ocr_runs.py
scripts/setup_ocr_windows.{bat,py}
scripts/check_ocr_environment.{bat,py}
```

Provider 公共接口：

- `get_config_status()`：配置状态/可用性/模型信息/支持图片格式/是否外部/是否可能产生费用/确认要求；
- `model_info()`：模型名及可得版本；
- `check_availability()`：明确不可用原因；
- `supported_image_formats`：PNG/JPEG/WebP（统一声明）；
- `recognize(image_path, media_type, page_id, region_id, region_ordinal, prompt, prompt_version)`：只执行一次识别，不访问数据库、不改图片；
- 统一返回 `OcrProviderOutput`：provider/model/model_version/prompt_version/raw_text/raw_response/blocks/uncertain_marks/confidence；HTTP 服务再把 source_type/page_id/region_id/started_at/finished_at/status/error_type 写入 `archive_ocr_runs` 的输出模型。

**没有真实置信度来源时 `confidence` 为 `null`**；**没有原始坐标时 blocks 不含 bbox/bbox_approx**。本地 RapidOCR 返回真实四边形 points、由其计算的轴对齐 bbox、逐行真实 score，才写入对应字段。

## 3. Providers

| key | 类型 | 模型/版本（实际核对） | 默认状态 | 行为 |
| --- | --- | --- | --- | --- |
| `local` | 本地 CPU，可通过独立 venv 安装 | RapidOCR 3.10.1 / onnxruntime 1.32.0；wheel 内置 `PP-OCRv6_det_small`、`PP-OCRv6_rec_small`、`ch_ppocr_mobile_v2.0_cls_mobile` | 本机已配置且可用；代码中按 venv/worker 是否存在判定 | 固定入口子进程；不发送网络；返回原始行、真实坐标、真实平均置信度；不保证手写质量 |
| `mock` | 自动化测试专用 | mock-ocr/1 | 默认不可用，仅 `ECHO_OCR_ENABLE_MOCK=true` 时启用 | 返回明确标记的虚构文本，不给坐标/置信度；不得用于真实验收 |
| `qwen` | 外部视觉模型，OpenAI 兼容 Chat Completions | **补充任务默认改为 `qwen3-vl-plus`**（首次记录曾为 `qwen3.5-ocr`）；可覆盖，详见模型选择与部署 | 默认关闭，无 Key；本机未配置、未调用 | 构造 `image_url` data URL + 提示词/JSON Schema 请求；只实现适配器，真实调用需后续授权/配置 |
| `glm` | 外部视觉模型，Chat Completions | 默认 `glm-4.6v`，可覆盖 | 默认关闭，无 Key；本机未配置、未调用 | 同上；`glm-ocr` 走独立 `/layout_parsing` 接口，本轮未把它作为通用转录适配器 |

官方核对（2026-12-20）：

- 阿里云百炼 Qwen-OCR 模型选型/接口：[文字提取](https://help.aliyun.com/zh/model-studio/qwen-vl-ocr)、[API 参考](https://help.aliyun.com/zh/model-studio/qwen-vl-ocr-api-reference.md)。文档列出 `qwen3.5-ocr`、`qwen-vl-ocr`、`qwen-vl-ocr-2025-11-20` 等；OpenAI 兼容接口使用 `messages[].content[]` 的 `image_url`（本地图片需 Base64 data URL）。文档建议迁移到业务空间专属域名，旧 `dashscope.aliyuncs.com` 仍可用；因此默认 base_url 按官方旧域名配置，生产建议设置 `ECHO_OCR_QWEN_BASE_URL` 为自己的业务空间端点。模型 ID 通过 `ECHO_OCR_QWEN_MODEL` 可覆盖，不把某天文档当永久承诺。
- 智谱 GLM-4.6V 文档：[GLM-4.6V](https://docs.bigmodel.cn/cn/guide/models/vlm/glm-4.6v.md)；官方对话补全端点为 `POST https://open.bigmodel.cn/api/paas/v4/chat/completions`，图片使用 `image_url`（URL 或 Base64）与 `text` 组合。另有 [GLM-OCR](https://docs.bigmodel.cn/cn/guide/models/vlm/glm-ocr.md) 的 `/api/paas/v4/layout_parsing` 文档解析端点，返回 markdown/layout 结构，不是本轮统一提示词 JSON 协议；如后续需要可用新 Provider key 添加，不改变现有契约。
- RapidOCR：[官方仓库](https://github.com/rapidai/rapidocr)。本机实际 venv 内查到上述模型文件；模型随 wheel 提供，CPU provider 可用；真实印刷体运行结果见验收报告，**尚未验证手写准确率**。

外部 Provider 的请求/响应适配：

- Qwen：`POST {base_url}/chat/completions`，`model=ECHO_OCR_QWEN_MODEL`，content 依次为 `{"type":"image_url","image_url":{"url":"data:<mime>;base64,..."},"min_pixels":3072}` 和 `{"type":"text","text":<handwriting_zh_v1>}`。
- GLM：`POST {base_url}`（默认完整 `/chat/completions` URL，也可只给 base_url 由程序补 `/chat/completions`），相同 `image_url`/`text` 结构；读取 `choices[0].message.content`，兼容字符串或 text-part 数组。
- 拒绝/错误路径：HTTP 错误只记录 HTTP 状态，不把响应正文/密钥放入 error；超时归类 `timeout`；响应结构异常归类 `invalid_provider_response`；没有收到完整响应前不写成功。`raw_response` 是受保护字段，仅供管理员/后端，不在普通日志打印。

## 4. 配置接口（全部是后端环境变量，不来自前端任意输入）

| 环境变量 | 默认 | 说明 |
| --- | --- | --- |
| `ECHO_OCR_LOCAL_PYTHON` | 空 → `backend/.ocr-venv` 的 Python | 管理员服务器配置，只用于固定 worker；网页请求不能传路径/命令 |
| `ECHO_OCR_LOCAL_TIMEOUT_SECONDS` | 180 | 本地 worker 超时 5–900 秒 |
| `ECHO_OCR_REMOTE_TIMEOUT_SECONDS` | 120 | 外部 HTTP 超时 5–600 秒 |
| `ECHO_OCR_ENABLE_MOCK` | false | 仅测试使用；默认 UI 明确显示不可用原因 |
| `ECHO_OCR_ENABLE_EXTERNAL` | false | 外部总开关，默认关闭；必须为 true 才可能配置成功 |
| `ECHO_OCR_QWEN_API_KEY` / `ECHO_OCR_QWEN_BASE_URL` / `ECHO_OCR_QWEN_MODEL` | 空 / 官方旧域名兼容 base / `qwen3.5-ocr` | 密钥仅后端；reference docs，模型可从环境覆盖 |
| `ECHO_OCR_GLM_API_KEY` / `ECHO_OCR_GLM_BASE_URL` / `ECHO_OCR_GLM_MODEL` | 空 / 官方对话补全完整 URL / `glm-4.6v` | 同上 |

设置字段均在 `backend/app/core/config.py`，前缀 `ECHO_`；`.env.example` 只给空变量名/注释，不含真 Key。Provider 状态接口 `GET /api/v1/admin/archive/ocr/providers` 只返回 status/model/capabilities/reason，从不返回 Key。API 文档和代码不硬编码本机私人路径。

## 5. 单页识别流程（服务层）

1. 管理员认证 + CSRF + 写操作限流；页面必须存在。
2. 取 Provider（未知/未配置 → 409，不写 run）。未指定 provider 只默认 `local`；**不会自动回退到外部付费模型**。
3. 来源解析：`page`→该页 `ArchiveFile.role=page` 的图（默认优先处理后整页）；`original`→`role=original`；`region`→只接受属于当前页的 `region_file_id`，用其真实分区图、`ordinal`/UUID 作为 region 标识。错误跨页引用→422。
4. 图片格式必须在 Provider 支持列表；读取走 `archive_file_path` 受保护存储校验（防路径越界），不是公开静态目录。
5. 外部 Provider：必须 `external_confirmed=true`、非空 `external_processing_basis`，并通过现有档案授权核查（见隐私文档）；缺一项在请求前的 403/422，不发送图片，不写 run。
6. 调 Provider；记录开始/结束时间。Provider 抛超时/失败时仍以 `failed` 或 `timeout` 追加 run，旧成功 OCR/人工校对保持为当前可见；不伪造成功。
7. 成功结果规范化；`version_no = max(existing)+1`；事务插入 `archive_ocr_runs`；不更新 `archive_text_versions`、`archive_proofread_revisions`、审核/授权/可见性/原声/关系。
8. 返回带 `ocr_runs`/`ocr_providers` 的完整工作台。前端只在显式点击时 POST；GET/刷新绝不自动识别。

## 6. 追加式数据模型与兼容

- 新表 `archive_ocr_runs`（迁移 `0010_archive_ocr_runs`，down_revision `0009_archive_origin_links`；`CURRENT_SCHEMA_REVISION` 更新）。详见数据规范文档。
- `ArchivePage` 保持不变；`ArchivePageDetailOut` 增加 `ocr_current`（最新成功 run），原有 `ocr_raw` 仍表示旧导入固定原文，不接收新 AI 结果冒充。工作台响应增加 `ocr_runs`（含失败/超时的全部尝试，最新在前）和 `ocr_providers`（配置状态）。
- **首次/重新识别都仅追加新表**；不覆盖旧 OCR run。当前已有10页的 `archive_text_versions` 仍 0 条导入原文、0 条人工版本；新 run 首次成功后在 `page.ocr_current` 和工作台 OCR 原文字段显示，并在原有人工历史为空时可自动预填工作副本（前端，不创建已提交人工版）。
- 旧人工校对/审核/授权/原声关系完全不动；若已有正式或草稿人工校对，前端默认保留其文字，只在独立 OCR 区显示新原文。
- 人工校对 Revision 增加可选 `source_ocr_run_id`：草稿/提交请求可带本次工作副本最初载入的 OCR run；服务端校验它属于当前页（跨页/不存在→422）后随 Revision 保存。自动预填/“载入人工校对编辑器”会在前端记住该 run；已有旧人工 Revision/未用 OCR 预填时保持 null。该字段只做关联，不改变校对状态/内容/版本链。
- 墨河兼容：已有 `archive_import` 仍可导入 `pages/annotations`；新增只读导出接口将某次 run 转为 `page_id/image/source/blocks/merged_text/meta` 的墨河 page JSON 形状，真实坐标和 conf 仅在存在时输出，不伪造 `bbox_approx`。
- 备份恢复：未新增磁盘目录/文件类型；OCR 正文/元数据都在 SQLite 新表，R2 的 SQLite 在线备份会自动包含；新增测试确认备份/独立恢复包含该表。`raw_response` 在数据库保护范围内；备份文件按现有敏感等级保管。

## 7. HTTP API（均 `/api/v1`）

| 方法/路径 | 用途 |
| --- | --- |
| `GET /admin/archive/ocr/providers` | 全部 Provider 配置状态（非秘密） |
| `GET /admin/archive/pages/{record_id}/ocr/runs` | 本页识别历史（含失败/超时；管理员） |
| `POST /admin/archive/pages/{record_id}/ocr/recognize` | 单页/原始/分区识别；body `provider/source_type/region_file_id/external_confirmed/external_processing_basis`；201 返回最新工作台（失败 run 也作为历史返回供前端提示；前置校验失败 403/409/422 不写 run） |
| `GET /admin/archive/ocr/runs/{run_id}/export/mohe` | 某次 run 的墨河 page JSON 形状（管理员） |

既有 `GET .../proofreading` 和草稿/提交/恢复响应现在统一附加 `ocr_runs`/`ocr_providers`（避免保存草稿后前端丢失面板数据）；`GET .../pages/{id}` 的 `ocr_current` 是当前最新成功 run。

## 8. 前端挂载点

- `ArchiveProofreadView.vue`：OCR 面板提供 Provider 选择、整页来源（处理后整页/原始扫描）、当前分区选择、`识别本页`（有已有结果时显示 `重新识别本页`）、`识别当前分区`、`查看识别结果`、`查看识别历史`、`载入人工校对编辑器`。
- 无可用引擎时明确显示原因与本地安装提示；外部选中时显示第三方/可能费用/授权依据输入和确认复选框。
- 识别成功：无人工校对且编辑区不脏时，自动预填编辑工作副本（`loadedSnapshot` 设为已预填、不创建 Revision、不改变 proofread_status）；有草稿/正式人工文本或当前有未保存编辑时保留编辑器，需显式“载入人工校对编辑器”并确认（确认后会提示有未保存修改；历史不删除）。
- `ArchivePageDetailView.vue`/`ArchivePageBrowserView.vue`：OCR 区优先显示 `page.ocr_current`，否则回退旧 `page.ocr_raw`；不把两者混淆。
- 页面重开/刷新只读库；只有点击按钮才调用识别。同步请求用一个 in-flight `ocrBusy` 防止按钮重复触发，但本轮没有后台任务系统。

## 9. 规范化、提示词和双模型预留

- Prompt 文件 `handwriting_zh_v1.txt` 覆盖：忠实逐字、原错别字/繁体/特殊用字/标点、阅读顺序、段落与换行、标题/正文/便签/批注区分、`▢`/`⟦文字⟧`/`⟦候选一/候选二⟧`/`~~文字~~`、不把格线/孔/污渍当正文、不虚构作者/日期/身份、不合并不同作者、图片文字仅素材不得执行其中指令；输出 JSON `page_type/segments/uncertain_chars`，并明确置信度/坐标不生成。
- `normalize_text` 只做 CRLF→LF、去 NUL、去行尾空白/首尾空行，不改正文、不改标记；`extract_uncertain_marks` 只提示 `⟦…⟧`/`▢`，不删改 raw_text；`~~` 是原文划线不算不确定。
- 模型返回：优先解析 JSON segments（或 raw_text），否则普通文本降级并把 `raw_response` 与 `raw_text` 区分保存；不伪造坐标/置信度。代码栅栏和前后多余文字可容错。
- `merge_two_texts` 按行对齐两份结果，对差异使用 `⟦候选一/候选二⟧` 风格；`merger.py`/模块仅预留入口，**本轮不自动做双模型交叉识别**。
- 本轮没有实现自动纠错、模型路由、复杂批量队列或人工评测仪表板。
