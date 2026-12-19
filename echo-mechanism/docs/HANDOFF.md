# 回声机制 · 交接文档（HANDOFF）

最后更新：2026-12-19 · **档案闭环 M4（原声生成、关联已有原声、公开撤回传播）的 PR #22 待审阅（未合并）**。

## 0. 最新交接（2026-12-19，档案闭环 M4）

- **所有者已批准“合并 然后继续”**：M3 PR #21 已合并，merge `fa279d99534b563428d20cfa392ca1ddcc54a253`；main `tests` run 50501217959 与 Echo CI run 50501218033 均 success。当前远程 main=`fa279d99534b563428d20cfa392ca1ddcc54a253`。
- **当前待审阅（M4）**：[PR #22](https://github.com/buttertoast929/author-personal-paper/pull/22) `feat: M4 档案条目转原声与公开撤回传播`；分支 `feature/archive-origin-m4`，基准 main fa279d9。**OPEN、未合并、未发标签**。
- **M4 数据**：迁移 `0009_archive_origin_links`（28→**29 张表**）新增 `archive_entry_origin_links`（entry_id 唯一、origin_id 唯一、generated/linked、可空 authorization_id、linked_by、`provenance_snapshot` JSON、created_at）；无回填/不改旧表。真实库仍 `0004_archive_import` 未动；独立演示库实际升到0009。
- **M4 服务/API**：`GET /admin/archive/entries/{id}/origin-preview`（前置阻塞/警告、默认标题/正文/匿名、最新档案授权、当前关联）；`POST .../generate-origin`（生成私有/待审核/授权缺失原声草稿，作者为当前管理员，保存来源/授权快照，`source_type=archive_import`、显示名默认匿名）；`POST .../link-origin`（关联已有原声，不改原声标题/正文/作者，不重复生成）；`GET /admin/archive/origin-links`、`GET /admin/archive/origin-candidates`；均管理员、写需 CSRF+`archive:origin`限流。生成/关联门槛：条目审核 approved + 最新档案授权有效且 `generate_origin=true`；公开原声关联还需 `public_display`。快照含条目/漂流本/作者/历史时间/来源页/分区/校对版本/授权版本/依据/凭证/权限/操作人时间。
- **统一公开闸门**：`publicly_visible_origin` 增加 `archive_origin_public_gate`：有关联原声必须条目仍 approved + 最新档案授权有效且 `public_display=true`，并保留原声自身审核/授权/计划公开条件；撤回/到期后 `materialize_publications` 清空 published_at，公开/详情/推荐/池同源隐藏（匿名404）；重新授权可恢复。未逐一强制 allow_echo/recommendation/download/external_ai（仅登记）；未做附件上传/下载/通知/解除关联删除工作流。
- **M4 前端**：`/admin/archive/entries/:id/origin`「原声生成预览」；来源/正文/最新授权/阻塞与警告、生成标题/匿名选项、关联已有原声候选、关联卡片/快照/去审核授权原声详情链接；内容条目卡片新增入口。旧页保持。
- **M4 实际测试**：后端 **105 passed / 81.20s**（M3 102 + `tests/test_archive_origins.py` 3 项：预览阻塞/生成+快照；关联已有原声防重/公开原声需公开展示；公开闸门+撤回/到期传播）；Ruff 通过（101 files formatted）；前端 **20 files / 67 passed**（M3 65 + `ArchiveOriginPreviewView.spec.ts` 2项，2.48s）；构建 **93 modules / 913ms**；OpenAPI **57 paths / 72 ops**；迁移 29 表/metadata compare/升降级通过。
- **M4 实际浏览器/闭环**：无头 Edge 159，独立演示库虚构条目 `ARC-222B756A94`。授权页登记第4版部分授权（公开展示/生成原声/他人回应/随机推荐，4/8）；预览页实际可生成；UI 生成标题“虚构档案来信 · 原声草稿”→成功/关联卡片：可见性私有、审核待审核、授权未登记；快照显示 `虚构页_001·分区#1·校对第4版`、`分区#2·第4版`、`虚构页_002·整页·第1版`；原声链接 `/origins/bd94b409-364c-4e40-90e2-8debec8ab11d`。预览页 375/390/683/768/1024/1366/1440/1920px 无横向溢出，3张截图 `docs/ui-review/archive-origin-*m4.png`。
  实际公开闭环：DB 模拟该原声满足自身公开条件后匿名GET=200；通过API撤回最新档案授权(v5)→`published_at=None`、gate=false、**真正无Cookie匿名GET=404**；重新登记生成原声/公开展示/他人回应/随机推荐部分授权(v8)→匿名GET=200恢复、published_at恢复、gate=true。（先前一次用管理员 cookie opener 检查“匿名”误报200，已用无 Cookie 请求更正为404；最终演示状态为重新授权后公开。）
- **本地服务/演示状态**：http://127.0.0.1:5173（管理员）；后端 health `ok` schema `0009_archive_origin_links`。演示库有1个虚构漂流本/2虚构页/1条目/1审核/8个授权版本/1个generated关联与1个公开虚构原声（原声已模拟满足自身公开条件）；另有3条早先虚构原声。真实本地库仍 `0004_archive_import`，未升级/未触碰。
- **文档**：[30-M4操作手册](30-M4原声生成与关联已有原声操作手册.md)、[31-M4实际测试报告](31-M4实际测试报告.md)、[32-迁移0009说明](32-数据库迁移0009说明.md)；更新 docs/05/06/07/12/13/20、README、CHANGELOG、AGENTS。
- **暂停点/下一步**：**M4 完成并暂停待审阅，等待所有者查看 PREVIEW/关联/撤回传播及 PR #22 CI 后决定是否合并及后续（附件下载、通知、解除关联/删除、逐项权限在推荐/回应/下载/AI的强制）**。未经确认不合并 PR。§1及之后为更早历史，以本节为准。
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
