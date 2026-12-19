# 19 · Windows 全新安装复验报告

复验日期：2026-12-19（Asia/Shanghai）· 修复分支 `fix/windows-install-reproducibility` · PR #14（待所有者审阅，未合并）
基线：远程 `main` `ad8506916d288a5a719e7a424024a4baeb375fe7`（PR #12 合并提交；独立验收文档在未合并的 PR #13，本分支不复制/覆盖那些文件）。
范围：**仅 Windows 全新安装与环境可复现性**；不新增功能、不改业务逻辑/架构/依赖版本、不动真实数据库/档案。

## 1. 结论摘要

- **之前发现的 UTF-8/GBK 锁文件错误已修复并复验**：`requirements.lock` 说明注释改为 ASCII 英文，37 个版本锁定行原样保留；
  Windows 入口保持 `setlocal` + `set "PYTHONUTF8=1"`；`setup_windows.py::run()` 对子进程显式补默认 `PYTHONUTF8=1`，不改系统环境或 PATH。
- 本轮**实际完成全新 Python 3.11.3 venv 安装全部 37 个锁定包**（升级到 pip 26.3.1 后），未复用旧 venv/node_modules/数据库。
- **实际运行** `check_environment.bat --no-pause`、`setup_windows.bat --no-pause`（从零 & 重复两轮）、`start_windows.bat --no-pause`
  （英文路径 & 中文加空格路径），均 exit 0 并出现成功文案；`/api/v1/health`、`/`、前端 `/api/v1/health` 代理实测 200。
- 全新环境实跑：后端 **84 passed**、前端 **13 文件 46 passed**、Vite build 71 modules、audit 0、空库迁移 `0004_archive_import (head)`。
- **用户不需要手动设置 PYTHONUTF8**，也不需改系统代码页、PATH、注册表或管理员权限。
- **限制**：只在同一台现有 Windows 11 家庭中文版 x64 主机验证（Python 3.11.3 与 3.6 并存，Node 26.15.1/npm 12.2.3，cp936）；
  没有真正另一台 Windows 电脑/干净 VM（无预装 Python/Node）结果；没有覆盖 Windows ARM64、代理/离线、磁盘满等情况。不能把本机复验等同于所有机器无条件通过。

## 2. 错误定位（本次实际复现）

- 系统：Windows 11 家庭中文版 x64，版本 10.0.26300，系统区域 zh-CN，`cmd /c chcp` = **936 (GBK)**；
  `py -0p` 同时看到 Python 3.11.3（默认）和 Python 3.6。
- 全新 venv 使用系统 python.org 3.11.3 创建，自带 **pip 22.3.1**；`sys.flags.utf8_mode=0`，
  `locale.getpreferredencoding(False)` = **cp936**。
- 在该 venv 执行 `pip install -r requirements.lock`（修复前含中文注释）实际报：
  ```
  pip/_internal/req/req_file.py: _parse_file → get_file_content → auto_decode
  pip/_internal/utils/encoding.py: return data.decode(...)
  UnicodeDecodeError: 'gbk' codec can't decode byte 0x80 in position 12: illegal multibyte sequence
  ```
  不是网络、不是依赖版本冲突、不是数据库问题；是旧 pip 对 requirements 文件按本地代码页自动解码。
- 对照：用已有 pip 26.3.1、同样 `utf8_mode=0 / cp936` 对原中文注释 lock 做 `--no-index --dry-run` 可正常解析到所有 37 行。
  `setup_windows.bat` / README 的正式路径本来先把 pip 升到 26.3.1；但全新 venv 直接执行 pip、以及用户先装锁文件的入口仍会命中，
  且依赖文件不应依赖「必须已升级 pip」这一隐含前提。因此修复锁文件为 ASCII，并补脚本/子进程保护。
- 仓库内 `backend/requirements.txt`、`requirements-dev.txt`、`preprocessing/requirements*.txt`、`package*.json` 原本已为 ASCII；
  没有 `backend/pyproject.toml`（依赖清单是 requirements 文件）；未改依赖版本（37 个 pin 逐行未变）。Python 3.11 新 venv 默认 pip 比项目要求的 26.3.1 旧属于引导流程边界。

