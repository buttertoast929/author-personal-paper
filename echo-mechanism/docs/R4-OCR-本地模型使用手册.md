# R4-OCR-1B · 本地视觉模型使用手册

> 后续状态（2026-12-20）：R4-OCR-1B.1 已完成一张所有者提供的完全虚构真人手写图单页验收：真实本地链路通过，但严格 CER 42.00%，漏批注且把划去字当正文，**仍需人工校对，不能视为识别准确**。详见 [真人手写虚构样本验收](R4-OCR-1B.1真人手写虚构样本验收.md)。

日期：2026-12-20。适用于当前 Windows 11 本机、Ollama v0.40.25、模型 `qwen3-vl:4b-instruct-q4_K_M`。**本手册的测试账号/测试数据库只用于完全虚构资料；不要拿来处理真实私人档案。**

## 1. 现在可直接使用的测试环境

打开浏览器访问：**<http://127.0.0.1:5191>**

- 测试管理员邮箱：`ocr1b-admin@example.test`；用户名 `ocr1b_admin`；显示名“R4-OCR-1B 虚构测试管理员”；一次性测试密码见被 gitignore 的本地文件 `<alpha-ocr-1b>/echo-mechanism/data/ocr1b-test/runtime/test-account.txt`（不要提交/分享该文件）。
- 测试数据库：`<alpha-ocr-1b>/echo-mechanism/data/ocr1b-test/echo-mechanism-test.db`（独立；当前有3个虚构页、4次真实OCR成功run、1个A页人工校对草稿版本）；档案图片独立在 `data/ocr1b-test/archive_files`。
- 后端 `127.0.0.1:8121`（最新合并代码）；Ollama `127.0.0.1:11434`；旧 R3 的 8000/8101/8102、5181/5182 不是本次环境，不要用旧演示地址验本地视觉模型。
- 当前在浏览器登录后进入“管理后台 → 档案导入”即可看到3个虚构测试页 `R4-1B-A-001`、`R4-1B-B-002`、`R4-1B-C-003`；分别代表标准中文印刷体、复杂排版、模拟手写字体（非真人）。不要把这些字段/结果用于真实10页。

## 2. 日常使用（单页 OCR）

1. 登录后打开一个测试档案页 →“进入人工校对工作台”。
2. 在“识别引擎”选择 **本地视觉模型（Ollama / Qwen3-VL）· qwen3-vl:4b-instruct-q4_K_M**；确认“整页图片来源”为**处理后整页**（也可选原始扫描/当前分区）。
3. 点击 **识别本页**（有成功结果后按钮变“重新识别本页”）。等待真实模型；当前已加载时实测约4.6–7.0秒，刚重启/刚卸载后首次 OCR 实测约37秒（会随机器状况变化）。
4. 查看只读“OCR 原始文本”区域；结构化结果显示 `page_type` 与“模型自评（不是准确率）”。查看/展开“查看识别历史”可看每次 run（含失败/超时，若有）。
5. 如果页面没有人工校对、编辑器没有未保存内容，OCR 成功会自动预填工作副本（**预填不等于完成校对**，尚未创建人工版本）；已有草稿/正式人工文本或未保存编辑不会被自动覆盖，需点击“载入人工校对编辑器”并确认。
6. 对照原图修改，点击“保存草稿”或“提交校对”。草稿/提交会创建人工校对版本，并与最初载入的 OCR run 关联（`source_ocr_run_id`）；OCR 原文始终只读不被覆盖。
7. 再次“重新识别本页”：新结果追加为新 run，旧 OCR、人工草稿、审核/授权/原声状态不变。
8. 服务重启后约需几秒；刷新页面即可看到历史/ocr_current/人工草稿仍存在（浏览器会话仍有效）。Provider 下拉在刷新后会默认回到首个可用local；再次识别时需要重新选择 Ollama，历史不会丢失。

## 3. 启动、重启与停止（本机）

Ollama 已通过官方 Windows 安装器安装在当前用户 `%LOCALAPPDATA%\Programs\Ollama`；服务启动后默认监听 `http://127.0.0.1:11434`。若重启电脑或服务停了：

```powershell
# 可以在开始菜单启动 Ollama，或命令行：
$ollama = "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe"
& $ollama --version      # 应显示 0.40.25
& $ollama serve          # 若桌面应用未自行启动服务（保持终端运行或让它作为后台服务）
# 另一个终端：
& $ollama list           # 应显示 qwen3-vl:4b-instruct-q4_K_M
& $ollama ps             # 加载后应显示 100% GPU / 8192 context / llamacpp
```

