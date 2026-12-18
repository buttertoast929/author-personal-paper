# 回声机制 · 交接文档（HANDOFF）

最后更新：2026-12-18 · 阶段 3 回声池与内容发现（分支待审阅，不自动合并）

## 1. 三分钟摘要

- **仓库/位置**：`buttertoast929/author-personal-paper` 的 `echo-mechanism/` 子项目；外层 Author Persona Lab 未改。
  仓库未改名/改可见性/另建仓库。
- **已合并基线**：阶段 0/1 PR #2（合并 `b0d8f7d`）；批处理修复 PR #3 已合并（2026-12-18T00:29:38Z，main `f77bc14`）；
  **阶段 2 PR #5 已由所有者确认并合并**（2026-12-18T01:11:29Z，合并人 `buttertoast929`，合并提交
  `93ca29d9ddfbb25605234fe8ad01cad2b0c828a8`）。合并树与 `f9bf3b7` 一致；合并后 main 的 Echo Mechanism CI
  run 50199012149 与原 `tests` run 50199012158 均 success。不要再写“PR #5 OPEN”。
- **当前开发分支**：`feature/echo-mechanism-phase-3`，基于 `f9bf3b7`（文件树等同合并后的 main）。阶段 3 已创建
  **PR [#7](https://github.com/buttertoast929/author-personal-paper/pull/7)**（OPEN、MERGEABLE / CLEAN，等待项目所有者审阅），
  **未合并、未发标签/Release**。初始实现 head `3a7d9b6437a72e86389fe7e21ce00ed930ffbeea` 的全部 CI 检查 success。
- **Issue / Milestone**：Issue [#6](https://github.com/buttertoast929/author-personal-paper/issues/6)
  `Echo Mechanism 阶段 3：回声池与内容发现`；Milestone #3 `Echo Mechanism v0.3.0`。旧 Issue #1/#4、Milestone #1/#2 保留。
- **当前版本**：`v0.3.0`。已实现阶段 3 的回声池、随机、筛选、历史今天、近期浏览去重、标签/主题偏好、
  可配置六项推荐权重与规则说明；**仍只做本地开发和虚构数据，不接真实扫描图片、不调用 AI**。

## 2. 本轮新增能力（代码入口）

- `app/core/discovery.py`：默认权重 30/20/15/15/10/10、六项 key/label/formula 文案、窗口/上限常量。
- `app/db/models.py`：新增 `Tag`、`OriginTag`、`UserTopicPreference`、`OriginView`、`DiscoverySettings`；
  `alembic/versions/0003_discovery.py` 建表、约束、默认权重行；`schema.py` → `0003_discovery`。
- `app/services/tags.py`：标签规范化/替换（最多 8）、公开标签统计。
- `app/services/discovery.py`：`public_candidate_origins`（统一先权限过滤）、`get_discovery_pool`（筛选→去重→打分→排序→
  分页）、`_compute_recommendation`（六项分量/加权分/理由）、`discovery_rules`、主题偏好、浏览记录、权重更新/审计。
- `app/api/pool.py`：`GET /pool`、`/pool/on-this-day`、`/pool/tags`、`/pool/rules`、GET/PUT `/pool/preferences`、
  POST/DELETE `/pool/views`；管理员 `PUT /admin/discovery/weights`。新 schema 在 `app/schemas/pool.py`。
- `app/schemas/origin.py`、`services/origins.py`、`services/presenters.py`：原声 `tag_names` 输入、`tags` 响应；
  标签变化与内容编辑一样回待审核并撤权；摘要带 `tags`。
- 前端：`views/EchoPoolView.vue`（真实回声池）、`views/DiscoveryRulesView.vue`（公开规则页）、
  `utils/recentViews.ts`（72h localStorage）、`AdminView.vue`（权重表单）、`SettingsView.vue`（主题偏好）、
  `OriginEditorView.vue`（标签输入）、`OriginDetailView.vue`（标签/浏览记录）、`OriginListView.vue` 标签；
  `router` 恢复真实 `/echo-pool` 并新增 `/discovery-rules`；首页/导航/版权版本 v0.3.0。
- 测试：`backend/tests/test_discovery.py`（8 项）与新增/更新测试；前端
  `EchoPoolView.spec.ts`、`PhaseThreeAdminSettings.spec.ts`、`utils/recentViews.spec.ts` 等。

## 3. 已实际验证（本地最终轮）

- 后端 `pytest -q` → **58 passed**；`ruff check .` All checks passed；`ruff format --check .` 通过；`pip check` 无冲突。
- Alembic 单头 `0003_discovery`；临时库升级/降级/再升级/模型一致；真实本地 DB 从 `0002_user_sessions` 升到 `0003_discovery`，
  `alembic current` = `0003_discovery (head)`（未删/重建库）；OpenAPI 实测 **29 paths / 36 operations**。
- 前端 `npm test` → **9 文件 / 31 passed**；`npm run build`（vue-tsc+Vite）通过（66 modules）；`npm audit` 0；
  package.json 与 package-lock 根版本 0.3.0。
- Windows 启动脚本的 Python 实现 `scripts/start_windows.py --no-browser` 实际启动 8000/5173 并健康（`.bat` 入口同一实现）。
- Edge 真实页面联调：本地数据库新建 3 段带标签/历史日期的虚构公开原声（1998-12-18、2012 年、2025-12）、
  1 段私有、1 段未到期公开胶囊，设置管理员主题偏好 ["旧信"]；`/echo-pool` 显示默认六权重、4 段通过权限过滤的候选
  （1998-12-18 83.7、2012 56.2、2025-12 33.7、原有公开 4.7），私有/未来胶囊不出现；点“历史上的今天”只剩 1998-12-18
  那 1 段；打开该原声再返回后显示“权限过滤后 4 段 · 近期浏览避让 1 段 · 当前可发现 3 段”；规则页正常显示
  “先有权限，才有推荐”、五步、六项权重和“不使用外部 AI/向量数据库/点赞排行”。
- 发现并修复：开发中 vue-tsc 对 `PUT` 方法和两个新测试的严格类型问题已修；最终浏览器/测试均通过。
  （本地真实库被添加了额外虚构样例并调整了部分 `published_at` 仅供页面演示；数据库/备份未提交）
- GitHub Actions（初始实现 head `3a7d9b6`）：Echo Mechanism CI PR run **50203609345**（后端 37s、前端 26s）success；
  push run **50203565348** success；外层 `tests` PR run **50203609249** / push run **50203565224** 的 Python 3.10–3.13
  全部 success；`gh pr checks 7` 全部 pass。后续仅 PR 元数据文档同步，最终 head 看 PR 页面最新结果。

## 4. 如何运行和验证

在 `echo-mechanism`：
- 初学者：`.\scripts\check_environment.bat` → `.\scripts\setup_windows.bat` → `.\scripts\start_windows.bat`，打开 <http://127.0.0.1:5173>。
  本地数据服务在 5173/8000；如果 8000 旧服务占用，按 docs/08 的说明关闭对应窗口后重跑 start。**不要删数据库。**
- 登录本地虚构管理员 `echo.admin@example.test` / `EchoAdmin2026!`（仅本机忽略库，不提交；密码可在代码外自行管理）。
  真实数据/生产环境不要使用这个虚构密码。
- 后台验证（`echo-mechanism\backend`）：
  `.\.venv\Scripts\python.exe -m pytest -q`、`ruff check .`、`ruff format --check .`、`alembic current`。
- 前端（`echo-mechanism\frontend`）：`npm test`、`npm run build`、`npm audit --audit-level=moderate`。
- 详情与规则：`docs/14-回声池与推荐规则.md` 是发现规则权威说明；`docs/06` 为 API；`docs/10` 为测试矩阵与最终记录；
  `docs/12` 为进度；`docs/13` 为限制；`docs/08` 为 Windows 教程。
- 本地演示：从导航“回声池”→ 看权重/推荐分/理由/标签 → 历史今天 → 筛选（年份/标签/公开时间/尚无回声）→
  打开卡片再返回看“近期浏览避让” → “读懂推荐规则”；管理员后台底部“推荐权重”（合计 100 才能保存）；
  “个人设置”底部“我感兴趣的主题”。

## 5. 已知边界/未决问题

- **没有**全文搜索、点赞/收藏/举报、通知、时间轴/年度回顾、附件、账号重置/注销/导出、后台任务、真实漂流本导入、
  AI/向量库或生产部署。推荐不用点赞/人气；`long_undiscovered` 用公开时长代理（没有曝光/点击埋点，不存浏览总量）。
- 阶段 2 折中仍存在：空库首个本地注册用户自动 admin、同账号可自审（无四眼）、单进程内存限流、Cookie Secure
  默认 false（本地 HTTP）、无生产管理员引导/密码重置、PostgreSQL 未实测。生产前需替换/加固。
- 匿名本地 recent 仅当前浏览器；登录后服务端 `origin_views` 72h，可清除；不记录原始 IP/UA。用户可传 `exclude_ids`，
  但这只能减少已授权公开候选，不能扩大候选。空候选正常 200，不降级权限。
- **预处理扫描文档**：用户此前提供了位置，但用户说先记下、后续再改；目前只记录不处理。本轮未打开/执行/导入真实扫描图片，
  未修改原脚本。阶段 4 尚未开始，需所有者明确确认范围/只读输入/独立输出/授权与脱敏后另开任务；真实资料不进公开仓库。
- 本机 `main`/`origin/main` 引用可能滞后（Git 直连 github.com 受限，本轮用 GitHub API 发布）；远程事实以 GitHub 为准，
  不要强推/重置。GitHub Issue #4 可能仍 open，阶段 2 PR #5 实际已 merged。

## 6. 下一步（需要所有者决定）

1. 审阅并确认是否合并阶段 3 PR；未经明确确认不合并、不发标签/Release。
2. 下一阶段优先级：是补全文搜索/收藏/举报/通知，还是先做阶段 4 预处理扫描文档接入，或先生产加固
   （管理员引导/四眼、共享限流、HTTPS/安全头、PostgreSQL 实测、会话清理）。
3. 阶段 4 若要处理真实数据：请明确输入目录、独立输出目录、允许的处理范围、授权/脱敏政策；不得提交真实原文/图片，
   先做只读清单、校验、dry-run 与虚构样例测试。
4. 是否调整“长时间未被发现=公开时长”代理或引入曝光埋点；是否接受默认权重/管理员权重配置方式。
5. 是否未来拆分独立 `echo-mechanism` 仓库或改名；目前保留原仓库+子目录，不擅自变更。

## 7. 风险提醒与禁止事项

- 不要删除外层旧项目、已有未提交改动；不要 `git reset --hard`、强推、删除远程分支或重写历史。
- 未经所有者明确确认：不合并 PR、不发 Release/标签、不改仓库可见性/名称、不生产部署、不接真实资料或外部 AI。
- 不提交真实漂流本、人物资料、数据库/备份、密码/API Key；测试只用虚构数据。不要绕过 Alembic 直接 `create_all`
  或删库重建；不要绕过 `publicly_visible_origin` 另写发现查询。
- 报告测试状态要区分已运行通过/失败/未运行/无法运行；本地通过不等于 CI；最终以 PR 页面 Actions 为准。
