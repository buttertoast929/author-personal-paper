# Alpha 完整集成验收报告

验收日期：2026-12-19（Asia/Shanghai）  
验收范围：G3-M4 完成后的稳定性修复、邀请机制、H1 产品体验、G3-M1–M4 全部代码与文档；**只做验收，不新增业务功能**。  
候选提交：**`e4ec2536d25c610ab2e76c5d50d72d93c4801e0b`**（GitHub `main` 当前提交，merge PR #22）。

## 0. 结论摘要

1. **G3-M4 是否已形成完整业务闭环？** 在本次独立全新环境、空数据库、四类虚构账号、两页虚构 manifest 的实测中，**是（API 主链路）**：导入→校对六版→恢复→两条目/跨页→审核→授权→生成私有原声→按权限公开→普通参与者回声→作者回复→延迟胶囊→关系树→撤回→匿名隐藏→重启仍保存，20/20 步通过。浏览器实际界面核验了关键管理页、版本/条目/关联/审核/授权状态及撤回后的隐藏页，**浏览器端到端只完成关键页面/负向路径（部分通过）**，20 步完整主链路由实时 HTTP API 完成，单元测试 105+67 全部通过。
2. **完整候选版本对应哪个 Git 提交？** GitHub `main` **`e4ec2536d25c610ab2e76c5d50d72d93c4801e0b`**；其树 SHA `131be350a73da26a887aa213fa8377b6cc2f4492` 与本地 `HEAD`（`118a6fb3a74a834b8433b572ca93ee564c6a0fe3`）的树完全一致。
3. **是否存在阻止体验的错误？** 未发现阻断核心闭环的 blocker/high 严重度错误。发现 1 个非阻断但会误导的 UI 文案错误（原声关联卡把原声自身 coarse `granted` 显示成“已授权（全部 8 项）”，实际原声只登记了公开展示 scope；见 Alpha-L01），以及文档状态/根目录测试命令等低级别问题（Alpha-L02/L03）。M4 未实现附件、通知、解除关联等属于明确未支持边界，不应按已交付体验。
4. **是否可以进入独立虚构漂流本试运行？** **可以**，限定：独立可丢弃 SQLite/备份、完全虚构或已获合规授权的资料、仅管理员和指定测试参与者、本地/受控网络、保留验收观察与备份。必须把 L01 文案、未实现的附件/通知等对测试者说明清楚。
5. **是否可以安全地保存当前 Alpha 候选版本？** **可以保存为不可变提交/归档（Git 已有 SHA）**：`e4ec253...` 已合并、main CI success、无开放 PR。不要覆盖本地未提交的用户文件；不要用旧本地 `main` 引用（仍为 `6ee7beb`）代替远程 main。验收文档单独提交在 `docs/alpha-integration-acceptance` 分支，不合并、不打 Release/标签。
6. **正式处理真实资料前还缺什么？** 权利人授权依据/同意记录、真实数据最小化与传输/存储加密、生产 HTTPS+安全 Cookie、独立账号权限与 MFA/管理员分权、备份与恢复演练、保留/删除/撤回工作流、附件/下载授权与存储方案、完整浏览器矩阵/读屏/无障碍、PostgreSQL 与真实规模验证、管理员签署上线清单等，详见 Alpha-遗留问题清单。

## 1. GitHub 集成状态（只读检查）

- 远程 `main`：`e4ec2536d25c610ab2e76c5d50d72d93c4801e0b`；合并提交 PR #22 `e4ec253...`。
- 本地：当前开发分支原为 `feature/archive-origin-m4`，HEAD `118a6fb...`，其树与远程 main 的树一致；本地 `main`/`origin/main` 引用仍停在旧 `6ee7beb`（未 fetch/更新，不是代码缺失）。本地未提交的顶层用户文件（`.gitignore`、`analysis_engine/`、`family_survey/` 等）仍是用户文件，**没有 stage/提交**；未发现只在本地的 G3-M4 业务代码。
- PR 全部状态：GitHub 上 18 个 PR 全部 `MERGED`；无开放 PR。M1 PR #19、M2 PR #20、M3 PR #21、M4 PR #22 均合并；更早 PR #11–#18 与阶段 0–4 PR 亦已合并。
- 合并后 main CI：PR #22 合并后 `tests` run 50502854848、`Echo Mechanism CI` run 50502854867 均 success。所有历史 PR 状态已逐一查证（对应表见 docs/Alpha-功能与提交对应表.md）。
- Alembic：`alembic heads` 单头 **`0009_archive_origin_links (head)`**；9 个迁移文件 `0001`→`0009` 线性，无分叉/重复 head。`CURRENT_SCHEMA_REVISION` 为 `0009_archive_origin_links`；共 29 张业务表。
- 历史 PR 分支为已合并功能的旧快照，不是并行重复实现；M2/M3/M4 均在同一套 `archive_*` 表/服务上叠加，未发现两条竞争实现线。
- 文档一致性：代码/迁移与大部分 docs 已覆盖 M4；**但 README/AGENTS/CHANGELOG/docs12/docs13 在合并后仍保留“PR #22 待审阅 / main `fa279d9`”旧状态；docs/31 有“预计”计数未改为实测**（Alpha-L02）。HANDOFF 已在本次验收后更新为合并完成 Candidate e4ec253；不改写其他历史文档以保留审计轨迹。

