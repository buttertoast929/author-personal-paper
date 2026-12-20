# R4-OCR-1B · 墨河计划本地千问视觉模型正式部署与实测报告

> 后续状态（2026-12-20）：R4-OCR-1B.1 已以所有者提供的一张完全虚构真人手写图完成独立单页真实本地验收；技术链路通过，严格 CER 42.00%，质量未达高准确。详见 [真人手写虚构样本验收](R4-OCR-1B.1真人手写虚构样本验收.md)。本报告以下为当时1B的原始记录/边界，保持历史。

实测日期：2026-12-20（Asia/Shanghai）
代码基线：远程 main **`a0d732709c874a8e1f5d0ed77ff1c01cc9886f4f`**。本报告只使用已合并的最新 OCR 代码；没有为了本次部署改业务代码。

## 1. 结论摘要

| 问题 | 实际结果 |
| --- | --- |
| PR #27 | 已合并，merge commit `251657e8ebc0ff7ce5caaf6ffaabf6e3adc2fd46`（已验证） |
| PR #28 | 已合并，merge commit `a0d732709c874a8e1f5d0ed77ff1c01cc9886f4f`；head `2397d2c`，37 files changed / +2163 / -45；22 项 CI pass；没有未审查的新提交 |
| Ollama | **实际安装成功**，官方稳定版 **v0.40.25**（Windows），程序可执行、服务实际启动在 `127.0.0.1:11434` |
| 模型 | **实际下载完成**：`qwen3-vl:4b-instruct-q4_K_M`，ID `84f7ed8042fa`，整数大小 3,337,225,651 bytes（约 3.3 GB） |
| 真实模型推理 | **已完成**；文本请求和真实图片 OCR 都实际返回，非 Mock/Stub/硬编码 |
| GPU | **实际使用独显**：`ollama ps` 报告 `100% GPU`；`/api/ps` 的 `size_vram == size == 4,351,915,458`；没有 CPU 混合回退 |
| 实测显存峰值（采样） | **6828 MiB**（nvidia-smi 每 0.2 秒采样，8151 MiB 总显存中整体已用；含桌面/浏览器等，不只是模型）；最低空闲约 1072 MiB |
| 真实 OCR | 三张完全虚构测试图均成功（A 标准中文印刷体、B 复杂排版、C 模拟手写字体）；真实手写仍**未测** |
| Echo 网页 | 使用最新代码的独立测试环境 **`http://127.0.0.1:5191`**（后端 `127.0.0.1:8121`）；真实 Edge 完成了导入、识别、预填、修改、保存草稿、重识别、历史、重启后持久化全部步骤 |
| 真实10页/旧演示/原墨河 | 未修改；未对真实10页执行 OCR；旧 R3 服务端口/进程保持原状；原墨河程序只读未动 |

**四层验证区分**：

1. **第一层 · 程序启动**：通过。Ollama v0.40.25 实际启动，`/api/tags` 和 `/api/version` 可用。
2. **第二层 · 模型加载 + 文本请求**：通过。真实返回“你好”，不是仅检测到安装。
3. **第三层 · 图片 → 文字**：通过。三张虚构图由真实 Qwen3-VL-4B-Instruct Q4_K_M 经 `/api/chat` 读取并返回文字/合法 JSON。
4. **第四层 · Echo 工作台真实 OCR**：通过。用真实 Edge 点击识别，Echo 实际调用本地 Ollama、解析校验通过、写入独立测试 SQLite、自动预填编辑器；人工修改草稿、重识别保护、重启持久化均通过。详见 [网页操作验收](R4-OCR-1B网页操作验收.md)。

## 2. GitHub 与代码版本核对

- 远程 main 实测为 `a0d732709c874a8e1f5d0ed77ff1c01cc9886f4f`，父提交为 `251657e…`（PR #27 合并）与 `2397d2c…`（PR #28 head）。
- PR #27：state `MERGED`，merge commit `251657e`，mergedAt `2026-12-20T03:01:22Z`。
- PR #28：state `MERGED`，head `2397d2c`，merge commit `a0d7327`，mergedAt `2026-12-20T04:32:09Z`；22 项 checks 全 pass；changedFiles 37 / additions 2163 / deletions 45，没有新未审提交。
- 在最新 main 上建立独立 worktree `<alpha-ocr-1b>` / 分支 `feature/r4-ocr-1b-deploy`，用于本次实测及文档；原 `author-persona-paper` 主工作区的用户未提交修改没有触碰，旧 `alpha-demo-experience` R3 工作树未触碰。
- 本轮未发现需要改业务代码的缺陷；仅新增实测报告/截图/操作手册。没有新的修复代码 PR，也没有自动合并文档 PR、标签或 Release。

