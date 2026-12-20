# R4-OCR-1A · 单页识别验收报告

日期：2026-12-20（Asia/Shanghai）
分支：`feature/mohe-ocr-engine`（基于 `docs/r4-ocr-integration-review`/R4-OCR-0A 文档）；提交/PR 见最终交付回复和 GitHub，不自动合并。
范围：真实本地 OCR 基准与 Mock 测试**分开报告**；没有对所有者真实10页执行识别，没有真实 Qwen/GLM 调用。

> **补充任务更新**：本报告是 R4-OCR-1A 首次实现（RapidOCR 印刷体与 Mock）的历史验收。后续补充新增结构化墨河规范/Ollama 本地视觉/质量评估工具，**尚未安装/下载 Ollama 视觉模型，真实视觉模型/真实手写未验证**；最新状态以 [识别质量评估](R4-OCR-识别质量评估.md)、[模型选择与部署](R4-OCR-模型选择与部署.md) 和 HANDOFF 顶部为准。

## 1. 验收结论

**最小完整流程已在独立虚构档案上通过（真实本地本地引擎）：**

打开没有 OCR 的已有页面 → 选择可用本地识别引擎 → 点击识别 → 真实 RapidOCR 返回文字 → 自动预填人工校对工作副本 → 人工修改并保存草稿/提交新人工版本 → 重建应用/重开后仍能看到原始扫描、OCR 原始结果、人工校对结果、识别历史。此验证使用临时数据库/临时档案存储和完全虚构印刷图，不动真实数据。

**手写验收：未完成。** 本机有真实本地 OCR 运行成功记录，但测试图是打印字体的中文印刷图；根据需求，印刷体结果不能代替手写效果验收，待所有者提供可用于测试的完全虚构手写样本。**外部 Qwen/GLM：仅配置接口/拒绝闸门测试，未真实调用，不声明真实云端 OCR 成功或费用已产生。**

## 2. 实现清单

- 统一 Provider 接口/registry/错误分类/规范化/双模型合并扩展：`backend/app/services/ocr/{base,schemas,registry,service,normalization,merger}.py`。
- 本地真实 Provider：`providers/local.py` + `local_worker.py`，独立 `backend/.ocr-venv`，RapidOCR 3.10.1 + onnxruntime 1.32.0（CPU），模型 PP-OCRv6_det_small / PP-OCRv6_rec_small / cls。
- Mock：`providers/mock.py`，默认关闭、仅自动化测试；明确输出“Mock OCR，仅测试，不是真实识别”，不产生坐标/精确置信度。
- Qwen/GLM：`providers/{qwen,glm,openai_compat}.py`，官方文档核对的默认模型名/端点；默认关闭、无 Key、无真实调用；请求构造/响应解析/错误分类/外部闸门。
- 提示词：`prompts/handwriting_zh_v1.txt`（版本化中文手写忠实转录规则 + 防图片指令注入 + JSON 结构）。
- 数据库：`archive_ocr_runs` 追加式识别历史，Alembic `0010_archive_ocr_runs`；旧的 `archive_text_versions`/人工 revisions/审核/授权/原声全部不覆盖。
- API：`archive_ocr.py` 的 Provider 状态、识别历史、识别（整页/原始/分区）、墨河格式导出；既有工作台响应附加 `ocr_runs`/`ocr_providers`。
- UI：`ArchiveProofreadView.vue` 的识别引擎、整页来源/当前分区、识别本页（有结果后显示重新识别本页）/识别当前分区、查看识别结果、查看识别历史、载入人工校对编辑器、外部确认/依据/费用提示；详情/浏览页 `ocr_current` 显示。
- Windows：独立 OCR venv setup/check 批处理+Python helper，`.env.example`/`.gitignore` 更新。
- R2：无新磁盘目录；全库 SQLite 备份自动含新表；新增备份恢复测试。未改墨河源码/真实图片/真实 data；所有私人正文/真实路径未进仓库。

## 3. 真实本地 OCR 验证（不是 Mock）

### 3.1 环境与模型

- 硬件：Windows 11 中文、24 逻辑核 Intel Ultra 9、约31.4 GB RAM、RTX 5060 Laptop 8 GB（本地路径用 CPU onnxruntime，不占 GPU）、C盘161GB空闲。初始未发现 Tesseract/Paddle/EasyOCR/RapidOCR 等。
- 安装：干净独立 venv 最终约 **319 MB**；`pip check` 0 conflicts；rapidocr 3.10.1 / onnxruntime 1.32.0 / numpy 2.4.6 / cv2 5.1.0.95。固定 worker 自检通过。`scripts\check_ocr_environment.bat --no-pause` exit 0；`setup_ocr_windows.bat --skip-install` 检查通过。
- 模型：wheel 内置 `PP-OCRv6_det_small`（9.5 MiB）、`PP-OCRv6_rec_small`（20.3 MiB）、`ch_ppocr_mobile_v2.0_cls_mobile`（0.6 MiB）。CPU providers: CPUExecutionProvider（另有 AzureExecutionProvider 可用但未配置）。

