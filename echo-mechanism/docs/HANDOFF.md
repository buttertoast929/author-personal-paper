# 回声机制 · 交接文档（HANDOFF）

最后更新：2026-12-18 · 阶段 0/1 已合并，批处理编码修复在 PR #3

## 1. 给下一位接手者的三分钟摘要

- **在哪工作**：仓库 `author-personal-paper` 的 `echo-mechanism/` 子项目。外层原有 Author Persona Lab 保持不动。
- **已合并基线**：PR #2 于 2026-12-18 00:07:22 UTC 由项目所有者合并到 `main`，合并提交
  `b0d8f7d90d8b27c0b699f01a4197a03e74ef414c`；未发布 Release/新标签。
- **当前修复分支**：`fix/windows-batch-ascii`（PR #3，尚未合并）。从阶段 1 提交 `e798c7e` 继续，修复提交
  `3abf21608f9ee7fe5cfec8c149a1e96de57302ca`；本机分支已跟踪同名远程分支，最新纯文档同步提交以 `git log -1` 为准。
- **阶段 0–1 实现提交**：`9dfb3caf4d22466796cfdb6211ed2a73a26bbc20`；本机分支已跟踪同名远程分支。
  5 个逻辑提交从旧到新为 `1efc5b8`（docs 初始化）、`a856790`（后端）、`890c7e3`（前端）、`a4f4e5c`（Windows 脚本）、
  `9dfb3ca`（CI）。同步交接/工作流版本后会有一条仅文档工作流调整的提交，最新提交以 `git log -1` 为准。
- **Issue/里程碑**：Issue #1（<https://github.com/buttertoast929/author-personal-paper/issues/1>），
  Milestone #1 `Echo Mechanism v0.1.0`。
- **PR**：#2 <https://github.com/buttertoast929/author-personal-paper/pull/2> **已合并**；修复
  PR #3 <https://github.com/buttertoast929/author-personal-paper/pull/3> **OPEN，尚未合并**，等待项目所有者确认。
- **CI**：修复提交 `3abf216` 的 `Echo Mechanism CI` push 运行 `50191584040` 与 PR 运行 `50191608547` 均 **success**；
  原有 `tests` 工作流运行 `50191584035`、`50191608384` 也全部通过。合并 PR #3 前，请用修复分支的最新文件启动。
- **当前能力**：中文首页真实读取后端健康检查；8 张核心表初始迁移；Windows 环境检查/安装/启动/备份脚本；
  33 项后端测试、9 项前端测试通过；前端生产构建通过。
- **没有做什么**：没有实现登录、原声、回声、审核、权限、时间胶囊等业务；没有真实漂流本接入；没有 AI 调用；
  没有 Docker/生产部署。PR #2 已经所有者确认合并；PR #3 未合并、不会自动合并。

## 2. 开始新会话必读与必查

先读 `AGENTS.md`、`README.md`、`ROADMAP.md`、`docs/12-开发进度.md`、`docs/13-已知问题.md` 和本文件。
然后在仓库根目录只读运行：

```powershell
git status --short --branch
git log -5 --oneline --decorate
```

确认没有新的用户未提交修改；不要覆盖、重置、强推或删除远程分支。功能开发先在当前功能分支继续或从最新
`main` 新建 `feature/*`，不得直接开发 `main`。

## 3. 系统在哪里、怎么启动

- 后端入口：`backend/app/main.py`（`create_app`）；配置 `backend/app/core/config.py`；数据库模型
  `backend/app/db/models.py`；迁移 `backend/alembic/versions/0001_echo_core_initial_echo_core_schema.py`。
- 前端入口：`frontend/src/main.ts`、`App.vue`、`router/index.ts`、`views/HomeView.vue`、`stores/system.ts`、`api/health.ts`。
- Windows 用户入口：`scripts/check_environment.bat` → `scripts/setup_windows.bat` → `scripts/start_windows.bat`；
  备份 `scripts/backup.bat`。详细中文排错见 `docs/08-Windows安装教程.md`。
- 地址：前端 <http://127.0.0.1:5173>，后端 <http://127.0.0.1:8000>，文档 `/docs`。
- 本地数据：`data/echo-mechanism.db`；备份 `backups/`；二者均忽略。`.env` 本地已由 setup 生成且忽略，模板 `.env.example`。
- 本地验证命令在 `docs/10-测试方案.md`。后端在 `backend` 用 `.venv\Scripts\python.exe`；前端在 `frontend` 用 `npm`。