不要设置 `OLLAMA_HOST=0.0.0.0`、不要把11434端口暴露到公网或转发到外网；本轮只使用默认回环监听。不要下载其他模型/升级驱动/CUDA；不要在未获所有者同意下 `ollama pull` 别的 tag。

测试后端（`<alpha-ocr-1b>/echo-mechanism` 的新代码，不是旧 R3）：

```powershell
$wt = "<alpha-ocr-1b>\echo-mechanism"  # 使用实际 worktree 的绝对位置
Set-Location "$wt\backend"
& .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8121
```

前端（另一个终端；`VITE_API_BASE_URL` 指向8121，不要用旧5173/5181）：

```powershell
$wt = "<alpha-ocr-1b>\echo-mechanism"
Set-Location "$wt\frontend"
$env:VITE_API_BASE_URL = "http://127.0.0.1:8121"
& "C:\Program Files\nodejs\node.exe" ".\node_modules\vite\bin\vite.js" --host 127.0.0.1 --port 5191 --strictPort
```

（本次部署的测试 `.env` 在 `<alpha-ocr-1b>/echo-mechanism/.env`，已被gitignore；配置 DB=`data/ocr1b-test/echo-mechanism-test.db`、CORS 5191、Ollama参数；不要覆盖原主工作区 `.env`。若要启动其他环境先确认其端口/DB，避免混用。）

停止本次测试服务：只停止监听 **8121/5191/9229/11434** 中属于本次进程的 PID，不要按整个 `python.exe`/`node.exe` 批量杀（旧 R3/其他项目可能使用）。测试后可以保留 Ollama运行；不需要用 GPU时可 `ollama stop qwen3-vl:4b-instruct-q4_K_M` 卸载显存。当前测试服务由Deployment阶段启动；重启系统后按上面命令恢复。

## 4. Ollama 与模型管理

| 操作 | 命令（使用实际安装路径） | 说明 |
| --- | --- | --- |
| 查看模型 | `ollama list` | 目标：`qwen3-vl:4b-instruct-q4_K_M`，ID `84f7ed8042fa`，3.3GB |
| 查看模型元信息 | `ollama show qwen3-vl:4b-instruct-q4_K_M` | qwen3vl/4.0B/Q4_K_M/vision，projector clip 415M，Apache-2.0 |
| 查看加载状态 | `ollama ps` | 目标应显示 4.4GB / **100% GPU** / 8192 / llamacpp；若显示CPU/部分GPU先暂停使用并检查显存占用 |
| 卸载模型释放显存 | `ollama stop qwen3-vl:4b-instruct-q4_K_M` | 不删除模型文件；下次请求再加载（首次会较慢） |
| 查看本机 API | `Invoke-RestMethod http://127.0.0.1:11434/api/tags` | 只读状态；不应出现非127.0.0.1监听 |
| 再次拉取 | **无需重下**；若确实要重新拉取，只拉同一授权 tag `ollama pull qwen3-vl:4b-instruct-q4_K_M` | 不要自行切到2B/8B/其他大模型；模型约3.3GB；下载中断可续传/检查磁盘 |

模型运行要求：Ollama≥0.12.7（当前0.40.25；model metadata requires0.30.0）、NVIDIA驱动≥551.61（当前616.56）、Windows 10 22H2+（本机Win11）。模型文件/投影器约3.3GB，运行时显存约4.4GB（ollama ps），本机实测总体已用显存峰值6828MiB/8151MiB；建议不要同时运行其他大GPU任务。模型文件不在 Git、也不在 Echo 数据库备份；可以重新下载恢复，切勿提交 GitHub。

## 5. 配置（`.env`，仅后端管理员环境）

```dotenv
ECHO_OCR_ENABLE_EXTERNAL=false
ECHO_OCR_ENABLE_MOCK=false
ECHO_OCR_OLLAMA_ENABLED=true
ECHO_OCR_OLLAMA_BASE_URL=http://127.0.0.1:11434
ECHO_OCR_OLLAMA_MODEL=qwen3-vl:4b-instruct-q4_K_M
ECHO_OCR_OLLAMA_TIMEOUT_SECONDS=300
ECHO_OCR_OLLAMA_NUM_CTX=8192
ECHO_OCR_OLLAMA_NUM_PREDICT=4096
```