### 3.2 输入（完全虚构，仅用于临时验证，未提交任何私人图）

用 Pillow + 系统中文印刷字体在临时目录生成 1280×520 白底黑字 PNG；原文 5 个非空行，中间故意有一空行：

```text
秋天的风从山谷吹来。
这是完全虚构的印刷体测试，不是手写真迹。
请保留标点：你好，世界！
第三行下面有一条空白分隔。

第二段只有这一行。
```

### 3.3 实际输出

固定 worker 直接运行的真实输出摘要：

- `provider=local`，`model=PP-OCRv6_det_small + PP-OCRv6_rec_small + cls`，`model_version=rapidocr 3.10.1`；
- `blocks=5`，顶部 `confidence=0.999`（来自 RapidOCR 实际行分数均值，不是手写准确率）；
- raw_text：

```text
秋天的风从山谷吹来。
这是完全虚构的印刷体测试，不是手写真迹。
请保留标点：你好，世界！
第三行下面有一条空白分隔。
第二段只有这一行。
```

对比预期：**5 个非空行的文字、标点、错字/繁体均正确，68 个字符匹配**；**差异：原文用于分隔段落的空行被 OCR 合并，输出没有保留空行**（`blank_line_preserved=False`）。各 block 有真实四边形 points、轴对齐 bbox、行 confidence（约0.9967–0.9999）和 `coordinate_source="rapidocr"`。首次 worker 冷启动实测约 2.1 秒（之后该进程内模型加载）；这是本机单样品耗时，不是吞吐/SLA承诺。

### 3.4 真实本地引擎经 Echo API 的完整流程

独立临时 SQLite（应用全部 Alembic 迁移至 0010）、独立临时档案存储目录、完全虚构导入档案（manifest 为虚构数据；处理后整页使用以上虚构印刷图）：

- `GET /admin/archive/ocr/providers`：`local available=true`，`qwen/glm=false`（外部开关默认关闭），`mock=false`；
- `POST /admin/archive/pages/{id}/ocr/recognize` body `{"provider":"local","source_type":"page"}` → HTTP 201，run `status=succeeded`、`provider=local`、5 blocks、confidence0.999，`raw_text` 同一 68 字符匹配（无空行）；
- 识别前 `page.ocr_raw=null`、`draft/official=null`、`proofread_status=missing`；识别后旧 `ocr_raw` 仍 null（不冒充导入原文），`page.ocr_current` 有该 run，OCR 记录1条；无自动 Revision；
- 通过既有校对 API 草稿→提交（人工把标题一行改成“虚构人工校对后的标题。”及其余原文），`official.version_no=2` 提交成功；`ocr_runs` 仍仅该真实 run，OCR 原文不变；自动化回归进一步确认带 `source_ocr_run_id` 的草稿/提交能保存与返回该 OCR run 关联，跨页关联422拒绝（恢复路径沿用原关联由实现保证，未单独加断言）。
- 重建应用/重开后读取：同一 run id、同一真实 OCR 原文、同一人工 official 文本均存在；历史 `[(version_no=1,status=succeeded,source_type=page)]`。

**通过范围**：真实本地引擎、整页 API、首次追加、自动预填 API 前置、人工版本写入、重开持久化。**未据此验证**：真实手写准确率、批量/并发吞吐、分区真实图片识别效果（分区/原始来源与失败/超时/重试用 Mock/纯单元测试覆盖）、云端 Qwen/GLM 真实响应。

## 4. 自动化测试（Mock 或临时虚构数据，与真实引擎结果分开）

### 4.1 后端

最终全量：**115 passed / 92.10s**（Python3.11.3；原106 + 新增9；1条测试框架 warning 不影响结果）。新增文件 `tests/test_archive_ocr.py`（6项）＋`tests/test_ocr_components.py`（3项），并更新 Windows 批处理数量回归。

新增覆盖：