## 3. 改动（仅本次范围）

| 文件 | 改动 | 原因 |
| --- | --- | --- |
| `backend/requirements.lock` | 仅前两行注释中译英（ASCII）；37 个锁定行未变、无 BOM | 旧 pip 在 GBK 也不报错；锁文件仍可读可校验 |
| `scripts/setup_windows.py` | `run()` 构造子进程环境副本并 `setdefault("PYTHONUTF8","1")`；不修改调用方字典/父环境 | 直接 `python setup_windows.py` 也保证 pip/Alembic 子进程 UTF-8；不改全局配置 |
| `backend/tests/test_windows_scripts.py` | 新增 3 项回归：锁文件 ASCII/37 个等值 pin；6 个入口有 `setlocal`×`set PYTHONUTF8=1`×调用顺序且无 setx；setup 子进程收到 UTF-8 且父环境不被写入 | 防止后续重新引入非 ASCII 注释/移除局部 UTF-8 设置 |
| 文档：README、docs/08、docs/13、HANDOFF、CHANGELOG | 更新本次修复与验证结论/限制 | 用户交付要求 |

现有 `check_environment.bat`、`setup_windows.bat`、`start_windows.bat`、`backup.bat`、`_run_backend.bat`、`_run_frontend.bat`
本来就有 `setlocal EnableExtensions` 后 `set "PYTHONUTF8=1"`；本轮没有把这些变量移到系统/PATH，也未改 `.bat` 内容（保持 ASCII+CRLF）。

## 4. 独立复验环境与步骤（不复用原 venv/node_modules）

测试代码来自提交 `e68afb5`（`git archive HEAD` 到全新系统临时目录）；`npm ci` 全新 node_modules；所有数据库均为该副本自己的新的空 SQLite（未指向
`echo-mechanism\data\echo-mechanism.db`），没有复制真实数据/未改真实数据库。两种路径：
A = 英文目录（`%TEMP%\echo-windows-repro-english-20261219\echo-mechanism`）；
B = 含中文和空格目录（`%TEMP%\echo-windows-repro-20261219\验收 空格\plain\echo-mechanism`）。
测试结束后临时服务均停止、临时目录已清理。

### 4.1 英文全新副本：真实一键脚本

1. 在该副本上级终端清除 `PYTHONUTF8` 后执行 `.\scripts\check_environment.bat --no-pause` → exit 0，显示
   Python 3.11.3 / Node.js 26.15.1 / npm 12.2.3、基础环境符合要求。多 Python 共存下 `py -3` 选中 3.11.3（3.6 被版本门禁排除）。
2. `.\scripts\setup_windows.bat --no-pause`（**从无 `.venv`/node_modules/.env/数据库**）→ **exit 0**。日志显示：
   - 从 `.env.example` 生成 `.env`；随后安装；后端 pip 从零安装；本机应用控制策略阻止 SQLAlchemy 编译扩展时，脚本自动
     **使用 SQLAlchemy 官方纯 Python 模式**（不需要用户手工操作，功能相同可能稍慢）；
   - Alembic 依次 `0001_echo_core → 0002_user_sessions → 0003_discovery → 0004_archive_import`；
   - `npm ci` 成功（139 packages；npm 提示 esbuild postinstall 未被 allowScripts 列入，但构建/测试均正常）；
   - 最终 `[完成] 安装和数据库初始化均已成功！`。
3. 全量后端该全新 venv：`python -m pytest -q` → **84 passed in 40.22s**；`pip check` → No broken requirements found。
4. 该副本 frontend：`npm.cmd test` → **13 files / 46 passed**；`npm.cmd run build` → 71 modules、769ms、exit 0；
   `npm.cmd audit --audit-level=moderate` → 0 vulnerabilities。
