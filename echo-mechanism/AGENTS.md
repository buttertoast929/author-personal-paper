# 回声机制 · AGENTS.md

## 2026-12-27 E0-01 平台规划增量（当前最新，适用于本轮文档/契约分支）

- 本轮只在独立分支 `docs/echo-agent-platform-foundation` 编写 `docs/platform/E0-01-*`、`contracts/` 并更新本轮状态文档；**不改现有业务代码、不建迁移、不部署、不启动/停止正式服务、不读真实档案正文、不改真实库/快捷方式/端口、不改小程序**。
- P0-A：Echo是独立开放Agent交互平台；北秋Bot只是第一个自研示范Agent，不得依赖Bot运行，不得给Bot/admin/Agent任何私人档案旁路。P0-B北秋来信按同平台Agent接口设计。
- 新Agent主体不得塞进`users`；旧`Authorization`/`ArchiveAuthorization`/`ContentPermission`不是Agent Grant。新设计为未来`0013_agent_platform`建议（未创建）；当前实际head仍`0012_archive_legacy_provenance`，API实际仍75操作/30表。
- BIC-0.1-DRAFT是提案：OpenAPI/JSON Schema需保持可解析；Existing与Proposed不得混淆。机器人/自动合并/Release/标签/公网/外云/付费模型均未授权。所有例子必须完全虚构。
- 入口：[E0-01-Alpha收尾状态](docs/platform/E0-01-Alpha收尾状态.md)、[统一接口契约](docs/platform/E0-01-统一接口契约.md)、[双工作区交接摘要](docs/platform/E0-01-双工作区交接摘要.md)、[contracts README](contracts/README.md)。

本文件只适用于 `echo-mechanism/` 子项目。外层 Author Persona Lab 及其文件保持独立；不要在未取得
项目所有者确认时改写、移动或删除外层已有文件。

## 每次开始任务先读

按顺序阅读并核对现状：

1. `CURRENT_STATUS.md`
2. `README.md`
3. `ROADMAP.md`
4. `docs/12-开发进度.md`
5. `docs/13-已知问题.md`
6. `docs/HANDOFF.md`

若其中记录与代码、Git 或测试结果不一致，先以可验证事实为准并在进度文档说明，不要沿用过期结论。

## 当前基线（2026-12-19）