## 2. 全新环境集成验证（实际执行）

环境：Windows 11；候选归档来自 GitHub codeload `e4ec253...`，解压到**含中文与空格**的新临时目录：
`C:\Users\Fripp\AppData\Local\Temp\EchoAlpha 验收 20261219\author-personal-paper-e4ec2536d25c610ab2e76c5d50d72d93c4801e0b\echo-mechanism`。
该目录不在原工作区，未使用原工作区 venv/node_modules/数据库。

| 项目 | 实际结果 |
| --- | --- |
| 全新 Python venv + 锁定依赖 | `scripts\setup_windows.bat` exit **0**；新建 `backend\.venv`，按 requirements.lock 安装成功（Python 3.11.3） |
| 全新 npm 依赖 | 同一 setup 脚本安装成功，139 packages；npm 提示 esbuild postinstall 被 allowScripts 阻止，但前端测试/构建均成功 |
| Windows 一键安装 | exit 0，生成 `.env`（不覆盖已存在）、data/backups，空库执行 `0001→0009` 迁移成功 |
| Windows 一键启动 | `scripts\start_windows.bat --no-browser --no-pause` exit 0；后端 PID 18912/前端 PID 15124；health `ok` schema `0009_archive_origin_links`，前端 HTTP 200 |
| 空白 SQLite 迁移 | 全新 `.env` 指向候选目录内 `data\echo-mechanism.db`；setup 日志显示 0001→0009 全部通过；表数 29 |
| 旧版测试库迁移到当前 | 另建中文/空格路径 `旧版 测试迁移.db`：先升到 `0005_member_invitations`，插入旧 OCR raw + manual proofread；再 `upgrade head` → `0009`；旧 OCR/manual 原文不变，回填 v1 submitted（notes 说明导入带入），29 表，业务表/新表全部存在 |
| 前后端连接 | 通过 start_windows 实际启动；首页 HTTP 200；浏览器实际打开管理页/公开负向页，前端请求后端均成功 |
| 全部后端自动化 | 在候选 `backend` 目录：`.\.venv\Scripts\python.exe -m pytest -q` → **105 passed，86.03s，0 failed，0 skipped** |
| 全部前端自动化 | `npm.cmd test` → **20 files / 67 tests passed，0 failed，0 skipped，3.13s** |
| 前端生产构建 | `npm.cmd run build` → **通过，93 modules，1.03s** |
| 服务关闭+重启 | 仅关闭候选进程（PID 18912、17464、29652、15124、6560、15780、25100），确认 8000/5173 释放；再用同一 Windows 一键启动脚本 → 新 PID 7556/7320；health ok、前端200；数据与关系仍在（见业务闭环记录） |
| 中文+空格目录 | setup、启动、迁移、pytest、npm/build、旧库迁移全部在上述含空格/中文目录通过 |

补充：从 `echo-mechanism` 根目录直接运行 `backend\.venv\Scripts\python.exe -m pytest -q` 会先收集 `preprocessing\tests\test_preprocess_compat.py`，因该文件用 `tests.test_preprocess_compat` 绝对导入与该同目录 `tests` 冲突，报 1 个 collection error（不是失败测试）；项目文档规定的 `cd backend && pytest -q` 为 105 passed。已记录 Alpha-L03，未改测试/业务代码。

## 3. 完整业务闭环验证

