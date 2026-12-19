# 回声机制 · 交接文档（HANDOFF）

最后更新：2026-12-19 · **档案闭环 M3（独立档案审核与 8 项授权登记）的 PR #21 待审阅（未合并）；M4 未实施**。

## 0. 最新交接（2026-12-19，档案闭环 M3）

- **所有者已批准“合并 然后继续”**：M2 PR #20 已合并，merge `b55a7cfcc23292d120f7b248d4d171008f9aef29`，合并后 main `tests` run 50499719934 与 Echo CI run 50499719957 均 success。当前远程 main = `b55a7cfcc23292d120f7b248d4d171008f9aef29`。M1/M2 均不再待审。
- **当前待审阅（M3）**：[PR #21](https://github.com/buttertoast929/author-personal-paper/pull/21) `feat: M3 独立档案审核与 8 项授权登记`；分支 `feature/archive-governance-m3`，基准 main b55a7cf。**OPEN、未合并、未发标签/Release**（最终 head/CI 见 PR 页面）。M3 完成并暂停，M4 未开始。
- **M3 状态**：只做独立档案审核与独立授权登记/撤回/到期。**M4 未实施**：没有公开/普通用户读取，没有转原声/关联已有原声/推荐/回应/下载/外部 AI 消费者，没有撤回传播到公开出口，也没有多作者/部分图片授权公开限制。已登记 `public_display` 等权限**不会自动公开/生成原声/调用外部 AI**；审核通过≠授权，授权登记≠审核通过。
- **迁移 0008**：`0008_archive_governance`（25→**28 张业务表**；`CURRENT_SCHEMA_REVISION`）新增 `archive_reviews`、`archive_authorizations`、`archive_authorization_events`；无回填、不改旧表/原声 `moderation_records`/`authorizations`；既有 `review_status`/`authorization_status` 列保留。真实库未升级/未触碰。
- **独立审核**：`archive_reviews` append-only，目标 page/entry 恰一、决定 approved/rejected/changes_requested、说明、审核人、时间；拒绝/需修改说明必填；写记录并更新目标 review_status，不动授权/可见性。API：`GET/POST /api/v1/admin/archive/reviews`。
- **独立授权**：`archive_authorizations` append-only 版本：目标 page/entry；version_no 页/条内递增且唯一；8 个独立布尔列 `permission_digital_save/internal_view/public_display/generate_origin/allow_echo/allow_recommendation/allow_download/external_ai`（中文：数字化保存、内部查看、公开展示、生成原声、他人回应、随机推荐、下载、外部 AI 处理）；必填 `basis_text`、可选 `basis_reference`/`expires_at`、撤回人/时间/原因。全 8 项=granted，部分=partially_granted，待确认/已拒绝必须全 false；登记 append 版本+registered 事件；撤回仅最新且有效，追加 revoked 版本+事件并保留权限快照；到期读取时幂等转 expired+事件；`archive_authorization_events` 记 registered/revoked/expired。API：`GET/POST /api/v1/admin/archive/authorizations`、`POST .../authorizations/{id}/revoke`。粗粒度目标 `authorization_status` 只是镜像（rejected→missing），细粒度看授权版本；审核状态保持独立。审计 `archive.review_recorded` / `archive.authorization_recorded` / `archive.authorization_revoked` / `archive.authorization_expired` 只写 scope/decision，不写依据/凭证正文。
- **M3 前端**：新增 `/admin/archive/reviews`「档案审核」（待审统计、待审页/条目列表/显示全部、审核决定+说明、审核历史）与 `/admin/archive/authorizations`「档案授权登记」（对象类型/目标、粗粒度+最新版本、8 项复选框、part/全量提示、依据/凭证/到期、登记、版本与依据列表、撤回原因/当前有效撤回）。管理员后台顶部新增入口；旧 M1/M2 页面/API/权限均保持，无新依赖。
- **M3 实际测试**：后端完整 **102 passed / 77.02s**（M2 99 + 新增 `test_archive_governance.py` 3 项：审核权限/append-only/不授权；8项部分/全量/旧版本不可撤回/重复撤回409/再授权；到期读取判定/过期不可撤回/重新登记）；Ruff 通过（96 files）；`test_migrations` 28 表、metadata compare、升降级/旧回填通过。前端 **19 files / 65 passed**（新增 `ArchiveGovernanceViews.spec.ts` 2 项，2.40s）；生产构建 **91 modules / 891ms**；OpenAPI 实测 **52 paths / 67 operations**。
- **M3 实际浏览器（无头 Edge 159，独立演示库，完全虚构）**：重启演示库应用 0008；审核页初始 待审页2/条目1/记录0，默认选中 `ARC-222B756A94`；在 UI 填说明并审核通过→记录1、待审条目0；授权页 8 个复选框、目标同一条目、尚无授权登记；勾选3/8（数字化保存/内部查看/公开展示）填依据与虚构凭证→成功第1版部分授权，审核仍审核通过；填撤回原因并确认→第2版已撤回（保留3权限快照/撤回人/原因），审核仍通过；再登记2/8→第3版部分授权，审核仍通过。独立读回：条目 review_status=approved、authorization_status=granted，授权3版 `[v3 partial(2项),v2 revoked(3项快照),v1 partial(3项)]`。授权页 375/390/683/768/1024/1366/1440/1920px 无横向溢出，审核页 375/683px 无溢出。6张截图：`docs/ui-review/archive-review-m3.png`、`archive-review-mobile-m3.png`、`archive-authorization-m3.png`、`archive-authorization-revoked-m3.png`、`archive-authorization-regranted-m3.png`、`archive-authorization-mobile-m3.png`。注：演示库原有3条早先虚构原声（created_at 11:22），M3 操作的14:41未新增；docs/25 已更正先前误称演示 `/origins` 为空的表述；自动化临时库始终 Origin=0。浏览器 script 最后的 `/admin/archive` 链接检查路径写错（有效页面为 `/admin`），M3 功能/截图/宽度验证均已完成，未将链接检查作为通过证据。
- **本地服务/数据**：http://127.0.0.1:5173（管理员）；后端 http://127.0.0.1:8000，health ok，schema `0008_archive_governance`。演示库 `echo-mechanism/data/demo-experience-20261219/echo-mechanism-demo.db` 有 1 个虚构漂流本、2 个虚构页、1 个条目、1 条审核记录、3 个授权版本；真实本地库仍为旧迁移 `0004_archive_import`，未升级/未触碰；无真实数据。
- **文档**：新增 [27-M3档案审核与授权登记操作手册](27-M3档案审核与授权登记操作手册.md)、[28-M3实际测试报告](28-M3实际测试报告.md)、[29-数据库迁移0008说明](29-数据库迁移0008说明.md)；docs/20 标 M3 状态；同步 docs/05/06/07/12/13/25、README、CHANGELOG、AGENTS。M4 需另立迁移/PR。
- **暂停点/下一步**：**M3 完成并暂停待审阅**。等待所有者查看本地审核/授权页面与 PR #21 CI 后决定是否合并、是否进入 **M4（公开出口统一权限检查、转原声/关联已有原声、撤回传播、多作者/部分图片限制等）**。未经确认不合并 PR、不开始 M4。§1 及之后为更早历史，以本节为准。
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
