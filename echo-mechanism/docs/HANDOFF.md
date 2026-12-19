# 回声机制 · 交接文档（HANDOFF）

最后更新：2026-12-19 · **档案闭环 M2（漂流本、内容条目与多页/多分区来源）的 PR #20 待审阅（未合并）；M3–M4 未实施**。

## 0. 最新交接（2026-12-19，档案闭环 M2）

- **所有者已批准“合并 然后继续”**：M1 PR #19 已合并，merge `ceedb2429dbc8376cfa93ac0a59bfe41176bb7eb`，随后 main `tests` 与 `Echo Mechanism CI` 均 success（push run 50497689210 / 50497689169）。当前远程 main = `ceedb2429dbc8376cfa93ac0a59bfe41176bb7eb`。
- **当前待审阅（M2）**：[PR #20](https://github.com/buttertoast929/author-personal-paper/pull/20) `feat: M2 档案漂流本、内容条目与多页多分区来源`；分支 `feature/archive-entry-m2`，基准 main ceedb24。**OPEN、未合并、未发标签/Release**（最终 head/CI 以 PR 页面为准）。M1 PR #19 已合并，不再待审。
- **M2 状态**：只实现漂流本/页面归属/内容条目/多页多分区来源与管理员中文工作台。**独立审核决定、8 项档案授权登记与依据、部分授权公开、转原声/关联已有原声/撤回传播（M3–M4）均未实施**；M2 条目默认 `review_status=pending`、`authorization_status=missing`，不创建 Origin、不公开；`usage_scope` 只是备注不是授权。不得把 M2 通过当作闭环完成。
- **M2 后端/迁移**：迁移 `0007_archive_entries`（21→**25 张业务表**；`CURRENT_SCHEMA_REVISION`）新增 `archive_collections`、`archive_collection_pages`、`archive_entries`、`archive_entry_sources`。不修改/回填旧表；既有页面保持未归属，由管理员新建漂流本后归入。一页至多一本（跨本 409）；条目来源可为同页多个 region 分区和跨多页，来源按提交顺序 `ordinal`，验证页属本漂流本、region 属该页、校对版本属该页且 submitted；未指定修订自动取该页最新 submitted（不用草稿），重复来源 422。页面被条目来源引用时移出漂流本 409。`archive_entries` 保存唯一编号（自动 ARC-… 或手填，≤64）、7 类型、作者显示名、可空且仅显式选择的 `author_user_id`（绝不按姓名自动匹配）、可未知的真实日历时间、原始/校对文字快照、备注、`usage_scope` 备注、独立 pending/missing；更新任何字段/来源把 review 回 pending，不改 authorization。详见 docs/05、24、25、26。
- **M2 API（全部管理员；写需 CSRF+`archive:metadata` 限流）**：`GET/POST /admin/archive/collections`、`GET/PATCH /collections/{id}`、`POST/DELETE /collections/{id}/pages/{record_id}`、`GET/POST /admin/archive/entries`（可按 collection_id 滤）、`GET/PATCH /entries/{id}`；共新增 5 paths/10 ops；OpenAPI 实测 **49 paths/62 operations**。匿名 401/普通用户 403；无公开出口，不写原声/授权表。审计仅 scope/count 元数据，不记正文/备注/来源全文。
- **M2 前端**：新增 `/admin/archive/library` 档案工作台（统计、漂流本列表、新建、已导入页列表）、`/collections/:id` 漂流本详情（改信息、归入/移出页面、受保护页面卡片、条目列表）、`/pages/:id/browse` 页面浏览器（原图/整页/分区切换、分区缩略图、只读 OCR 原文与当前正式校对、上下页）、`/entries` 内容条目管理（按漂流本筛选）、`/entries/new`、`/entries/:id/edit` 新建/编辑条目。管理员后台顶部、旧档案页详情、档案工作台有入口。编辑页可勾选同页多个分区+跨页整页，作者显示名/可选现实账号分离，历史时间、文字快照（创建可留空→后端自动按来源拼接）、备注；保留旧 M1 校对/版本/导入/受保护图片/所有旧页面。
- **M2 实际测试**：后端完整 **99 passed / 64.66s**（M1 96 + `tests/test_archive_entries.py` 3 项）；Ruff 通过（91 files formatted）；`test_migrations.py` 6 项（25 表、metadata compare []、升级降级、旧 0005→0006 回填）；前端 **18 files / 63 passed**（M1 60 + `ArchiveM2Views.spec.ts` 3 项，2.17s）；生产构建 **87 modules / 851ms** 通过。所有自动化只用临时 SQLite/虚构数据。
- **M2 实际浏览器（无头 Edge 159，独立演示库，完全虚构）**：演示库重启应用 0007；工作台初始 2 个虚构页/0 漂流本/0 条目；在 UI 新建“虚构秋日漂流本（M2 验收）”，把 `虚构页_001` 与 `虚构页_002` 归入（2 页）；在新建条目勾选页1分区#1+#2+页2整页，提示“已选择 3 个来源记录”；填作者“作者不详（虚构）”、书信、1952 年并创建，实际到编辑路由，自动编号 `ARC-222B756A94`，raw/proofread 快照自动包含两页文字；API 读回 3 来源 `(1,虚构页_001,分区#1,v4),(2,虚构页_001,分区#2,v4),(3,虚构页_002,整页,v1)`，`pending/missing`，`/api/v1/origins` 为空。条目列表显示 3 来源；页面浏览器 2 个分区、大图 naturalWidth=640、切分区 #2（260×320）实际加载。档案工作台在 375/390/683/768/1024/1366/1440/1920px 均 scrollWidth==innerWidth。6 张 M2 截图：`docs/ui-review/archive-library-m2.png`、`archive-collection-detail-m2.png`、`archive-entry-editor-m2.png`、`archive-entry-list-m2.png`、`archive-page-browser-m2.png`、`archive-library-mobile-m2.png`。边界：未做 Firefox/Safari、真实手机/读屏、完整 axe、PostgreSQL；未在浏览器专测 PATCH/移出 409 UI（后端/单测覆盖）。
- **演示环境/数据**：http://127.0.0.1:5173（管理员）；后端 http://127.0.0.1:8000，health ok，schema `0007_archive_entries`；独立演示库 `echo-mechanism/data/demo-experience-20261219/echo-mechanism-demo.db` 现有 2 个虚构页（第二页/第二分区及受保护图片为验收临时生成并写入演示存储，仅虚构）与 1 个虚构漂流本、1 个条目。真实本地库未升级/未触碰（仍是旧迁移 0004）；真实私人资料未导入/未使用。演示账号/密码未写入文档或提交。
- **文档**：新增 [24-M2漂流本与内容条目操作手册](24-M2漂流本与内容条目操作手册.md)、[25-M2实际测试报告](25-M2实际测试报告.md)、[26-数据库迁移0007说明](26-数据库迁移0007说明.md)；docs/20 已标 M2 状态；同步 docs/05/06/07/12/13、README、CHANGELOG、AGENTS、HANDOFF。M1 docs/20–23 保留作历史参考资料。
- **暂停点/下一步**：**M2 完成并暂停待审阅**。等待所有者查看本地工作台/详情/浏览器/条目与 PR #20 CI 后决定是否合并、是否进入 **M3（档案独立审核与授权登记：8 项权限、依据、部分授权/混合作者限制）**。未经确认不合并 PR、不开始 M3/M4。当前 main 仅含 M1；M2 只在 PR #20 分支。§1 及之后为更早历史，以本节为准。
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