独立候选空库（候选 `data\echo-mechanism.db`，不触碰原演示库/真实库）创建四个虚构账号：管理员甲、虚构作者林秋、普通参与者小禾、无关联用户小松。两页完全虚构 manifest（含原始图/处理后图/两页分区/OCR raw/导入时人工校对），候选 `/api/v1` 实时 HTTP + 无头 Edge。20 步逐项证据见 **docs/Alpha-业务闭环验证记录.md**：

- **20/20 步“通过”由实时 API 实测**：导入2页→校对 v1–v6（草稿2/3/4、正式1/3/5/6）→恢复v1→2条目（同页另一条 + 跨两页主条目 `ARC-EFE7AAC2B9`）→审核通过→授权 partial（5/8 true）→生成原声 `24255881...`（链接快照2来源，校对 v6/v1）→原声审核通过+公开授权+public→匿名200→参与者回声→作者回复→关系树→1天后胶囊匿名404→撤回档案授权v2→匿名原声/回声/关系树404→服务重启后数据仍在。
- **浏览器实际界面（部分通过）**：管理端档案工作台（1漂流本/2页）、校对历史6版、条目列表2条、原声关联预览卡、审核记录1条、授权版本2版（最新已撤回）；参与者访问已撤回原声得到“暂时读不到这段原声”404 UI；匿名访问未到期胶囊得到404 UI。**本次未用浏览器逐项完成正向的创建账户/导入/校对编辑/建条目/审核授权/生成/回声/回复/胶囊**（这些通过实时 API + 自动化测试覆盖）。报告不把部分浏览器检查夸大为完整 UI 端到端。
- **单元测试**：候选全新环境后端 105 passed、前端 67 passed、生产构建通过，详见上表与业务闭环记录；与历史 M4 报告的数量一致，本次是在全新 venv/依赖中重新运行确认。

## 4. 数据一致性摘要

详见业务闭环验证记录 §3。重点实测结果：

- OCR 原始文本在 6 个校对版本后仍等于导入原文；校对 v1–v6、状态与 `restored_from_version_no=1` 可追溯。
- 生成原声关联保存来源2页、校对 v6/v1、授权 v1 依据/凭证；重复生成被 409 拒绝；重复导入 preview `new=0 duplicate=2`，页面总数仍 2。
- 一页产生两条目：同一页的主条目 approved/授权 partial/revoked，另一条仍 pending/missing，未出现串状态；主条目跨页来源 order=[1,2]。
- 撤回档案授权后，匿名原声404、回声404、关系树404，原声自身审核/授权记录仍保留给管理员；重新授权（M4 自动化测试）能恢复。**附件不存在/未实现**，不能验证“附件权限”；只验证了原声/回声。
- 条目修改后原声正文/快照未变；条目自己回 pending（预期重审）。原声 `content_time` 仍 unknown、`digitized_at`/`created_at` 为数字化/建立时间，未猜测历史时间；修改条目为1952年不覆盖原声已保存的 historical unknown（生成时点快照）。
- 删除/解除关联/附件归档当前无业务 API；不能宣称这些语义已端到端验证（见遗留清单）。

## 5. 运行质量与遗留

未发现应用源码 `backend/app`、`scripts`、`frontend/src` 中硬编码本机用户路径/验收账号/临时 demo 数据；新空库首个注册用户正常成为管理员，登记其他三用户正常。迁移链无缺号，单头0009，重启后表/数据仍在。未见未解决高严重度运行错误；见 Alpha-L01（误导性授权文案，中）、L02（合并后状态文档滞后，低）、L03（根目录 pytest 非文档命令 collection error，低）、L04–L12 未实现/验收范围边界。完整清单见 **docs/Alpha-遗留问题清单.md**。

## 6. 可保存的 Alpha 候选与下一步

- **保存**：远程 main commit `e4ec253...` 即 Alpha 候选；不要覆盖用户未提交文件，不要创建正式标签/Release，不要强推。验收文档在独立分支 `docs/alpha-integration-acceptance`。
- **试运行**：可以进入独立虚构漂流本的受控试运行；仅用虚构/获准数据，不把本地演示库或候选验收库当作真实资料库。先备份，使用明确独立 SQLite；记录问题，不直接对外发布。
- **真实资料前置条件**：见 Alpha-遗留问题清单 §2；至少完成真实权利人授权确认、生产部署安全、备份/恢复演练、删除/撤回/附件/下载方案与所有高风险出口权限检查后再讨论。