- 单页 Mock 全流程：无 OCR 已有页、Provider 状态/默认外部关闭、POST 后 OCR 原文/工作台字段、旧 `ocr_raw`/proofread 不改、无自动 Revision、追加历史；保存草稿/提交后 OCR 不变、重开持久化；导出墨河格式。
- 人工校对关联：草稿/提交携带当前 `source_ocr_run_id` 时 Revision 输出保留该 UUID；另一同名虚构页的 run 跨页关联草稿被抓422，不串页。
- 失败/超时/空文本：失败 run `status=failed/error_type=mock_failure`、超时 `timeout`、空识别成功 `raw_text=""` 仍保留；旧成功 OCR 继续为 current；重复识别 version 1..5 全保留（含失败/超时）；GET 不产生新 run。
- 外部闸门：默认关闭即使有测试 Key 也409；开启但未确认403；已确认+依据但无 external_ai 授权403；未知/任意命令字符串409；unauthorized 请求期间 `urllib.request.urlopen` monkeypatch 断言不得被调用；响应不含测试 Secret；不写 run。
- 同名隔离：两个独立虚构漂流本都用 `虚构页_001` 与同名图片（不同哈希），region/original 来源分别识别，run 的 archive_page_id/file/page_id/input_sha 各自正确，另一页历史不可见。
- 备份恢复：新表/raw_text 随 SQLite 在线备份恢复、PRAGMA integrity_check ok、图片备份成功。
- 纯单元：标记提取/规范化、JSON fences/plain fallback、不伪造 bbox/conf、双模型合并差异标记、墨河导出字段、Qwen/GLM 官方默认模型/端点/请求构造/默认关闭状态。

### 4.2 前端

全量：**22 files / 77 tests passed**（原21/75 + 新2）；`npm.cmd run build`（vue-tsc --noEmit + vite build）exit0、成功产出生产构建。新增 `ArchiveOCRView.spec.ts`（2）：

- 无 OCR 页显示本地可用引擎/空态/识别按钮；GET 打开/刷新不自动 POST；点击识别一次，CSRF POST body `{provider:"local",source_type:"page",region_file_id:null}`；OCR 区域/预填工作副本/“预填不等于人工校对完成”/历史面板/重新识别标签正确。
- 已有正式人工校对时，新 OCR 只显示在 OCR 区，编辑器保留原标题文本；取消“载入人工校对编辑器”确认则不覆盖；确认后替换为工作副本并显示未保存修改。原人工 Revision 仍保留。

### 4.3 迁移/依赖/代码质量

- Alembic：升级到 `0010_archive_ocr_runs` 成功，新表存在；降级到0009后新表移除；再升级成功；`alembic heads` 仅 `0010_archive_ocr_runs (head)`；全量测试每次都从空库升级到 head。
- `ruff check app tests ../scripts`：All checks passed；新关键 Python 文件格式化；两个新 `.bat` 纯 ASCII+CRLF，通过 `test_windows_scripts.py`。
- Echo 后端 `.venv` `pip check`：No broken requirements found（未改旧后端依赖）；OCR 独立 venv `pip check`：No broken requirements found。
- 生产构建成功；未改前后端业务依赖清单/锁文件，未全局安装包。

## 5. 真实10页兼容（非执行）

- 当前所有者的真实10页本轮**没有执行识别**，也没有改其真实数据库/图片/校对/审核/授权。已有库需要重新运行包含新迁移的代码（先备份）后才有新表/API/UI；当前仍在跑的旧 R3 演示服务不会热加载本分支。
- 代码以 `archive_page_id`（UUID）+ `source_file/ArchiveFile` 的 role/UUID/SHA 绑定来源；不靠可能重复的 `page_id` 或原文件名，能在不删除、不重导、不改页面编号的情况下为已导入页追加首次 run。两个同名虚构页测试验证不串页。
- 待所有者明确确认后才可在真实10页上点击识别；建议先在独立临时库/虚构档案验收并完成R2备份。

## 6. 未完成/明确限制

1. **手写效果未验收**：真实测试仅印刷体；需要所有者提供完全虚构手写样本再评估（本地 RapidOCR手写预期有限；云端可能更强但需另行授权/配置/费用确认）。
2. **Qwen/GLM未见真实成功响应/未计费**：只验证官方文档配置接口、请求形状、默认关闭、拒绝闸门；外部成功响应解析用单元覆盖但未真实调用；不能据此宣称“已接入可用的外部视觉 OCR”。也未实现 GLM-OCR layout_parsing 专用 Provider。
3. 未做真实浏览器人工点击录屏；验证为 FastAPI TestClient 真实本地完整流程 + Vue/Vitest/jsdom 组件 UI 测试 + 生产构建。没有重启当前 R3 演示服务。
4. 无批量/后台任务/并发队列/取消/自动重试/精确费用上限/自动双模型全书；当前单页同步请求，按钮自锁防重复，但多个管理员同时并发同页的 version_no 唯一约束可能返回冲突；未做多进程压力测试。
5. 未测真实PostgreSQL/多平台（只Windows/Python3.11本机，CI将适用现有矩阵）；未改CI? 新测试会自动进入现有后端测试，需要 CI 运行确认；本地真实 OCR venv 不提交，因此 CI 只运行 Mock/单元测试，Local Provider 在无 venv 环境会显示不可用。
6. 现有导入目录解析/SQL 补录旧 OCR 的 R4-OCR-0A 发现本轮未改；此任务是新引擎追加识别，不包含旧目录自动修复/历史 OCR 导入补录。