- 模型名/地址/Schema版本经 `/api/chat` 请求及 DB 校验落盘；网页只能选 Provider key，不能传任意命令/路径。
- 不配置/不使用 Qwen、GLM、Mock 外部或测试 Provider；本轮无任何付费API Key，未调用付费云。要改云端模型、外部AI开关或Key，须另行所有者授权，不能在本机测试环境里自动切换。
- 测试环境不修改原 `.env`。正式库升级前必须备份 DB/受保护图片目录并按部署教程执行 Alembic upgrade；当前只验证了独立测试库0011，未升级真实10页数据库。

## 6. 识别质量与版本边界

- 已真实跑过：Ollama程序启动、模型加载与文本请求、三张虚构图图片识别、真实浏览器完整流程、重启持久化。真实手写未测；模拟手写字体（华文行楷）不是真人手写。
- 参考指标：三张虚构图合计 **CER 6.4417%**（S=5,D=8,I=8/参考326字符）；A 6.6116%，B 6.9620%，C（模拟手写字体）4.2553%。B换行/空行保留，A/C 模型把每行/段分为更多 segments 导致额外空行；A把弯引号输出为直引号，B把™输出成TM、图画描述较简略并返回 page_type=text 而非 mixed。均见质量报告；不要把这些输入样本成绩外推为所有手写/排版质量。
- 模型 `confidence=medium` 三页相同、是自评，不是准确率；不要把 medium/high 换成百分比或宣传语。
- 手工修改：测试中将 A 页“测试样本”改成“校验样本”保存草稿第1版；重识别后新 OCR 原文仍是“测试样本”，人工草稿未被覆盖。

## 7. 离线使用说明（未擅自断网）

当前模型服务只监听127.0.0.1，Echo外部开关=false、无任何云端API Key；推理只经本机localhost调用。检查时 OLLAMA 进程没有观察到非回环远程连接。但**没有执行完整断网测试**（不关闭网络/不改防火墙）。

所有者可手动验证：

1. 先确认 `ollama ps` 有模型且测试网页可打开；可以提前打开页面/登录。
2. 手动断开本机 Wi-Fi/以太网或路由器（保留 loopback 可用；不要把安全软件关闭/改防火墙）。
3. 在该测试网页选择 Ollama → 识别本页/（或已有虚构页）点击重新识别，确认仍得到真实 OCR 结果。
4. 检查 `ECHO_OCR_ENABLE_EXTERNAL=false` 且页面内部不出现外部 Provider 可用；不配置任何外部Key。
5. 重新连接网络并告知结果。若断网后提示连接失败，先检查 Ollama服务是否被系统停掉/模型路径本地；不要把此项标记为已通过。

## 8. 故障排查

| 现象 | 处理 |
| --- | --- |
| UI Ollama选项 disabled / 原因“未检测到本机服务/未找到模型” | 查 `http://127.0.0.1:11434/api/tags`，`ollama list`，必要时启动 Ollama；不要点外部云引擎 |
| 首次识别分钟级/很慢 | 模型可能重新加载/首次图片前向，看 `ollama ps` 与日志；不要同时开其他GPU任务；超时默认300s |
| 显存不足/失败 | 停止重试并检查 `nvidia-smi`/`ollama ps`；本轮峰值约6.8GB/8.15GB总显存，未出现OOM；可关闭其他GPU程序，未经所有者确认不要下载2B |
| 刷新后下拉又变local | 正常：默认首个可用Provider；手动改选 Ollama 即可，历史仍是 ollama run |
| 已有OCR但编辑器保留旧草稿 | 保护设计；仅在明确“载入人工校对编辑器”并确认后才会替换工作副本；不会删除人工版本/历史 |
| 模型输出JSON非法/错误page_id | 服务会失败保存诊断而不写入成功原文；重新识别由管理员显式发起，不无限重试；查看历史错误类型 |
| 服务重启后网页打不开 | 检查8121/5191是否监听；按第3节仅重启属于测试的进程；旧R3不能代替最新代码 |

## 9. 不要做什么

- 不要把这套测试账号/测试库当作正式数据迁移，也不要在真实10页上点识别（需另行明确确认+备份）。
- 不要修改原墨河程序/真实图片/原数据库；不要删除或重置真实库。
- 不要复制/提交模型文件、Ollama安装器、测试密码、私人正文到 GitHub；不要把本地模型上传外部。
- 不要下载其他大型模型/8B/2B、改驱动/系统CUDA、安装其他大型运行环境或调用付费API；这些均不在本次授权。