## 3. 软件安装验证（真实执行）

### 3.1 来源、完整性与签名

- 官方下载页：<https://ollama.com/download/windows>（HTTP 200，链接 `OllamaSetup.exe`）。
- 使用该页指向的官方 GitHub Release **v0.40.25**（published `2026-12-19T09:09:59Z`，prerelease=false）下载 `OllamaSetup.exe`；官方 Release 页面：<https://github.com/ollama/ollama/releases/tag/v0.40.25>。
- 安装包大小：**2,108,669,680 bytes**；实算与官方 release digest 一致：
  - SHA-256：`60604424688d1f4faf091db6fc83b7c995124f2f5880ef49385108cd8fad2489`
- Authenticode：**Valid**，签名者 `CN=Ollama Inc., O=Ollama Inc., L=Toronto, S=Ontario, C=CA`，签发者 DigiCert G5 CS ECC SHA384 2021 CA1，时间戳签名为 DigiCert SHA256 RSA4096 Timestamp Responder 2026 1；文件版本/产品名 `0.40.25` / `Ollama`。
- 下载通道：本机 `curl` 直连 github.com 超时后改用 GitHub CLI 官方 release asset（同一官方 release URL/文件），未使用非官方镜像/修改版。
- 安装方式：官方安装包 `/VERYSILENT /SUPPRESSMSGBOXES /NORESTART`；**当前用户安装**，安装目录 `%LOCALAPPDATA%\Programs\Ollama`，未以管理员安装、未关闭安全保护、未改 PATH/驱动/CUDA、未安装其他本地运行环境。

### 3.2 安装后实测

| 检查 | 实测 |
| --- | --- |
| `ollama --version` | `ollama version is 0.40.25` |
| 程序/服务进程 | `ollama app.exe` + `ollama.exe serve` 运行中 |
| 本地 API | `http://127.0.0.1:11434/api/tags` 实际 200，初始 models=0 后模型安装为 1 |
| 监听地址 | `Get-NetTCPConnection`：**仅 `127.0.0.1:11434`**；非 `0.0.0.0`/`::`/公网 |
| 云功能 | 未登录/未启用 Ollama Cloud/未配置任何 API Key；只调用本机原生态 `/api/chat` |
| 安装前状态 | `ollama` 不在 PATH、常见安装/模型目录均不存在、无本地视觉模型 |

Ollama 官方 Windows 文档说明原生 Windows 应用支持 NVIDIA GPU，要求 Windows 10 22H2+、NVIDIA 驱动 ≥551.61；本机 Windows 11/10.0.26300、nvidia-smi 驱动 616.56，满足。Qwen3-VL Ollama 模型库提示需要 Ollama ≥0.12.7；`ollama show` 输出 `requires 0.30.0`；实际 v0.40.25 高于两者。

安装/测试完成后，清理了安装器等待的旧后台job（这使最初由installer启动的 Ollama 进程退出），随后用官方同一可执行文件以独立常驻 `ollama.exe serve` 重新启动；`/api/version` 返回 `0.40.25`、`ollama list` 仍见模型、`127.0.0.1:11434` 仅回环监听。此为最终服务状态；模型可被下次请求按需重新加载，历史/质量测试数据不受影响。

## 4. 指定模型下载验证（真实执行）

实际执行了所有者批准的精确命令：

```powershell
ollama pull qwen3-vl:4b-instruct-q4_K_M
ollama list
ollama show qwen3-vl:4b-instruct-q4_K_M
```

没有切换模型、没有下载 2B/8B 或其他视觉模型。

| 项目 | 实测 |
| --- | --- |
| `ollama list` 名称 | `qwen3-vl:4b-instruct-q4_K_M` |
| ID / digest | ID `84f7ed8042fa`；digest `84f7ed8042fa7cdbd902f7dcb7d0370e032095047cc3244179f263b77b5bc318` |
| 大小 | registry/tags 报 **3.3 GB**；精确 bytes `3337225651`；Ollama store 目录约 3182.6 MiB；C 盘剩余约 151.3 GB（下载/安装后） |
| 架构 | `qwen3vl`；family `qwen3vl`、`clip`、`llamacpp` |
| 参数 | `4.0B`（show 的 Projector `clip` 约 415.35M） |
| 量化 | `Q4_K_M`，format `gguf`，runner `llamacpp` |
| 上下文长度 | 模型标称 262144；本次运行配置 `num_ctx=8192` |
| capabilities | `completion`、`vision`、`tools`；**vision 实际存在** |
| 视觉 projector | `clip`，415.35M，embedding 1024/dim 2560；模型内已包含，无需另装视觉组件 |
| 许可证 | Apache License 2.0 |
| 下载/存储位置 | `%USERPROFILE%\.ollama\models`；不在 Git、不纳入 Echo 数据库/普通备份；未提交模型文件 |