5. 该副本 `.\scripts\start_windows.bat --no-pause` → **exit 0**；实际监听 `127.0.0.1:8000` 与 `127.0.0.1:5173`；
   `GET http://127.0.0.1:8000/api/v1/health` = 200（status ok/0.4.0/0004_archive_import）；
   `GET http://127.0.0.1:5173/` = 200；`GET http://127.0.0.1:5173/api/v1/health` = 200（真实前端代理→后端）。
   启动日志列出两个地址与接口文档后，用系统浏览器打开首页（启动脚本会 `webbrowser.open`；未自动切换时手动点地址）。
6. 停止本次临时两个服务进程（只停指向该临时副本的 run_service/uvicorn/vite 进程）后端口释放；原演示/真实数据目录未动。

### 4.2 重复执行与已有数据保护

- 向该临时副本 `.env` 追加 ASCII 标记 `# echo-repro-marker-20261219`，记录数据库 SHA-256：
  `D3B0C1670DCEF0E6EB5078C38D0D95BE038F28BB41001B5B44C3ACD5A7632052`；数据库内容：revision `0004_archive_import`、users=0、origins=0（全新空库）。
- 第二次执行 `.\scripts\setup_windows.bat --no-pause` → **exit 0**，再次显示完成。日志含 **37 条 Requirement already satisfied**、
  **0 条 Successfully installed**（复用已有 venv 依赖；没有重装整个依赖集）；npm ci 重建前端依赖（正常行为，耗时 4–5s）。
- 第二次后 DB SHA-256 **完全相同**、迁移版本/计数相同；`.env` 仍含标记且内容一致（未覆盖用户配置）。Alembic 只校验/确认 head，未删库未重建。

### 4.3 含中文和空格路径副本

- 父路径为 `...\验收 空格\plain\echo-mechanism`；用 `py -3 -m venv .venv` 建全新 Python 3.11.3 venv，未复用现有 venv。
- 该 venv 自带 pip 22.3.1，`utf8_mode=0/cp936`：对修复后的 ASCII 锁文件做 `--no-index` 解析，**没有 UnicodeDecodeError**
  （只因禁用索引报 `No matching distribution found for alembic==1.20.1`，exit1，属预期解析已成功）。
- 升级 pip 26.3.1 后 `pip install -r requirements.lock` → **成功安装 37 包**（锁定行逐项一致；`pip check` 无不一致）；
  应用控制策略阻止 SQLAlchemy 原生扩展后使用 setup 同款官方纯 Python 回退（`DISABLE_SQLALCHEMY_CEXT=1 --no-binary SQLAlchemy`
  `--force-reinstall --no-deps SQLAlchemy==2.1.10`）→ import 成功。
- `alembic upgrade head` → `0004_archive_import (head)`，19 业务表+alembic_version；`pytest -q` → **84 passed in 40.54s**；
  `ruff check`/`ruff format --check` 通过；`npm ci` 139 包、`npm test` → **46 passed**。
- 在该中文+空格路径实际执行 `setup_windows.bat --no-pause` → **exit 0**（重新验证脚本处理中文/空格路径）；最后执行
  `start_windows.bat --no-pause` → **exit 0**，健康 200、首页 200、前端代理健康 200，版本 0.4.0 / 0004。
- 结论：普通英文、含中文+空格的目录都通过了实际安装/启动；这不是仅凭路径字符串单测的结论。

### 4.4 安装失败状态

- 临时副本（已有安装、测试用）中临时移走 `requirements.lock` 后执行 `setup_windows.bat --no-pause` → **exit 1**；
  日志出现 `[错误] 后端依赖安装失败。请检查网络，稍后重新运行本脚本；已有文件不会被删除。` 且**没有** `[完成] 安装和数据库初始化均已成功！`；
  随后恢复文件名。说明失败不会误报成功，已有文件不被删除；恢复后正常重跑。
- 验证结束后恢复锁文件，未对源码/正式数据做破坏性操作。

## 5. 环境与依赖边界确认

