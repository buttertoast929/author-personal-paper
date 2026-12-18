# 回声机制 · 交接文档（HANDOFF）

最后更新：2026-12-18 · 阶段 4 北秋漂流本独立档案导入（已合并；OCR 归档快照补丁 PR #10 待审阅）

## 1. 三分钟摘要

- **仓库/位置**：`buttertoast929/author-personal-paper` 的 `echo-mechanism/` 子项目；外层 Author Persona Lab 未改。
  仓库未改名/改可见性/另建仓库。
- **已合并基线**：PR #2 `b0d8f7d`、PR #3（批处理，2026-12-18T00:29:38Z，main `f77bc14`）、阶段 2 PR #5
  （2026-12-18T01:11:29Z，merge `93ca29d`）。**阶段 3 PR #7 已由所有者确认合并**：
  mergedAt **2026-12-18T02:00:12Z（北京时间 10:00:12）**，mergedBy `buttertoast929`，
  merge **`62ee2fe1240d4066ffd0b065474eabcdcf0134df`**；合并后 main 的 Echo CI run `50205774272` 与原 tests
  run `50205774169` success。不要再写“PR #7 OPEN/等待审阅”。
- **阶段 4 已由项目所有者合并**：**[PR #9](https://github.com/buttertoast929/author-personal-paper/pull/9)** 状态
  **MERGED**，mergedAt **2026-12-18T02:36:59Z**，merge **`a8da7fccc92c1161bdcc3d1db3e93bd18fd84ca5`**（head `bfd9d3ea`）；
  合并后 main CI Echo run `50210797546`、外层 tests run `50210797549` success；未发标签/Release。
- **当前开发分支/待审阅 PR**：`fix/echo-archive-ocr-snapshots` → [PR #10](https://github.com/buttertoast929/author-personal-paper/pull/10)
  `fix: 导入 ocr_proof 已归档的人工校对快照`（OPEN，head `3b1f629`，等待项目所有者审阅；**未合并**）。
  这是合并后只读预检发现归档 OCR 缺口而加的后续兼容修复，基于 main `a8da7fcc`，不改写已合并 PR。
- **Issue / Milestone**：阶段 4 Issue [#8](https://github.com/buttertoast929/author-personal-paper/issues/8)
  `Echo Mechanism 阶段 4：北秋漂流本独立档案导入`；Milestone #4 `Echo Mechanism v0.4.0`。
  旧 Issue #6/Milestone #3（阶段 3）保留。
- **当前版本**：`v0.4.0`；后端 65 tests、前端 33 tests、预处理兼容 5 tests；迁移 `0004_archive_import`；19 张表。

## 2. 本轮新增能力（代码入口）

- **预处理审查副本/兼容修补**：`echo-mechanism/preprocessing/预处理扫描文档.py` 与用户原脚本字节一致（修补后）；
  原目录保留 `预处理扫描文档.py.original-20261218.bak`（原 SHA-256 `F2AC...`）。最小修补：findNonZero uint8 掩码、
  findContours 2/3 返回 helper、HoughLinesP `(N,1,4)/(N,4)` helper。依赖固定 `preprocessing/requirements.txt` 与
  `requirements-ci.txt`；虚构图片兼容测试 `preprocessing/tests/test_preprocess_compat.py`（5 项）。
  完整 10 项分析（流程/读取/黑边/透视/倾斜/分区/分类/manifest/异常/兼容）见 docs/15。
- **数据库**：`alembic/versions/0004_archive_import.py`（`down_revision=0003_discovery`）新增：
  `archive_sources`、`archive_pages`、`archive_files`、`archive_text_versions`、`archive_import_failures`；
  `app/db/models.py`、`enums.py`（ArchiveProofreadStatus/ArchiveFileRole/ArchiveTextKind）、`schema.py` → 0004。
- **导入服务**：`app/services/archive_import.py`：manifest 1.0 严格校验、安全路径/可选 input_dir 覆盖、OCR 校对目录匹配、
  只读预览、预览令牌、内容指纹去重、受保护内容寻址副本、单事务写库、管理员列表/详情序列化。
  `app/schemas/archive.py`、`app/api/archive.py`（前缀 `/admin/archive`），`app/main.py` 已注册；`audit.py` 白名单元数据扩展。
- **API（6 新 paths / 7 ops）**：`POST /admin/archive/imports/preview`、`POST /admin/archive/imports`（201）、
  `GET /admin/archive/imports`、`GET /admin/archive/imports/{source_id}`、`GET /admin/archive/pages`、
  `GET /admin/archive/pages/{record_id}`、`GET /admin/archive/files/{file_id}`（受保护图片，管理员）。
  总 OpenAPI 35 paths / 43 ops。
- **配置**：`Settings.archive_storage_dir`（`ECHO_ARCHIVE_STORAGE_DIR`，默认 `echo-mechanism/data/archive_files`，忽略不提交）；
  `.env.example` 注释已加。测试 `conftest.test_settings` 指向独立 tmp 目录。
- **前端**：`ArchiveImportView.vue`（`/admin/archive`）、`ArchivePageDetailView.vue`（`/admin/archive/pages/:id`）、
  router adminOnly 两条路由、`AdminView.vue` 入口、`api/types.ts` 类型、`utils/format.ts` 校对标签；
  `App.vue` footer 0.4.0；`HomeView` 文案；`RoadmapView` 阶段 4 done；package/lock 0.4.0。
- **CI**：`.github/workflows/echo-mechanism-ci.yml` 新增 `preprocessing` job（Python 3.11、pip 安装 pinned numpy 2.4.6 +
  opencv-python-headless 5.0.0.93、运行 `python -m unittest discover -s preprocessing/tests -v`）。这是唯一改动到
  `echo-mechanism/` 之外的仓库维护文件（专属于 Echo Mechanism CI）；没有触碰外层旧项目代码/数据。
- **测试**：`backend/tests/test_archive_import.py`（7）、`archive_helpers.py`（纯 stdlib 微型 PNG/虚构 manifest/OCR 工厂）、
  前端 `PhaseFourArchiveViews.spec.ts`（2）；旧测试版本号/表集合/路径更新。
- **文档**：README/ROADMAP/CHANGELOG/AGENTS/SECURITY/CONTRIBUTING/.env.example/docs 01–17/HANDOFF；
  新增 [15](15-预处理脚本审查与兼容性.md)、[16](16-档案导入模块.md)、[17](17-Windows批量导入教程.md)。

## 3. 已实际验证（本地最终轮）

- 后端 `pytest -q` → **65 passed**（34.93s；58+7）；Ruff check/form 通过；`pip check` 无冲突。迁移 `0004_archive_import` 单头；
  临时库升级→base→再升级/模型一致通过；真实本地旧库 `0003→0004` 升级成功（未删库）；OpenAPI 35/43。
- 前端 `npm test` → **10 文件 33 passed**（1.29s）；`npm run build` 通过（70 modules、0.70s）；npm audit 0；
  package/package-lock 根 0.4.0。
- 预处理兼容 `unittest discover -s preprocessing/tests -v`（系统 Python，OpenCV 5.0.0.93 + NumPy 2.4.6）→ **5 passed**
  （0.296s）；只用虚构合成图片，中文/空格路径/黑边/Hough 两/三维/三返回模拟/透视/倾斜/分类/分区/CLI manifest 好+坏页。
- 真实 Windows 服务 + Edge（只用虚构样例）：本地旧库已升 0004，重启 `scripts/start_windows.py --no-browser` 后 health
  `version=0.4.0`/`schema_revision=0004_archive_import`。在 `/admin/archive` 填虚构 manifest/输出/OCR 根 → 只读预览
  “可新增 1 / 已存在 0 / 失败 2”（`upstream_error` + `processed_missing`）→ 确认导入提示“新增 1，跳过重复 0，失败 2”
  → 打开“虚构页_001”详情：三张受保护图片真实加载；OCR 原文两行与人工校对文本分开显示；历史日期 1952-03-12；
  visibility private、校对 done、审核 pending、授权 missing、上游标签“公开（仅来源标签）”；box 4/5/20×24。
  档案页不出现在公开/回声池（自动测试空库断言 Origin 0/pool 0；本地旧库仍有阶段2/3虚构原声所以不冒充空库）。
- 本地样例：临时 `.tmp-phase4-demo` 为虚构源（测试后删除）；被导入的虚构档案副本在忽略的 `data/archive_files`，
  本地 DB 中有 1 个虚构档案页/批次。真实扫描/OCR/数据库未提交，真实数据未导入。
- 本轮修复：requirements-ci 中文注释导致 Windows pip GBK 解码失败（改纯 ASCII）；前端授权标签测试期望修正；
  旧阶段服务迁移后 503 已安全重启；临时自动迁移库/测试产物清理。
- OCR 实际数据联调补充：`ocr_proof` 导出归档会把工作稿移入 `archives/batch_*/`，导入器现会在活动 `annotations`
  缺失时回退读取这些冻结人工校对快照（活动稿优先；`archived_at` 保存为来源时间、`engine=ocr_proof_archive`），
  无 raw OCR 时不伪造。新增第 7 个后端档案测试；用真实小目录 10 页做只读预览确认 `proofread_status=done`，
  未写入真实数据。文档里不记录实际目录名/内容。
- GitHub Actions（初始实现 head `d1563896`）：Echo Mechanism CI PR run **50210280524**（后端 29s、预处理 14s、
  前端 26s）success；push run **50210249061**（后端 29s、预处理 17s、前端 23s）success；外层 `tests` PR run
  **50210280650** / push run **50210249038** 的 Python 3.10–3.13 全部 success；`gh pr checks 9` 全部 pass（含新增
  `preprocessing` job）。后续仅 PR 元数据文档同步，最终 head 看 PR 页面最新结果。

## 4. 如何运行与验证

- 在 `echo-mechanism`：初学者 `.\scripts\check_environment.bat` → `.\scripts\setup_windows.bat` → `.\scripts\start_windows.bat`；
  打开 <http://127.0.0.1:5173>。若 8000/5173 被旧版本服务占用，按已核实的本项目 PID 停止/关闭对应服务窗口再启动；
  **不要删数据库**。启动脚本自动执行 alembic upgrade head。
- 管理员登录后：审核后台 → “北秋档案批量导入”，教程 [17](17-Windows批量导入教程.md)；或直接 `/admin/archive`。
  只需填 manifest 路径、输出目录、可选 OCR 根；先只读预览，确认后点导入。真实数据首次建议小批并先备份数据库 + `data/archive_files`。
- 后端验证（`echo-mechanism\backend`）：`pytest -q`、`ruff check .`、`ruff format --check .`、`alembic current`。
- 前端（`echo-mechanism\frontend`）：`npm test`、`npm run build`、`npm audit --audit-level=moderate`。
- 预处理兼容：系统 Python（需 OpenCV 5.0.0.93/NumPy 2.4.6；或按 requirements-ci 安装）运行
  `py -3 -m unittest discover -s .\preprocessing\tests -v`；CI 有独立 job。
- 阶段 4 API/行为细节见 docs/16；原脚本分析与 manifest 权威结构见 docs/15；数据模型见 docs/05；接口见 docs/06。
- 本地虚构样例路径若已删除不会影响档案详情（图片副本在受保护目录）；若要重走预览，重新用虚构工厂生成即可，不要用真实数据练手。

## 5. 关键边界/未决问题

- **真实数据尚未导入**：只读了用户提供的预处理脚本、目录结构/字段统计；真实扫描、OCR 正文、数据库不在 Git，不写公开
  Issue/截图。用户本轮明确要求检查/修补并开发模块，但不等于授权把所有真实文件导入；实际使用时由管理员在本地填路径并预览确认。
- 档案导入全部默认私有/待审/未授权；上游 `auth_level`/manifest 状态只作 `upstream_*` 标签，绝不授权；导入不创建 Origin、
  不进回声池。**没有**自动发布/自动审核/自动授权/转为原声/发布工作流；**没有**可视化删除/回滚/失败重试；
  本阶段未实现档案人工校对编辑或多次校对版本历史。
- 未做真实图片像素校验（仅扩展名/存在/字节/哈希/媒体类型）；源图/页图/分区缺文件/空文件/越界会失败隔离；
  非空但损坏的图片可能要另由人工确认。`annotation.meta.date` 支持空/不详/unknown/`YYYY`/`YYYY-MM`/`YYYY-MM-DD`，
  其他格式该页失败不猜测；没有 annotation=校对 missing，不是失败。
- 去重按 content_fingerprint（含 OCR/校对/日期/分类/元数据）全局唯一；同 manifest 重导跳过；同摘要不同内容冲突失败；
  新 manifest 摘要新内容同 page_id 当作新版本追加，旧版保留。同一 manifest 中重复 page_id 每条都失败，不静默覆盖。
- 备份脚本只备份 SQLite，**不含** `data/archive_files`；完整备份需要关闭服务后两者一起复制（教程写明）。
- 阶段 2 既有折中不变：首注册本地 admin、同账号自审（无四眼）、单内存限流、Cookie Secure 默认 false、
  PostgreSQL 未实测、无生产 HTTPS/管理员引导。没有外部 AI/SDK 调用。
- 原脚本已打最小补丁（代码），不是原封不动；原目录备份保留原文件。原脚本本身启发式局限（见 docs/15）没有全部重写解决；
  原始扫描文件始终未改。当前环境 OpenCV 5.0.0.93/NumPy 2.4.6 实测；其他版本矩阵未跑（CI headless 同版本）。
- 本机 `main`/`origin/main` 引用可能滞后；本轮用 GitHub API 发布/查询，远程事实以 GitHub 为准；不要强推/重置。
  旧 Issue #6/阶段 3 是否已关闭以 GitHub 为准；PR #7 已 merged，勿再称 OPEN。

## 6. 下一步（所有者决定）

1. 审阅并确认是否合并阶段 4 PR；未经明确确认不合并、不发标签/Release。
2. 是否要在本机用真实输出做小批量试导入（用户自行填路径、先看预览；先备份 DB+archive_files）；本轮没有做真实导入。
3. 下一优先级：档案人工校对/审核/授权与转为原声/发布工作流；全文搜索/收藏举报/通知；生产加固（管理员引导/四眼、
   共享限流、HTTPS、PostgreSQL、备份含档案文件）。阶段 6 的 AI 适配器仍可选且默认关闭。
4. 是否需要把 `data/archive_files` 纳入备份脚本/恢复演练、补批次删除/回滚工具；当前仅文档说明边界。
5. 是否保留 `preprocessing/` 的审计副本（含用户原脚本 836 行）及 CI 预处理 job；当前只做了最小兼容修补并测试。

## 7. 禁止/安全提醒

- 不要删除外层旧项目、已有未提交改动；不要 `git reset --hard`、强推、删除远程分支或重写历史。
- 未经所有者明确确认：不合并 PR、不发 Release/标签、不改仓库可见性/名称、不生产部署、不接真实资料或外部 AI。
- 不提交真实漂流本、扫描图片、OCR/人工正文、真实人名/地址、数据库、备份、密码/API Key；`.env`、`data/*` 已忽略。
- 不要绕过 Alembic 直接 `create_all`；不要绕过 `publicly_visible_origin` 另写发现查询；不要让档案页进入公开出口。
  不要为了“让预览通过”去修改/覆盖原图、放宽路径根或把私有档案放静态目录。
- 报告测试状态要区分已运行通过/失败/未运行/无法运行；本地通过不等于 CI；最终以 PR 页面最新 head 的 Actions 结果为准。