模型从 Ollama 官方 registry 拉取：模型 blob（约 2.5GB/4.02B Q4_K_M）+ vision projector blob（约 839MB/415M）+ template 小文件。pull 最终 `verifying sha256 digest`、`writing manifest`、`success`，退出码 0。`ollama ps` 在推理后显示 SIZE **4.4 GB**（运行时含 KV/上下文等，与磁盘文件 3.3GB 不同），`PROCESSOR=100% GPU`，`CONTEXT=8192`，`RUNNER=llamacpp`。

## 5. Echo 配置与隔离

- **原配置**：原主工作区 `echo-mechanism/.env` 存在（2026-12-17 修改，约1224 bytes，开发环境、CORS 5173 等）；本次**只读检查，没有修改/备份替换**，未动其中数据库/存储/秘密配置。
- **R3 实际运行**：旧 `alpha-demo-experience` 的 8101/8102 后端与 5181/5182 前端仍在运行；该工作树根无 `.env`，启动器会把演示模式配置注入子进程环境。未停止/重启它们，也未改其数据库。
- **本测试环境**：在新 worktree 根 `echo-mechanism/.env` 新建测试配置（已被 `.gitignore` 忽略，未入库），明确指向独立测试路径：
  - `ECHO_DATABASE_URL=sqlite:///<test-worktree>/data/ocr1b-test/echo-mechanism-test.db`
  - `ECHO_ARCHIVE_STORAGE_DIR=<test-worktree>/data/ocr1b-test/archive_files`
  - CORS 仅 `http://127.0.0.1:5191` / `http://localhost:5191`
  - `ECHO_OCR_ENABLE_EXTERNAL=false`、`ECHO_OCR_ENABLE_MOCK=false`
  - `ECHO_OCR_OLLAMA_ENABLED=true`
  - `ECHO_OCR_OLLAMA_BASE_URL=http://127.0.0.1:11434`
  - `ECHO_OCR_OLLAMA_MODEL=qwen3-vl:4b-instruct-q4_K_M`
  - `ECHO_OCR_OLLAMA_TIMEOUT_SECONDS=300`
  - `ECHO_OCR_OLLAMA_NUM_CTX=8192`
  - `ECHO_OCR_OLLAMA_NUM_PREDICT=4096`
- 没有配置任何真实 Qwen/GLM API Key；外部 OCR/AI 总开关保持关闭；没有修改系统环境变量/公网设置。
- **测试库迁移**：对新建的独立 SQLite 执行 `alembic upgrade head`，实际从 0001 升到 **`0011_ocr_structured_result`**；`archive_ocr_runs` 存在，`structured_result` 列存在。**没有升级真实10页数据库、旧 R3 演示库或原正式数据库。**
- 真实10页数据库升级的后续步骤（本轮未执行）：先完整备份数据库和受保护档案图片；确认新版本代码/迁移已合并部署；在维护窗口运行 `alembic upgrade head`（经 0010 追加 OCR 表、0011 加结构化列）；再用小样虚构页核验后再考虑真实页；不删除/重置数据库。

## 6. 实际使用的独立测试环境

| 组件 | 实际位置/端口 |
| --- | --- |
| 最新代码 | `<alpha-ocr-1b>/echo-mechanism`（从 main a0d7327 建分支） |
| 测试后端 | `http://127.0.0.1:8121`，uvicorn `app.main:app`，实际 PID 40996（重启后）；健康检查 200，schema 0011 |
| 测试前端 | `http://127.0.0.1:5191`，Vite dev（VITE_API_BASE_URL=http://127.0.0.1:8121），实际 PID 43976 |
| 浏览器 | Edge **159.0.4402.55**，独立 `--user-data-dir`，headless=new，真实 Chromium DOM/截图，CDP 仅驱动真实 UI 输入/点击；专用调试端口 9229 仅 127.0.0.1 |
| Ollama | `http://127.0.0.1:11434`，v0.40.25 |
| 测试库 | `<alpha-ocr-1b>/echo-mechanism/data/ocr1b-test/echo-mechanism-test.db`（独立、被 gitignore） |
| 测试档案存储 | `<alpha-ocr-1b>/echo-mechanism/data/ocr1b-test/archive_files` |
| 测试图片/manifest | `<alpha-ocr-1b>/echo-mechanism/data/ocr1b-test/{input,output,reference}`（100% 虚构） |
| 旧 R3 环境 | 8000/8101/8102、5181/5182 仍为原有进程/PID；未用于本次任何真实模型验收 |

