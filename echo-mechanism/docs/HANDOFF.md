# 回声机制 · 交接文档（HANDOFF）

最后更新：2026-12-18 · 阶段 2 核心业务闭环（分支待审阅，不自动合并）

## 1. 给下一位接手者的三分钟摘要

- **在哪工作**：仓库 `buttertoast929/author-personal-paper` 的 `echo-mechanism/` 子项目；外层原
  Author Persona Lab 保持不动。仓库没有改名/改可见性/另建仓库。
- **已合并基线**：PR #2（阶段 0/1）合并提交 `b0d8f7d90d8b27c0b699f01a4197a03e74ef414c`；
  PR #3（批处理 ASCII/CRLF 修复）已于 **2026-12-18T00:29:38Z 合并**，合并后远端 main 为
  `f77bc1454af8fa566c35a94b7acec4d2627bcb5a`。旧文档中的“PR #3 OPEN”已纠正。
- **当前开发分支**：`feature/echo-mechanism-phase-2`，从 `52296d1`（其文件树等同已合并 main）创建。
  本轮代码/文档/测试都在该分支；未合并 `main`，未发标签/Release。
- **本轮 Issue / 里程碑**：Issue #4 <https://github.com/buttertoast929/author-personal-paper/issues/4>；
  Milestone #2 `Echo Mechanism v0.2.0`。旧 #1/Milestone #1 保留。
