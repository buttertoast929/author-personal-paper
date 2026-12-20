# R4-OCR-1B · 人工校对工作台真实浏览器验收

> 后续状态（2026-12-20）：R4-OCR-1B.1 已在独立单页库（5201/8131）上以一张完全虚构真人手写图重复此工作台流程：自动预填/标准稿草稿/重识别保护/重启持久化通过，严格 CER 42.00%。详见 [真人手写虚构样本验收](R4-OCR-1B.1真人手写虚构样本验收.md)；本页为当时1B记录。

日期：2026-12-20（Asia/Shanghai）。代码：合并后最新 main `a0d7327`；独立 worktree 分支 `feature/r4-ocr-1b-deploy`。
环境：**`http://127.0.0.1:5191`**（最新代码 Vite，API 指向 `http://127.0.0.1:8121`）；Ollama v0.40.25 `http://127.0.0.1:11434`；模型 `qwen3-vl:4b-instruct-q4_K_M`。独立测试 SQLite/图片目录，非真实10页、非旧 R3。

## 1. 真实浏览器与隔离证据

- 使用本机 **Microsoft Edge 159.0.4402.55** 实际启动的独立 profile；`--headless=new`、专用 user-data-dir、CDP 仅127.0.0.1:9229。用真实页面 DOM 的输入/select/button 事件完成操作，不是 jsdom、不是 API 代跑；只读 DB 查询用于佐证已由页面完成的步骤，没有用 API 写入代替任何浏览器步骤。
- 测试管理员：通过浏览器 `/register?redirect=/admin/archive` 真实表单创建**独立测试库首位管理员**并自动登录（邮箱 `ocr1b-admin@example.test`，虚构账号；密码只保存在本地被忽略的测试运行目录/交付说明，不写入 Git）。没有使用原工作区或旧演示账号。
- 新 worktree 的 `.env` 单独设置（被 `.gitignore` 忽略，不覆盖原配置）：独立 `ECHO_DATABASE_URL` 指向 `data/ocr1b-test/echo-mechanism-test.db`；`ECHO_ARCHIVE_STORAGE_DIR` 独立；CORS 5191；`ECHO_OCR_ENABLE_EXTERNAL=false`、`ECHO_OCR_ENABLE_MOCK=false`、Ollama 参数按批准值。独立测试库运行 Alembic 到 **0011**；原有真实/R3 数据库没有升级/改写。
- 隔离确认：旧 R3 端口 8000/8101/8102、5181/5182 的进程/端口保持原始；新环境只用8121/5191/9229/11434。重启只停止并重新启动属于本次测试的8121后端。

## 2. 20 个浏览器验收步骤逐项结果