注意 `.bat` 入口只允许 ASCII、无 BOM、CRLF；中文输出与复杂逻辑在 `check_environment.py`、`setup_windows.py`、
`start_windows.py`、`backup_entry.py`、`run_service.py` 中（`.gitattributes` 已声明行尾）。不要把中文写回 `.bat`：
cmd.exe 在中文代码页下会截断 UTF-8 批处理文本（真实用户终端曾复现），已有 `tests/test_windows_scripts.py` 回归检查。
应用控制策略/DSH 沙箱限制与已验证的兼容设置见 `docs/13-已知问题.md`；不要随意移除 Rollup WASM override 或 SQLAlchemy 纯 Python 回退。

## 4. 已验证事实（不要重复猜测）

- 后端最终 `pytest -q`：**33 passed**；Ruff check/format 通过；`pip check` 无冲突。
- 前端最终 `npm test`：**9 passed**；`npm run build` 通过；`npm audit --audit-level=moderate` **0 vulnerabilities**。
- Alembic：单头 `0001_echo_core`；临时中文/空格 SQLite 路径升级、降级、再升级、模型差异为空。
- Windows 脚本：环境检查、已有环境重复 setup（`.env` 哈希不变）、含中文/空格路径的干净副本从零 setup、
  start、backup 均实际运行成功；首页浏览器真实显示“系统已就绪”，SQLite、迁移版本 `0001_echo_core`；
  前端代理健康返回 200；备份通过完整性校验。
- 修复后的批处理：7 个 `.bat` 纯 ASCII+CRLF+无 BOM；33 项 pytest（含编码回归）通过；CP936 终端环境检查、
  setup（`.env` 保留）、一键启动（health/首页 200）、backup 已重新实测通过；PR #3 CI 全绿。
- 没有使用真实数据、没有 AI Key/API 调用。

未能验证/尚未运行的事项：业务功能与对应安全测试（尚未实现）；PostgreSQL、Docker、生产部署；真实手机矩阵。
CI 实际结果见本节开头与 PR 页面。

## 5. 下一步：阶段 2 核心业务（建议顺序）

1. 先定统一后端权限/可见性策略与测试矩阵：默认拒绝；公开需授权有效 + 审核 approved + 未归档/撤回/删除 +
   `publish_at` 已到 + 可见范围满足；统一复用于所有出口。未授权/未到期详情对普通用户不返回正文/敏感附件。
2. 认证：Argon2id 密码哈希（成熟库）、注册/登录/退出、会话/令牌与安全配置、频率限制；显式安全的管理员创建方式，
   不提交默认凭据、日志不含密码/令牌。
3. 原声服务/API：创建、查看、编辑、归档；校验历史时间精度/真实日期、四类时间；默认私有/待审/无授权。
4. 回声与关系树：创建/回复、父同原声数据库约束 + 事务祖先链校验（禁止多级循环）、深度 ≤20、分页和查询上限，
   递归 CTE 或采用安全的加载方式，测试循环、跨原声、过深、分页。
5. 审核、授权记录、撤回：状态同步事务、审计白名单；撤回立即阻断详情/搜索/池/附件/缓存/通知/导出并测试。
6. 时间胶囊：UTC、Asia/Shanghai 显示；查询时后端强制未到期不可读；任何后台记录/通知幂等。
7. 管理后台和成员权限；逐项补充 22 项质量要求中业务测试，更新全部文档/CHANGELOG/HANDOFF，再进阶段 3。

## 6. 尚未解决的设计/产品问题（需要所有者确认）

- 是否在本轮阶段 0/1 PR 审阅后合并到 `main`；在确认前不得合并。
- 是否未来独立成新的 `echo-mechanism` 仓库或重命名当前仓库；当前保留原仓库加子目录，不擅自变更。
- 阶段 2 默认继续当前技术选型（SQLite 本地开发、Argon2id + 安全会话、统一后端权限）是否认可。
- 阶段 4 的原预处理脚本与获授权的脱敏 manifest/样本需要所有者提供；不能编造脚本/格式或提交真实资料。

## 7. 风险提醒与禁止事项

- 不要删除外层旧项目或已有未提交修改；不要 `git reset --hard`、强推、删除远程分支或重写历史。
- 不要公开仓库/发布 Release/创建正式标签/合并 main/生产部署，除非所有者明确授权。
- 不要把真实漂流本、姓名、联系方式、照片、正文、密码、API Key、数据库或备份提交到 Git/Issue/日志。
- 不要绕过 Alembic 直接 `create_all` 或删数据库重建；新增迁移必须人工检查 SQLite 反射默认值和 PostgreSQL 兼容。
- 不要把只读代码/计划当已测试。报告测试时使用四种状态：已运行并通过 / 已运行但失败 / 尚未运行 / 当前环境无法运行。