- **本轮 PR**：[PR #5](https://github.com/buttertoast929/author-personal-paper/pull/5)（`feature/echo-mechanism-phase-2` → `main`），
  **OPEN、MERGEABLE，未合并**；未经项目所有者确认不得合并。实现提交 `4a52e97` 的 Echo Mechanism CI PR run
  [50198184431](https://github.com/buttertoast929/author-personal-paper/actions/runs/50198184431) 与 push run
  [50198139012](https://github.com/buttertoast929/author-personal-paper/actions/runs/50198139012) 均 success（后端 32s/28s、
  前端 20s/21s），外层 `tests` 运行 50198184315 / 50198138849 四矩阵也 success；最新文档提交后的检查见 PR 页面。
- **当前能力**：阶段 2 全栈真实闭环已实现并本地验证：注册/登录/退出、Argon2id/HttpSession/Cookie/CSRF/限流、
  原声、管理员审核、作者授权确认/撤回、公开列表/详情、回声/回复/递归树、匿名、指定成员、私有、延迟时间胶囊、
  授权管理、我的原声/回声、设置和基础审核后台。仅使用虚构测试/联调内容。
- **没有做什么**：回声池/搜索/标签/收藏/举报/通知/附件上传下载/密码重置/账号注销/后台任务/真实漂流本/ AI /
  PostgreSQL 实测 / Docker / 生产部署。不要把这些说成已完成。

## 2. 开始新会话必读与必查

先读 `AGENTS.md`、`README.md`、`ROADMAP.md`、`docs/12-开发进度.md`、`docs/13-已知问题.md` 和本文件。
在仓库根只读运行：

```powershell
git status --short --branch
git log -5 --oneline --decorate
git branch --show-current
```

确认没有新的用户未提交修改；不要覆盖/重置/强推/删除远程分支。阶段 3 从最新合并结果新建 `feature/*`，
不得在 `main` 直接开发；本阶段 PR 未获确认前不合并，也不开始改写已发布迁移历史。

## 3. 系统在哪里、怎么启动

- 后端入口：`backend/app/main.py`（`create_app`，挂 6 个 router，OpenAPI 22 paths/27 ops）；
  配置 `backend/app/core/config.py`；模型 `backend/app/db/models.py`；迁移 `backend/alembic/versions/0002_user_sessions.py`。
- 关键服务：`app/services/access.py`（统一权限/有效授权/树可见集合/幂等 published_at）、
  `origins.py`（原声/授权事务）、`echoes.py`（回声/回复/环与深度/树/我的）、`moderation.py`（审核）、
  `presenters.py`（匿名/管理字段序列化）、`users.py`（注册/登录/会话/资料）、`audit.py`（白名单审计）。
- API：`app/api/{auth,users,origins,echoes,admin,deps}.py`；请求/响应模型 `app/schemas/`。
- 前端入口：`frontend/src/main.ts`、`App.vue`、`router/index.ts`（导出 `installAuthGuard` 供测试安装真实守卫）、
  `api/client.ts`、`api/types.ts`、`stores/auth.ts`、`stores/system.ts`、`components/EchoNode.vue`、各真实页面。
- Windows 用户入口：`scripts/check_environment.bat` → `setup_windows.bat` → `start_windows.bat`；备份 `backup.bat`。
  本次本地联调通过 `scripts/start_windows.py --no-browser`（相同中文逻辑）执行并已实际启动/升级库。
- 地址：前端 <http://127.0.0.1:5173>，后端 <http://127.0.0.1:8000>，接口文档 <http://127.0.0.1:8000/docs>。
- 本地数据：`data/echo-mechanism.db`（已升 0002，含本轮虚构联调账号/内容）；备份 `backups/`。两者均 gitignore；
  `.env` 被忽略，模板 `.env.example` 已同步新配置。不要提交数据库/备份/密钥。

`.bat` 入口只允许 ASCII、无 BOM、CRLF；中文输出与复杂逻辑在 `check_environment.py`、`setup_windows.py`、
`start_windows.py`、`backup_entry.py`、`run_service.py` 中。不要恢复中文 `.bat`（真实用户终端曾复现解析截断）。
SQLAlchemy 纯 Python 自动回退与 `@rollup/wasm-node` 保留，除非目标环境重新验证。

## 4. 已验证事实（本地，当前分支）

- 后端最终 `pytest -q`：**50 passed**（原 33 + test_auth 6 + test_echo_rules 4 + test_permissions 6 + test_workflow 1）。
  `ruff check .` / `ruff format --check .` 通过；`pip check` 无冲突。
- Alembic：单头 `0002_user_sessions`；临时库升级/降级/再升级、模型 `compare_metadata` 无差异；真实本地
  `0001_echo_core → 0002_user_sessions` 由启动脚本升级（未删/重建库）；`alembic current` 0002_user_sessions (head)。
- 前端：`npm test` → **6 文件 / 22 passed**；`npm run build` 通过（vue-tsc + Vite，61 modules）；`npm audit` 0。
- 依赖：backend requirements.lock 新增 argon2-cffi 25.1.0 / argon2-cffi-bindings 26.2.0 / cffi 2.1.1 / pycparser 3.12；
  本机实际 import、hash、verify 成功；前端 package/lock 根版本 0.2.0，无新增前端依赖。
- 真实浏览器（Edge）：注册虚构管理员 → 创建公开原声（年份精度）→ 确认授权 → 后台填说明并通过 → 公开列表 →
  提交公开回声 → 审核 → 点击“回复这条回声”提交嵌套回复 → 审核 → 详情显示两层树 → 创建未来匿名胶囊并审核 →
  时间胶囊页显示尚未到时间 → 退出 → 匿名访客详情只显示 2 条公开回声、未来胶囊正文不可见；页面时间显示已由
  修复后的 UTC `Z` 正确转成 Asia/Shanghai。多用户/指定成员/越权由自动化测试覆盖。
- 发现并修复：响应 naive datetime 不带 Z 导致浏览器显示早 8 小时（`UtcDatetime`）；测试 Router 未安装守卫
  （`installAuthGuard`）；vue-tsc 对新增测试 mock 的严格类型（已修正后重跑通过）。
- 仅 SQLite 备份恢复自动测试通过（`test_backup.py`）；没有运行 PostgreSQL、Docker、Linux 正式服务器、真实手机矩阵。

## 5. 如何运行

后端（`echo-mechanism\backend`）：

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

前端（`echo-mechanism\frontend`）：`npm test`、`npm run build`、`npm run dev`。
Windows 初学者按 `docs/08-Windows安装教程.md`；先 check → setup → start（脚本不会删除数据库/覆盖 .env），
在浏览器注册本地首个账号并用虚构内容走流程。`docs/10-测试方案.md` 记录结果与 22 项对照。

## 6. 待项目所有者确认 / 未决问题

1. **是否合并本轮阶段 2 PR**？未明确确认前保持开放，不自动合并、不发 Release/标签。
2. 是否接受“首个本地空库注册用户自动管理员 + 同账号可审核自己的内容”只作为阶段 2 本地折中；生产前要改为
   显式安全管理员引导、四眼/分权审批、HTTPS/Secure Cookie、共享限流、账号生命周期（目前均未实现）。
3. 阶段 3 是否按 ROADMAP 开工（回声池/随机/搜索/标签等），还是优先附件/生产加固？阶段 4 仍需所有者提供
   原预处理脚本与授权/脱敏样本，不能编造或提交真实资料。
4. 是否未来独立为 `echo-mechanism` 仓库或重命名现仓库？当前保留原仓库 + 子目录，不改可见性/名称。

## 7. 下一步（若要继续开发）

1. 先等 PR review/检查；确认合并后再从最新 main 建功能分支。查看 GitHub（API）而不是只看滞后本地 main 引用。
2. 阶段 3 先复用 `app/services/access.py` 做回声池/搜索/随机/导出等所有出口，补“未授权/未审核/未到期/已撤回/
   匿名/指定成员”泄露对抗测试；不要另写一套可见性 if。
3. 生产加固建议优先：管理员引导与角色管理、四眼审核、真实 HTTPS/安全头、共享限流、会话过期清理、密码重置、
   附件受保护上传下载、PostgreSQL 实测和备份恢复演练。
4. 每次模块完成更新 12/13/HANDOFF/CHANGELOG；报告区分已运行通过 / 失败 / 尚未运行 / 无法运行。

## 8. 禁止事项与风险提醒

- 不要删除外层旧项目、已有未提交修改；不要 `git reset --hard`、强推、删除远程分支或重写历史。
- 不要在没有项目所有者明确确认时合并 PR、发布 Release/标签、改仓库可见性/名称、生产部署或使用真实数据/AI。
- 不要把真实漂流本、真实人物资料、密码、API Key、数据库或备份提交 Git/Issue/日志；只用虚构内容。
- 不要绕过 Alembic `create_all` 或删除数据库解决冲突；新迁移必须检查 SQLite 默认值/PostgreSQL 可移植性。
- 不要把本地测试/计划当 CI 结论或“已完成”；最终以 GitHub PR 实际检查为准并如实记录。
- Git 直连 github.com 在本环境受限；本阶段发布使用 `gh` 认证 GitHub Git Data API。`main`/`origin/main` 可能滞后，
  远程事实以 GitHub 网页/API 为准；不要强推。未经确认不要改仓库定义或发布。