测试库最终（只读核对）：`archive_pages=3`，`archive_ocr_runs=4`（A 页两次成功 + B/C 各一次），`archive_proofread_revisions=1`（A 页草稿 v1，关联到 A 第一次 run），`archive_text_versions=0`，`archive_import_failures=0`。这是测试库数字，不是真实档案库。

## 7. 真实模型实际输出的边界与不变量

- A/B/C 三页全部 `provider=ollama`、`status=succeeded`、`prompt_version=mohe_handwriting_zh_v1`；`structured_result` 通过 Pydantic 严格校验；`archive_ocr_runs.confidence` 都为 **null**，模型自评只在 `structured_result.confidence`（三页均为 `medium`）。
- A 页 v1（冷加载）实际返回 6 段合法 JSON；`raw_text` 和结构结果已写入测试 DB；旧 `ocr_raw` 仍为 null（未冒充导入原文），`page.ocr_current` 指向成功 run。
- A 页自动预填到编辑器后，人工唯一改动：`测试样本` → `校验样本`，保存草稿 v1，`source_ocr_run_id` = A v1 run id `31a0eb71-e6ed-479c-a6a0-ea6117474817`；重识别 v2 后编辑器人工草稿保留、OCR 原始区更新为 v2；重启后仍存在。
- 识别历史保留 A v1、A v2（各 125 chars）及 B/C 成功记录；没有覆盖旧 raw、没有删除人工记录、没有修改审核/授权/原声状态（三页仍待审核/未授权/私有、A 校对草稿）。
- 实际 B 页输出结构差异：`page_type` 模型返回 `text`（参考设计是 mixed；模型未识别为混合排版），`date_raw=2026-12-20`/`date_precision=day` 从可见英文行数字提取为候选；这些候选只存在结构化结果/导出 `meta.model_candidates`，没有写为已确认档案作者/日期。
- 未外发：`ECHO_OCR_ENABLE_EXTERNAL=false`，Qwen/GLM/Mock Provider 在 UI 皆为“未配置/禁用”；只调用 localhost Ollama。离线断开网络测试没有执行（不能擅自改网络），需 owner 手动验证步骤见使用手册。

## 8. 是否需要代码修复

**没有发现阻塞性接口不兼容，无需新业务代码修复。** 最新合并代码的 Ollama Provider 与真实 Qwen3-VL `/api/chat` 返回兼容；严格 Pydantic 解析、预填、人工草稿、重识别历史、重启持久化均一次通过。实测中仅观察到模型质量差异（见质量报告），不是程序错误。

部署后只读回归（代码未变）：相关后端 OCR 测试 18 passed / 6.60s；前端 22 files / 77 tests passed；前端生产构建通过；PR #28 的完整 CI 22 项此前已经 pass。本轮没有产生新的修复代码或需要重跑的迁移/业务修改。

所有模型/安装/测试数据均在独立位置；没有将安装包、模型、真实数据或测试管理员密码提交到 Git。截图证据见 [网页操作验收](R4-OCR-1B网页操作验收.md)。

## 9. 实测产物位置

- 后端/前端/浏览器运行日志、PID、临时测试库、评估数据均在 `<alpha-ocr-1b>/echo-mechanism/data/ocr1b-test/runtime` 或 `data/ocr1b-test`（忽略，不入库）。
- 脱敏/虚构证据截图入库：[A 页重启后含历史/OCR/草稿](ui-review/r4-ocr-1b/A-after-restart-history.png)、[B 复杂排版实际结果](ui-review/r4-ocr-1b/B-complex-layout-result.png)、[C 模拟手写字体实际结果](ui-review/r4-ocr-1b/C-simulated-handwriting-font-result.png)。
- 模型环境只在本机：Ollama 安装目录 `%LOCALAPPDATA%\Programs\Ollama`，模型目录 `%USERPROFILE%\.ollama`；不在 Git/普通 Echo 备份。