- 当前版本：`v0.4.0`，阶段 0/1/2 已合并（阶段 2 PR #5 合并提交 `93ca29d`）；阶段 3 已由所有者确认合并
  （[PR #7](https://github.com/buttertoast929/author-personal-paper/pull/7)，2026-12-18T02:00:12Z，merge `62ee2fe`）；
  阶段 4（北秋漂流本独立档案导入）的 [PR #9](https://github.com/buttertoast929/author-personal-paper/pull/9)（merge `a8da7fcc`）
  及合并后补丁 [PR #10](https://github.com/buttertoast929/author-personal-paper/pull/10)（merge `0cabff43`，读 `ocr_proof`
  归档校对快照）均已由所有者合并；合并后 main CI success。
  独立质量审计修复 [PR #11](https://github.com/buttertoast929/author-personal-paper/pull/11) 已由所有者合并
  （mergedAt 2026-12-18T09:03:07Z，merge `cea104c`；合并后 main CI success）。
  PR #12（P2-07 分页）、PR #13（独立验收文档）、PR #14（Windows 全新安装修复）、PR #15（成员邀请隐私修复）、
  PR #16/#17/#18（H1-A/H1-B/H1-C）、档案闭环 M1 [PR #19](https://github.com/buttertoast929/author-personal-paper/pull/19)
  M2 [PR #20](https://github.com/buttertoast929/author-personal-paper/pull/20)、M3 [PR #21](https://github.com/buttertoast929/author-personal-paper/pull/21) 与 M4 [PR #22](https://github.com/buttertoast929/author-personal-paper/pull/22) 已由所有者合并；Alpha 验收文档 PR #23 已合并。当前远程 main `5743440289320d911a789087bcfb9fde303abb19`。
  **当前待审阅的是** R1.1 Alpha 验收收尾（分支 `fix/alpha-acceptance-followup`，独立 worktree `../alpha-r1.1-fix`；修 L01/L02/L03+完整浏览器正向验收；不新增业务功能），未合并、未发标签/Release；
  附件上传/下载/通知/解除关联删除等仍未实施。当前状态以 `CURRENT_STATUS.md` 和 docs/HANDOFF.md 为准。
  PR #2 合并提交 `b0d8f7d`；PR #3（批处理 ASCII/CRLF 修复）
  已于 2026-12-18T00:29:38Z 合并，合并后远程 main `f77bc14`；不要再写“PR #3 OPEN”。
- 后端：Python 3.11–3.14（本机 3.11/3.12 实测，CI 3.11–3.14）、FastAPI、SQLAlchemy 2.x、Alembic、SQLite 本地开发；已实现注册/登录/会话、原声、审核、
  授权确认/撤回、回声/回复/关系树、三种可见范围、匿名、时间胶囊、基础审核后台、回声池/标签/推荐权重、
  独立档案导入（预览/确认/受保护图片/OCR 两版本/失败记录/去重）、管理员 OCR 人工校对工作台与版本历史（M1 已合并）、
  漂流本/内容条目/多页多分区来源工作台（M2 已合并）、独立档案审核与 8 项授权登记/撤回（M3 已合并）、M4 原声生成/关联与公开闸门（已合并）；
  当前迁移 `0009_archive_origin_links`（29 张业务表；真实本地库尚未执行迁移）。本机 R1.1 修复后测试：后端106、前端75、预处理5、构建通过。
- 前端：Vue 3 + TypeScript + Vite + Vue Router + Pinia；首页真实健康状态 + 登录注册/原声/回声/胶囊/授权/后台/
  设置/回声池/推荐规则等真实页面，路由守卫；API 客户端带 Cookie 与 CSRF。
- 阶段 3 已实现：回声池推荐/随机/最新最早、尚无公开回声、历史年份/标签/公开时间筛选、历史上的今天、近期浏览去重、
  六项可配置权重（30/20/15/15/10/10）与公开规则说明、主题偏好；不使用外部 AI/向量库/点赞人气主排序。
- 阶段 4 已实现：读取北秋预处理 manifest 1.0 与输出目录（可选 OCR 校对目录）→ 只读预览 → 摘要令牌确认导入；
  档案默认私有/待审/未授权、不创建 Origin、不进回声池；原图/整页/分区图受保护关联、OCR 原文/人工校对分开、
  历史日期、来源追溯、内容指纹去重、失败/冲突隔离。预处理原脚本只做最小 OpenCV/NumPy 兼容修补，仓库副本及虚构图片测试在
  `preprocessing/`。**不得导入真实数据到测试/仓库；真实资料的导入须由管理员明确指定本地路径。**
- 当前限制：全文搜索、收藏/举报/通知/通用附件/导出/后台任务/AI/生产部署尚未实现；档案转原声/关联原声/发布、公开出口权限执行与撤回传播、
  可视化删除/回滚尚未实现（M3 只做独立审核/授权登记；已登记权限不会自动公开或生成原声）；第一个本地空库
  注册用户自动 admin 且同账号可自审（无四眼原则）；限流为单进程内存；`ECHO_COOKIE_SECURE` 默认 false 仅本地 HTTP；
  PostgreSQL 未实测。详见 `docs/13-已知问题.md`。
- 成员邀请决策（2026-12-19）：成员只能由内容作者为 active+selected 的 own 资源创建一次性高熵邀请（默认 72h、1 次、view），
  接收者登录后主动接受/拒绝；DB 只存 SHA-256 摘要，不存明文邀请码；不得恢复按邮箱/用户名查询/解析成员，不得改 `users.role` 授予管理员。

## 不可违反的规则

1. 不删除、覆盖用户已有文件或未提交修改；不使用 `git reset --hard`、强制推送、删除远程分支等操作。
2. 不在 `main` 直接开发。功能用 `feature/*`，修复用 `fix/*`，文档用 `docs/*`。
3. 未经明确确认，不合并 PR，不公开发布/改仓库可见性，不创建正式 Release/标签，不执行生产部署。
4. 不把真实漂流本、真实人物资料、密码、API Key 或私钥放入代码、测试、日志或 Git；只用虚构测试数据。
5. 不接入付费 AI、不自动把用户内容发送给第三方；无 AI Key 时基础功能必须照常工作。
6. 未授权、未人工校对、未审核、未到公开时间、已撤回或已删除的内容一律不得公开；权限必须由后端统一执行。
7. 匿名只对普通用户隐藏作者身份，不是对管理员、数据库或审计人员的绝对匿名；不要夸大边界。
8. 原声产生时间、数字化时间、入库时间、计划公开时间、实际公开时间分开保存；历史时间允许未知，不猜测补全。
9. 所有时间存 UTC，界面默认按 `Asia/Shanghai` 展示。公开时间到达不是自动公开的充分条件。
10. 生命周期、审核、授权、可见范围、发布时间状态分开建模；历史记录用软删除/归档保留。
11. 数据库结构变更只能通过新的 Alembic 迁移；不得直接删除数据库解决冲突，不得让应用绕过迁移自动建表。
12. 日志、审计不得记录密码、令牌、API Key、未公开正文或不必要的敏感附件；接口错误不要返回堆栈或数据库地址。
13. 上传必须后端校验格式、大小、存储路径；附件不能放在可绕过权限的静态目录。
14. 不实现自己的密码算法；阶段 2 使用成熟库（如 Argon2id）并以测试验证。
15. 未实现的功能必须明确标注，不用假数据、假接口或空按钮冒充完成；每个按钮必须有真实行为。
16. 批量删除、真实数据迁移、公开发布、关闭权限控制等高风险动作必须先说明风险并取得项目所有者明确确认。

## 开发、测试和交接

- 先用只读命令检查 `git status`、当前分支、未提交改动和已有规则；保留别人的改动。
- 依赖必须使用已验证且兼容的稳定版本；后端安装锁文件 `backend/requirements.lock`，前端用 `package-lock.json`。
  `requirements.txt` / `requirements-dev.txt` 是直接依赖清单，改版本后要重新验证并同步锁文件与文档。
- 后端在 `echo-mechanism/backend` 运行：
  `.\.venv\Scripts\python.exe -m pytest -q`、`ruff check .`、`ruff format --check .`、`alembic upgrade head`。
- 前端在 `echo-mechanism/frontend` 运行：`npm test`、`npm run build`。
- Windows 脚本必须：使用相对脚本位置的路径、兼容中文/空格、不要求管理员、不改系统 PATH、不覆盖已有 `.env`、
  不删除或重建已有数据库、出错后窗口保留。`.bat` 入口必须**只含 ASCII**、无 BOM、CRLF；中文提示和复杂逻辑
  由 Python 脚本输出，禁止把中文写回 `.bat`（cmd 在中文代码页下可能把 UTF-8 注释/echo 截断成命令）。
- 每完成一个模块都要更新 `docs/12-开发进度.md`、`docs/13-已知问题.md`、`docs/HANDOFF.md` 和 `CHANGELOG.md`。
- 报告测试结果时区分：已运行并通过 / 已运行但失败 / 尚未运行 / 当前环境无法运行；不得把读代码说成已验证。
- 提交采用 `feat:`、`fix:`、`docs:`、`test:`、`refactor:`、`chore:` 前缀，一次提交一个独立可验证的改动。
- 创建 PR 后等待检查；未经确认不自行合并。项目所有者的决定与未决问题写入交接文档。

## 已定技术决策（不要无理由重做）

- 采用“外层旧项目 + `echo-mechanism/` 子目录”的共存方式，不覆盖旧项目。
- SQLAlchemy 状态用带 CHECK 约束的字符串，UUID 主键，时间用 UTC 存；部分唯一索引用于“同一用途仅一条有效授权”和成员去重。
- 复合外键阻止跨原声父子；服务层已加完整父链环检查/深度 0–20/树可见集合，API 不接受改父。
- 公开查询基础是后端统一权限判断（`app/services/access.py`），实际检查有效授权记录；无后台任务，查询时幂等物化
  `published_at`。以后加通知/任务也必须幂等并复用同一权限策略。
- **阶段 3 发现规则**：回声池必须先 `publicly_visible_origin` 权限过滤，再做筛选/去重/评分；空候选只能正常空状态，
  不得放宽权限。权重是管理配置、和必须 100；不使用点赞或外部 AI、向量库。规则详见 `docs/14-回声池与推荐规则.md`。
- **阶段 4 档案规则**：真实档案默认 `visibility=private`、`review_status=pending`、`authorization_status=missing`；
  上游 `auth_level`/`authorization_status` 只作 `upstream_*` 来源标签，禁止当作 Echo 授权；导入不创建 Origin、不进回声池。
  先预览再确认（manifest 摘要 + 预览令牌），路径只能落在指定 input/output 根；受保护图片与 OCR 全文仅管理员可读，
  不写审计/日志；不调用外部 AI。详见 `docs/15`、`docs/16`、`docs/17`。
- 密码用成熟 `argon2-cffi` Argon2id；会话令牌随机、数据库只存摘要，Cookie HttpOnly/SameSite=Lax，写操作 CSRF；
  本地首个注册用户管理员引导与同账号自审是阶段 2 明确记录的折中，生产前必须替换。
- FastAPI 文档路径 `/docs`，API 前缀 `/api/v1`，健康检查 `/api/v1/health`。
- 前端开发服务器仅监听 `127.0.0.1:5173` 并代理 `/api` 到 `127.0.0.1:8000`。
- 为了让 Windows 受限环境也能运行，前端通过 npm override 使用官方 `@rollup/wasm-node@4.71.1`；
  `scripts/setup_windows.bat` 在 SQLAlchemy 原生扩展导入失败时会自动改用官方纯 Python 模式。
  不要随意去掉这两个兼容措施，除非在目标环境重新验证构建、测试和脚本。

## 项目所有者确认才可做的事

- 合并到 `main`、发布正式 Release、将仓库改名/转成新仓库或改变可见性。
- 使用真实漂流本资料、真实人物数据、外部 AI 服务或生产部署。
- 批量删除、覆盖/替换现有数据库、真实数据迁移。

安全默认值已经写入代码与文档的普通实现细节，可以按阶段任务推进并在进度文档记录。