| # | 要求 | 实际浏览器操作/观察 | 结果 |
| --- | --- | --- | --- |
| 1 | 以测试管理员身份登录 | 在同一 Edge 打开 `/register?redirect=/admin/archive`，真实填写邮箱/用户名/显示名/密码，点击“注册并登录”；首位用户自动成为管理员并跳转档案导入页。页面顶部显示当前操作者“R4-OCR-1B 虚构测试管理员（仅管理员）”。 | 通过（以注册页建立并自动登录；无 API 代替） |
| 2 | 打开档案管理 | 注册后真实到达 `http://127.0.0.1:5191/admin/archive`，标题“档案批量导入 · 回声机制”。 | 通过 |
| 3 | 导入虚构测试图片 | 在页面输入虚构 manifest 路径与输出目录，点击“只读预览（不写库）”：3页新页、0失败/冲突；点击“确认导入 3 页（全部保持私有）”。页面显示“导入完成：新增 3 页，跳过重复 0 页，失败 0 页”；最近页面为 A/B/C。 | 通过 |
| 4 | 打开人工校对工作台 | 从导入结果点击 `R4-1B-A-001` 链接到私有档案详情，再点击“进入人工校对工作台”，到达 `/admin/archive/pages/…/proofreading`。 | 通过 |
| 5 | 确认页面最初没有OCR原始记录 | 首次打开 A 页：页面显示“这页没有 OCR 原始记录；不会用人工文本冒充 OCR 原文，也不会自动补写”“尚无人工校对版本”“查看识别历史（0）”；独立测试库 `archive_ocr_runs=0`、`archive_proofread_revisions=0`。B/C 打开时也均为空历史。 | 通过 |
| 6 | 查看识别引擎列表 | 打开 `#ocr-provider`：本题已安装并拉取模型后的列表显示本地OCR（RapidOCR）可用、**本地视觉模型（Ollama / Qwen3-VL）· qwen3-vl:4b-instruct-q4_K_M 可用**；qwen/glm/mock 选项 disabled 并显示未配置。 | 通过 |
| 7 | 选择本地视觉模型 | 在真实 select 中设置 value=`ollama` 并触发 change；后续页面返回的 provider 为 `ollama`。 | 通过 |
| 8 | 选择处理后整页 | `#ocr-page-source` 默认 value=`page`（“处理后整页（默认）”），没有改选原始/分区。 | 通过 |
| 9 | 点击“识别本页” | 点击 `#ocr-recognize-page`（按钮实际文本“识别本页”）；请求由真实页面发出。 | 通过 |
| 10 | 等待真实模型推理 | 浏览器等待直到页面出现成功提示；A页第一次实际 DB run `started_at=04:53:53.589989Z`、`finished_at=04:54:30.894705Z`（37.305s，冷加载/首次图片）；不是Mock/硬编码。 | 通过 |
| 11 | 查看OCR原始结果 | 页面 OCR 区显示实际返回的6段A页文本（标题、正文、数字、标点、英文、编号），引擎/模型/第1次/提示词版本/时间可见。 | 通过 |
| 12 | 确认结构化结果校验通过 | 页面显示“结构化结果：page_type = text · 模型自评 confidence = medium（主观自评，不是真实 OCR 准确率百分比）”；只读DB的 `structured_result` 包含 page_id、page_type、6 个 segments、作者/日期候选、confidence、uncertain_chars、issues，并通过 Pydantic strict；`archive_ocr_runs.confidence` 为 null。 | 通过 |
| 13 | 确认文字自动预填校对编辑器 | 成功后页面提示“已预填到人工校对工作副本；预填不等于人工校对完成”；`#proofread-text` 的 value 与真实 OCR 原文一致；此时“尚未保存的修改”为 false、人工版本仍不存在、校对状态仍“未提供人工校对”。 | 通过 |
| 14 | 修改一处识别文字 | 在真实 textarea 将 `本页为完全虚构的测试样本` 改为 `本页为完全虚构的校验样本`；页面显示“有尚未保存的修改”，OCR 原始区仍保持未改的原文。 | 通过 |
| 15 | 保存人工校对版本 | 点击真实“保存草稿”按钮；页面显示“已保存草稿（第 1 版）。草稿还没有替换当前正式文本。”，校对状态变“校对草稿”，版本历史(1)；DB `archive_proofread_revisions` v1 status=draft，`source_ocr_run_id` 关联 A v1 OCR run；人工草稿含修改后文字。 | 通过（保存为草稿版本，未执行“提交校对”正式提交） |
| 16 | 再次识别同一页面 | 保持 provider=ollama，点击按钮文本“重新识别本页”；成功新增 v2，实际 DB run 耗时4.596s，历史计数变2。没有自动回退到local/mock。 | 通过 |
| 17 | 确认新OCR不会覆盖人工校对结果 | 重识别后 OCR 原始区更新为第2次原文（仍是“测试样本”），编辑器仍为人工草稿文本“校验样本”；提示“原始结果已保存；人工校对历史未被替换。已有或正在编辑的人工校对内容已保留。” DB仍只有 draft v1 人工文本，OCR v2 独立。 | 通过 |
| 18 | 查看识别历史 | 点击“查看识别历史（2）”；真实展开 `#ocr-history-panel`，显示第2次/第1次均“成功 · ollama/qwen3-vl:4b-instruct-q4_K_M · 处理后整页”，含开始/完成时间、输入图片标识、SHA256 前缀、prompt 版本及各自 OCR 原文。 | 通过 |
| 19 | 重启服务 | 停止本次测试后端原端口owner PID41632（只该测试进程；原 R3 端口/进程核查保持不变），用同一独立.env/测试库重新启动 uvicorn，新端口owner PID40996；`GET /api/v1/health` 返回200，schema 0011；前端仍运行。 | 通过 |
| 20 | 确认识别结果与人工校对版本仍然存在 | 重启后在同一真实Edge重新导航到A页 `proofreading`：无需重新导入，页面OCR原始区仍为第2次文本、编辑器仍为“校验样本”（仍“校对草稿·第1版”）、历史计数2且展开仍见第1/2次真实run；DB `archive_ocr_runs=4`、revisions=1，内容核对一致。会话仍有效。 | 通过 |

此外，B页复杂排版和 C页模拟手写字体也分别在同一真实浏览器工作台识别成功（provider=ollama、source=page），并自动预填编辑器；它们的实际输出/质量见 [识别质量实测](R4-OCR-1B识别质量实测.md)。重启后Provider下拉因“首个可用Provider”选择规则回到local；历史/OCR结果仍标识为ollama；如需再次识别需手动选Ollama，这是默认选择UI，不是历史丢失或模型回退。

## 3. 截图证据（完全虚构测试数据）

- [A 页重启后：真实OCR原文、人工草稿第1版、识别历史两次](ui-review/r4-ocr-1b/A-after-restart-history.png)
  页面上方为虚构原始图片与“处理后整页/分区”，右侧OCR区显示真实 Ollama / qwen3-vl 第2次结果及第1次历史；下方显示人工校对草稿含“校验样本”，人工历史未丢；页面顶部明确“校对：校对草稿”。
- [B 复杂排版实际结果](ui-review/r4-ocr-1b/B-complex-layout-result.png)
- [C 模拟手写字体实际结果](ui-review/r4-ocr-1b/C-simulated-handwriting-font-result.png)

截图来自 Edge CDP `Page.captureScreenshot` 实际渲染，不是手绘或模拟页面。

## 4. 验收边界/注意事项

- 本次没有对原有“真实10页”执行任何操作；独立测试库只包含3张完全虚构图，不对应任何真实漂流本。模型/测试数据没有提交 Git（除完全虚构的截图证据外）。
- 所有识别均由真实 Ollama 返回；Mock/Stub 未用于任何验收步骤。外部 Qwen/GLM 没有配置 Key、开关保持 false、未调用、未产生费用。
- 没有正式提交校对（点击的是“保存草稿”）；人工校对的**草稿版本 v1**已保存与重识别保护通过；如果所有者需要正式校对文本，可在同一测试页点击“提交校对”确认，但当前验收要求“保存人工校对版本”已满足。原有手动 review/authorization 状态未被OCR改变。
- 浏览器是真实 Edge 159 headless 模式的自动化操作（DOM setter + `click()` + 真实页面 fetch），不是人工用鼠标逐次点击的录屏；没有使用 API 或数据库写入伪称“浏览器通过”。上述每步都实际经过渲染页面；这是本轮浏览器验收方式，若需要人类鼠标/可见窗口录屏需另安排。
- 测试环境默认cookies/密码仅用于本机独立测试；不要用于正式数据。服务目前运行在8121/5191/11434，后续如果机器重启需按 [本地模型使用手册](R4-OCR-本地模型使用手册.md) 启动。
