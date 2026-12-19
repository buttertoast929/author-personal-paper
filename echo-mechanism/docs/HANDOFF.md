# 回声机制 · 交接文档（HANDOFF）

最后更新：2026-12-19 · **档案闭环 M1（OCR 人工校对与版本历史）的 PR #19 待审阅（未合并）；M2–M4 未实施，尚未合并前按未交付处理**。

## 0. 最新交接（2026-12-19，档案闭环 M1，优先阅读）

- **远程 main**：`5268e16cc2b240ac77a3b0f7199d93307ea3ba1a`。PR #18 H1-C 已由所有者合并；此前 PR #16 H1-A、PR #17 H1-B、PR #15 成员邀请、#11–#14 等均已合并。当前无其他开放 PR。
- **当前待审阅（M1）**：[PR #19](https://github.com/buttertoast929/author-personal-paper/pull/19) `feat: M1 档案 OCR 人工校对与版本历史`；分支 `feature/archive-ocr-proofreading-m1`，基准 main 5268e16。本地功能提交 `5e08eb9`；远程代码提交（文档前）`7397134ee8a118b33ea9600c6e020db16b060293`；文档/截图随后提交同一 PR。**OPEN、未合并、未发标签/Release**。
- **先做的架构审查与总体计划**：完整审查见 [docs/20-档案闭环架构审查与实施计划](20-档案闭环架构审查与实施计划.md)。结论：复用 `archive_sources`（ImportBatch）、`archive_pages`、`archive_files`（region 行作为 ArchiveRegion 身份，不再建重复区域表）、`archive_text_versions(kind=ocr_raw)`（OCRResult），**M1 只新增 `archive_proofread_revisions` 版本链表（OCRRevision）**；M2–M4 的 ArchiveCollection/Entry/Authorization/Review/EntryOriginLink 是候选计划，尚未建表/写码。现有 `authorizations` 仅外键 origins，不复用它挂档案；现有 moderation_records 不改。一个页可多作者/多条目、条目跨页/跨区等由 M2–M4 后续独立迁移/PR 处理，本 PR 不提前实现。
- **M1 交付（后端/迁移）**：迁移 `0006_archive_proofread_revisions`（down 0005；20→**21 张业务表**；`CURRENT_SCHEMA_REVISION` 同步）。新表字段/约束/恢复自关联见 docs/05、23。旧库已有 manual proofread 回填 v1 submitted；新导入的上游 proofread 也生成 v1；OCR raw 永远只读；旧 manual 行仍作当前正式文本兼容副本（仅正式提交/恢复同步）。新管理员 API（均 admin；写需 CSRF+限流）：`GET /admin/archive/pages/{id}/proofreading`（workspace/完整历史/前后页）、`POST .../drafts`、`POST .../submit`、`POST .../revisions/{revision_id}/restore`。`expected_version_no` 乐观并发；冲突 409 不写库；唯一约束兜底并行。草稿 append-only 不替换正式文本/不改 review；提交或恢复的正文或标注变化把已审核页 `review_status` 置 pending；仅说明变化不算；draft 不可恢复。审计 `archive.proofread_draft_saved/submitted/restored` 只记版本元数据，不记正文/说明/标注。
- **M1 交付（前端）**：路由 `/admin/archive/pages/:id/proofreading`（OCR 人工校对）与 `/proofreading/history`（校对版本历史），仅管理员；档案详情加进入工作台/历史入口。中文双栏：左=原始扫描/处理后整页/分区选择、缩小放大/复位、按住拖动平移、上/下一页；右=只读 OCR raw、人工校对 textarea（保留换行段落）、选中文字标不确定/未识别并移除、校对说明、保存草稿/提交确认、dirty/离开确认；历史=所有版本/创建人/时间/说明/标注/恢复来源/全文、仅已提交可恢复为**新**正式版本；409 冲突显示“已被别人更新”+读取最新版本且不自动覆盖未保存编辑。未新增依赖、不用 localStorage 存正文。旧 `/admin/archive` 导入/详情/受保护图片功能不变，M1 不提供任何公开出口。
- **实际测试（M1）**：后端完整 **96 passed / 56.14s**（原91 + 新增5：`test_archive_proofreading.py` 4项[权限/CSRF、草稿提交/审核重置/raw不变/审计、恢复与草稿限制、两独立app并发 [201,409]] + 迁移回填1项）；Ruff format/check 通过；`test_migrations` compare_metadata 无差异；OpenAPI 实测 **44 paths/52 operations**。前端 **17 文件 / 60 passed**（原56 + 校对工作台4项，约2.36s）；`npm.cmd run build` 通过（76 modules / 830ms）。所有自动化只用临时 SQLite/虚构数据。
- **实际浏览器（无头 Edge 159，虚构演示页）**：图片 original/region `naturalWidth>0`；放大100→150%；真实鼠标拖动 `translate(38px,26px) scale(1.5)`；分区切换；保存草稿成功第2版且官方文本仍v1；提交成功第3版、OCR raw仍原两行虚构文本；历史3张版本卡；恢复第1版生成第4版，工作台文本回原v1；375/390/768/1024/1366/1440/1920px 均无横向溢出，683px 等效1366@200%无溢出。截图 6张：`docs/ui-review/archive-proofread-workbench/draft/submitted/history/restored/mobile.png`。**本轮只为独立演示库（虚构 640×880 生成图/虚构 OCR）导入并应用 0006，真实本地库未升级/未触碰**。边界：未做 Firefox/Safari、真实手机/读屏、完整 axe/WCAG 或 PostgreSQL 实测；并发只在本机 SQLite/双 app 验证；M2–M4 闭环清单尚未验证，不能宣称完成。
- **文档**：新增 [20-架构审查与实施计划](20-档案闭环架构审查与实施计划.md)、[21-OCR人工校对操作手册](21-OCR人工校对操作手册.md)、[22-M1实际测试报告](22-M1实际测试报告.md)、[23-数据库迁移0006说明](23-数据库迁移0006说明.md)；同步 docs/05/06/07、README、CHANGELOG、docs/12/13、AGENTS。M1 无真实数据迁移/无真实私人漂流本导入/无 AI 调用。
- **本地运行**：当前演示环境 http://127.0.0.1:5173（管理员可到 `/admin/archive/pages/{虚构页记录ID}/proofreading`；后端 http://127.0.0.1:8000，健康 ok，schema `0006_archive_proofread_revisions`）。演示库中该虚构页已有 v1导入、v2草稿、v3提交、v4恢复（用于验收）；真实本地库未升级/未触碰；演示账号/密码未写入文档或提交。
- **暂停点/下一步**：**M1 完成并暂停**，等待所有者查看本地工作台/版本历史与 PR #19 CI 后确认是否合并、是否进入 **M2（内容条目与多页面、多分区关联）**。M2 需独立数据库迁移/后端/前端/权限测试/文档/PR；M3 档案独立审核与授权登记、M4 转原声/关联/撤回传播尚未做。不要自动合并，不开始 M2；§1 及之后为更早历史，以本节为准。
## 1. 三分钟摘要

- **仓库/位置**：`buttertoast929/author-personal-paper` 的 `echo-mechanism/` 子项目；外层 Author Persona Lab 未改。
  仓库未改名/改可见性/另建仓库。项目版本仍为 `v0.4.0`，未创建新 Release/标签。
- **已合并到 main**：
  - PR #2 `b0d8f7d`，PR #3（批处理 ASCII/CRLF）2026-12-18T00:29:38Z；
  - 阶段 2 PR #5：2026-12-18T01:11:29Z，merge `93ca29d`；
  - 阶段 3 PR #7：2026-12-18T02:00:12Z，merge `62ee2fe`；合并后 Echo CI run `50205774272`、tests `50205774169` success；
  - **阶段 4 PR #9**：mergedAt **2026-12-18T02:36:59Z**，merge **`a8da7fccc92c1161bdcc3d1db3e93bd18fd84ca5`**；合并后 Echo CI `50210797546`、tests `50210797549` success；
  - **OCR 归档快照补丁 PR #10**：mergedAt **2026-12-18T03:25:48Z**，merge **`0cabff4336fe7a2dbfe5cd7005575e2daef3600c`**；
    合并后 Echo CI push `50217088315`、tests push `50217088370` success。
  - **独立质量审计修复 PR #11**：mergedAt **2026-12-18T09:03:07Z**，merge **`cea104c82e9ea65fbc3dc28a799260314600cb8b`**（当前 main）；
    合并后 Echo CI `50262383142`、tests `50262383257` success；其最终 head `525098b` 的 22 项检查全部通过。不要再写 PR #11 待审阅。
- **P2-07 分页修复 PR #12 已合并**：mergedAt 2026-12-18T09:19:10Z，merge `ad850691`；合并后 main CI success。四个“我的内容”视图已读取全部页
  （`api/pagination.ts::fetchAllPages`，7 项前端回归）；当前分支不再以旧“PR #12 待审阅”为准。
- **Issue / Milestone**：阶段 4 Issue [#8](https://github.com/buttertoast929/author-personal-paper/issues/8)；
  Milestone #4 `Echo Mechanism v0.4.0`；旧 Issue #6/Milestone #3 保留。
- **当前版本/数据**：`v0.4.0`；迁移 `0004_archive_import`，19 张业务表；OpenAPI 35 paths / 43 ops。
- **交付**：[测试与修复报告](测试与修复报告.md)（逐项证据、修复内容、验证命令、实际结果、未解决项）；
  接管更新已写入报告顶部。上次全量测试：后端 **84**（本次全新 Python3.11 venv 实跑）、前端 **46**（13 files）、预处理 **5**（此前结果）。

## 2. 本轮（独立质量审计）做了什么

- 按用户 20 项检查实际执行测试/构建/脚本验证，并独立阅读前后端/脚本/CI/文档。未添加新产品功能，未删失败测试、未放宽权限。
- **已修复 3 个 P1**：
  1. 原声编辑页对默认私有/公开原声必 422（`member_identifiers: []` 发包与后端非 selected 校验冲突）→
     前端只在 selected 时发送；后端空名单宽容/清旧名单、非空仍仅 selected；回声同规则。组件+API 回归新增。
  2. 空库并发注册可产生多个 admin → `register_user` 使用 SQLite `BEGIN IMMEDIATE` / PostgreSQL `advisory_xact_lock`
     串行化首用户判定；并发 Barrier 回归（修复前 5/5 次两个 admin，修复后恰 1 admin+1 user）。
  3. 备份遗漏档案图片副本 → `backup_database.py` 生成 DB 备份 + `<名>-archive_files`，按备份库 `archive_files`
     校验安全路径/存在/大小/SHA-256 后复制；失败不留半套备份；`closing()` 修复 Windows SQLite 连接锁清理；
     新增独立目录恢复与失败清理回归。`backup_entry.py` 提示同步。
- **已修复 8 个 P2**：档案图片 URL 跟随 `VITE_API_BASE_URL`；关系树 `max_depth=20`；编辑加载失败不显示空白表单；
  退出成功必回首页卸载残留管理员视角数据、失败保留登录态并提示（401 才清本地会话）；已归档原声隐藏无效操作和回复表单；
  Echo CI 加 Python 3.11–3.14 矩阵与 Windows batch job；README 手写 `py -3.11` 改 `py -3`；
  Node 25 不再被版本门禁/engines 误放行（只接受 24.15+ 的 24.x 或 ≥26）。
- **已修复 3 个 P3**：私有标签不再可通过 `PUT /pool/preferences` 探测（白名单只取当前公开标签）；
  `tag="  "`/`"#"` 从 500 改为 422；PowerShell 下 `npm.ps1` 受阻的文档改用 `npm.cmd`/命令提示符说明。
- **关键新增回归**：`tests/test_quality_regressions.py`（并发管理员、空成员 PATCH、标签偏好探测、空白标签 422）、
  `tests/test_echo_management.py`（回复/编辑重审/重提/归档端到端）、`test_windows_scripts.py` 的 9 个 Node 门禁参数化、
  `test_backup.py` 的完整备份恢复+失败清理；前端 `OriginEditorView.spec.ts`（2）、Auth store +2、
  archived/退出 app 级 +2、归档详情 URL 绝对地址断言、`apiUrl` 导出。
- **真实运行结果**：Python 3.11.3 全套 **81 passed**（40.07s）；Python 3.12.14 临时 venv（本地 App Control
  阻止 cp312 SQLAlchemy 扩展后按 setup 的纯 Python 回退重装）**81 passed**（39.94s）；审计时前端 **11 文件 39 passed**；
  接管后 P2-07 修复新增 7 项 → 前端 **13 文件 46 passed**（build 71 modules/734ms、audit 0）。
  build 通过（70 modules，676ms）；npm audit 0；预处理 **5 passed**；Ruff check/format 通过；pip check 无冲突；
  `check_environment.bat --no-pause` 实跑 exit 0；备份/编辑/退出/归档/并发/过滤等定向回归全部通过。
- **Echo CI（PR #11 初始代码 head e8ffd38）全部 success**：PR run **50219853164**（7 个 job：后端 3.11 37s、
  3.12 38s、3.13 42s、3.14 44s、前端 26s、预处理 12s、**Windows 环境检查批处理入口** 40s）；push run
  `50219828109` success。`gh pr checks 11` 全部 pass。文档同步后最终 head 以 PR 页面为准。

## 3. 上一阶段（已合并）稳定能力与关键入口

- **预处理兼容审查**：`preprocessing/预处理扫描文档.py` 与用户原脚本修补后字节一致；原目录留有
  `预处理扫描文档.py.original-20261218.bak`。最小修补 findNonZero dtype、findContours 2/3 返回、
  HoughLinesP `(N,1,4)/(N,4)`；requirements.txt / requirements-ci.txt 固定 OpenCV 5.0.0.93 + NumPy 2.4.6；
  `preprocessing/tests` 5 项虚构图片测试；详细 10 项分析见 docs/15。
- **数据库/导入服务**：`alembic/versions/0004_archive_import.py`（down_revision `0003_discovery`）新增
  `archive_sources/archive_pages/archive_files/archive_text_versions/archive_import_failures`；
  `app/services/archive_import.py`：manifest 1.0 严格校验、安全路径/可选 input_dir 覆盖、OCR 目录匹配、
  只读预览/令牌、内容指纹去重、受保护内容寻址副本、单事务写入、失败隔离、管理员查询序列化。
  OCR 活动 annotation 缺失时回退 `ocr_proof/data/archives/batch_*/*.json` 冻结人工终稿快照（活动稿优先；
  `archived_at` 保存为来源时间、`engine=ocr_proof_archive`；无 raw 不伪造）。真实数据只做过一次 10 页只读预检查，
  未写入真实档案；新预处理输出仅保存在用户本地非仓库目录。
- **API**：`/api/v1/admin/archive` 下 6 paths / 7 ops（preview/commit、批次/页面/文件）；总 OpenAPI 35/43。
- **配置**：`Settings.archive_storage_dir`（`ECHO_ARCHIVE_STORAGE_DIR`，默认 `echo-mechanism/data/archive_files`，忽略）；
  测试 `test_settings` 用独立 tmp 目录。**备份现在覆盖 DB + 档案图片副本**（见 P1-1c）。
- **前端**：`/admin/archive` 导入预览/确认、`/admin/archive/pages/:id` 私有详情；Vue 3 + TS + Vite + Pinia。
  版本 footer 0.4.0；archive 路由 adminOnly；`apiUrl` 统一 API 基址。
- **文档**：README/ROADMAP/CHANGELOG/AGENTS/SECURITY/CONTRIBUTING/.env.example/docs 01–17 + 本报告；原脚本分析 docs/15；
  档案导入 docs/16；Windows 批量教程 docs/17；审计报告 docs/测试与修复报告.md。

## 4. 如何运行与验证（当前最新）

- 初学者：在 `echo-mechanism` 目录用 **Windows Terminal（PowerShell/cmd）** 运行
  `.\scripts\check_environment.bat` → `.\scripts\setup_windows.bat` → `.\scripts\start_windows.bat`。
  Python 3.11–3.14（本机/CI 实测）；**Node 24.15+ 的 24.x 或 ≥26，不要 25**；npm 12.2.3+。
  需要 Windows x64；原生 ARM64 不在当前依赖支持范围。
- PowerShell 执行策略阻止 `npm.ps1` 时使用 `npm.cmd`（或命令提示符）；不要关闭系统安全功能。
- 若 8000/5173 被**本项目之前的服务**占用，先关闭对应日志窗口/核实项目 PID；不要删数据库。脚本自带端口检查，
  已运行会提示直接访问 <http://127.0.0.1:5173>，不会杀掉已有进程。`start_windows.py --no-browser` 是可用实现。
- 后端验证（`echo-mechanism\backend`）：`.\.venv\Scripts\python.exe -m pytest -q`；`ruff check . ..\scripts`；
  `ruff format --check . ..\scripts`；`alembic current`；`pip check`。`pytest` 只用临时库/虚构数据。
- 前端验证（`echo-mechanism\frontend`）：`npm.cmd test`；`npm.cmd run build`；`npm.cmd audit --audit-level=moderate`。
- 预处理兼容：系统 Python（OpenCV 5.0.0.93/NumPy 2.4.6）`py -3 -m unittest discover -s .\preprocessing\tests -v`；
  CI 另有独立 preprocessing job（headless 同版本）。
- 导出测试/审计前若服务开着写文件冲突，按核实的项目 PID 树停止 `scripts/run_service.py` 的两个 wrapper，
  编辑完用 `backend\.venv\Scripts\python.exe scripts\start_windows.py --no-browser` 重启；不要强杀无关进程。
- **备份/恢复**：`scripts\backup.bat` 生成 `backups\echo-mechanism-<stamp>.db` 与（有档案时）
  `...-archive_files\`；已验证独立目录恢复可读取档案图片。恢复必须在服务停止后同时恢复两者，并把
  `ECHO_ARCHIVE_STORAGE_DIR` 指向恢复后的图片根（或复制到默认 `data/archive_files`）。只恢复 DB 会 404。
- 无对应 / 失败 / 被攻击的细节请看 [测试与修复报告](测试与修复报告.md)、docs/10、docs/13。

## 5. 关键边界与未决问题（不要遗忘）

- **真实数据未自动导入**：本轮测试/修复只用虚构临时数据和合成图；真实本地样例的数据库/档案副本仍只在忽略目录中。
  不提交真实扫描/OCR/数据库/备份/秘密；不自动调用外部 AI。
- **真实档案数据仍全默认私有**：`visibility=private`、`review_status=pending`、`authorization_status=missing`；
  上游 `auth_level`/manifest authorization 只作 `upstream_*` 标签，不能授权；不创建 Origin、不进回声池。
- **质量审计遗留（详见报告 §8）**：
  - P2-01 成员添加 `member_identifiers` 可枚举账号并回显 display_name/username（需邀请令牌/不可枚举 ID 的设计改动，未修）；
  - P2-07 原固定 50/100 列表限制已由 PR #12 修复（待审阅）；P2-08 展示时区只在部分页面生效；
  - P2-12 Windows 原生 ARM64 不支持 psycopg-binary（仅 x64 wheel）；P3 `parent_echo_id` 存在性差异、
    stale venv 复用、启动失败前端超时不清理本次后端/日志不落盘、错误与空状态同显、Auth ARIA、对比度、近期浏览静默失败等。
  - 无 coverage.py 百分比；真实浏览器多端/PostgreSQL 并发锁/完整 setup Windows CI 未验证；不要将本地/CI 通过当生产验收。
- **阶段 2/3 既有折中不变**：首注册本地 admin（并发修复仅保证恰一个 bootstrap admin）、同账号自审无四眼、
  单进程内存限流、Cookie Secure 默认 false、无 HTTPS/CSP/HSTS、无密码重置/账号注销、PostgreSQL 未实测、无后台调度器。
- **预处理脚本局限**（docs/15）：启发式阈值/置信度固定、先裁边后透视可能不触发、倾斜>20°忽略、原脚本某些异常不友好；
  没有改原始扫描；3 处最小兼容修补仍保持。用户真实 OCR 数据仅只读预检 10 页；本轮未重读/输出真实内容。
- **GitHub 操作**：本地 main/origin ref 可能滞后，远程事实以 GitHub API 为准；不要强推/重置/改写已合并 PR。
  PR #7/#9/#10/#11 均 MERGED；PR #12 待审阅。Issue #6/#8 关闭状态以 GitHub 为准。
- **历史 run 仅作历史**：阶段 2/3/4 各合并后 main CI 均 success（见 §1）；PR #11 初始 head CI success；
  最终同步文档后的 head 结果看 PR 页面。不要引用旧“PR #7 OPEN / PR #9 未合并 / PR #10 待审阅”。

## 6. 下一步（所有者决定）

1. 审阅是否合并 **PR #12**（P2-07 列表分页）；未经明确确认不合并、不发标签/Release。合并前看其最终 head CI 是否仍全 pass。
2. 是否按优先级继续处理：成员邀请/账号探测（P2-01，最高优先级待决；需要邀请令牌/不可枚举 ID 的设计决定）、时区统一（P2-08）、
   Windows ARM64/可选 PostgreSQL 依赖（P2-12），以及低危遗留 P3。
3. 是否在本机用真实预处理输出试导入（用户自己确认范围；先运行 `backup.bat` 生成包含 DB+档案图片的备份；
   先只读预览再确认；初次建议小批）。本轮不代替所有者做真实数据迁移。
4. 是否推进阶段 5 生产加固（管理员引导、四眼、共享限流、HTTPS、PostgreSQL、备份恢复演练），
   或先做档案人工审核/授权/发布工作流、全文搜索/收藏举报等未实现功能；阶段 6 AI 适配器仍可选默认关闭。
5. 是否保留 `preprocessing/` 审计副本与 CI job；当前保留，不要无故重写原脚本。

## 7. 禁止/安全提醒

- 不删除外层旧项目/他人未提交修改；不 `git reset --hard`、不强推/删除远程分支/改写历史。
- 未经所有者明确确认：不合并 PR、不发 Release/标签、不改仓库可见性或名称、不生产部署、不接真实资料/外部 AI。
- 不提交真实漂流本、扫描图、OCR/人工正文、真实人名/地址、数据库、备份、密码/API Key；`.env`、`data/*`、`backups/*` 已忽略。
- 不绕过 Alembic 直接 create_all；不绕过 `publicly_visible_origin` 另写发现查询；不让档案进入公开出口；
  不为了通过预览放宽路径根/覆盖原图/把私有档案放静态目录。
- 报告测试状态要区分已运行通过/失败/未运行/无法运行；本地通过不等于 CI，最终以 PR 页面最新 head 的 Actions 为准。