- 依赖版本未改：`requirements.lock` 37 行全等值 pin（包括 fastapi 0.168.1、SQLAlchemy 2.1.10、alembic 1.20.1 等）；新增测试只新增断言。
- 没有新增后端/前端运行时依赖，没有改数据库迁移或 Alembic revision、没有改业务 API/UI。
- 本机应用控制策略阻止 **SQLAlchemy C 扩展** 是宿主安全策略，不是安装脚本错误：setup 已自动回退到官方纯 Python 构建并验证通过；
  README 手动开发者步骤若绕过 setup 仍可能遇到该策略，需改用 `setup_windows.bat` 或按其回退提示；这是当前测试机已知边界，不把它夸大为所有机器都会发生。
- 普通用户直接运行 `.bat` 时：脚本用 `setlocal` 与窗口内 `set "PYTHONUTF8=1"`；不需要管理员；不改系统 PATH、不改注册表/代码页、不要求用户手动设 `PYTHONUTF8`。
  运行批处理的父 shell 在脚本结束后未设置 `PYTHONUTF8`（实测 `PARENT_PYTHONUTF8_SET=False`）。

## 6. 未验证/仍有限事项（不得声称已证明）

- 只在当前这一台 Windows 11 中文版 x64 主机复验；**没有在第二台真正全新的 Windows 电脑/干净虚拟机（未预装 Python/Node）或 Windows 10 上实跑**。
  因此对其他机器、系统策略、Windows 终端版本、代理/镜像/离线环境仍不能宣称无条件通过；需要后续在独立 Windows VM/CI 或用户新机按同样步骤再验收。
- 未验证 Windows 原生 ARM64（既有 P2-12 限制仍存在：psycopg binary 仅 x64 wheel）或 32 位 Windows。
- 未运行 CI 之外的 Linux/PostgreSQL/Docker（超出本轮范围；无 Docker 文件）；未测磁盘满、被杀毒软件中断、并发重复安装。
- 网络可用时有包缓存/镜像波动；本次实际从默认源下载成功；未声明离线安装支持。
- 未做完整浏览器端到端业务流程的本轮复验（本次验证首页 200、代理健康 200 与真实监听；核心业务由既有 84/46 测试覆盖）。
- 本报告是本地 Windows 实机证据 + 仓库代码检查；PR #14 的 GitHub Actions 最终结果另行在 PR 中查看，不预写成已通过。

## 7. 复验结论与建议

1. **之前的安装错误是否已解决？** 是：复现用的旧 pip 22.3.1 不再因 lock 非 ASCII 注释报 GBK 解码错；锁文件已 ASCII 且 pin 未改。
   同时脚本局部 UTF-8 与子进程保护、回归测试已加。
2. **是否实际完成全新 Python 3.11 安装？** 是：独立 venv（pip 22.3.1 起步、升级 26.3.1）、从空库迁移、安装 37 包并跑 84 tests；另在全新英文目录从 setup 脚本再跑了一遍。
   本机 SQLAlchemy 原生扩展受应用控制策略限制时走官方纯 Python 回退（setup 已自动做，已实测）。
3. **是否实际运行一键安装和启动脚本？** 是：`setup_windows.bat`（英文全新、英文第二次、中文+空格路径）与实际 `start_windows.bat`（英文与中文+空格）都 exit 0；
   后端 8000 / 前端 5173 / 代理 health 均 200。没有任何“未实跑就写通过”。
4. **还要手动设置环境变量吗？** 不需要。普通用户用 `setup_windows.bat` / `start_windows.bat` 即可；脚本窗口内处理 UTF-8，不改系统设置。
5. **另一台 Windows 电脑现在能否重新安装？** **有较强证据但不能作绝对保证**：安装从全新 venv/存档副本到真实启动（含中文空格路径、重复安装与已有库保护）
   均已通过；仍未在第二台干净物理机/VM 实跑，需按 [08-Windows安装教程](08-Windows安装教程.md) 在该机器再验一次（尤其是应用控制策略/网络）。
6. **仍未验证的情况？** 见 §6：第二台干净 Windows PC/VM、Windows 10、ARM64/32 位、无 Python/Node 的初始系统、离线/代理/镜像、Linux/Postgres/Docker、浏览器全流程等。
