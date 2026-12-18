# 参与贡献

欢迎改进「回声机制」。请先读 [AGENTS.md](AGENTS.md) 与 [开发进度](docs/12-开发进度.md)。阶段 2、3 已获所有者确认合并；
阶段 4（北秋漂流本独立档案导入）的 [PR #9](https://github.com/buttertoast929/author-personal-paper/pull/9)（merge `a8da7fcc`）
及 OCR 归档校对快照补丁 [PR #10](https://github.com/buttertoast929/author-personal-paper/pull/10)（merge `0cabff43`）均已合并；
独立质量审计修复 [PR #11](https://github.com/buttertoast929/author-personal-paper/pull/11) 已合并（merge `cea104c`）；
当前待审阅的是接管后 P2-07 修复 [PR #12](https://github.com/buttertoast929/author-personal-paper/pull/12)（分支
`fix/owned-list-pagination`：我的内容管理列表分页加载全部记录）。阶段 5 尚未开始；不要直接把任何未确认分支改动合并到 `main`。

## 给新贡献者的工作流程

1. 先确认自己在 `echo-mechanism/` 子项目内工作，不修改或删除外层原有 Author Persona Lab 内容。
2. 在仓库根目录打开终端，检查 `git status` 和当前分支；从最新 `main` 创建自己的分支：
   `git switch -c feature/简短功能名`（修复用 `fix/`，文档用 `docs/`）。
3. 按 [Windows 安装教程](docs/08-Windows安装教程.md) 完成本地环境与依赖安装。
4. 小步修改，每步运行相关测试；不要提交 `.env`、虚拟环境、数据库、备份、真实数据、密钥或构建产物。
5. 用清晰的提交信息提交，例如 `feat: 增加原声私有权限校验`、`test: 增加时间胶囊越权测试`、
   `docs: 更新 Windows 故障排查`。
6. 推送分支并创建 PR，写清楚改了什么、为什么、如何验证。**等待项目所有者确认前不要合并到 `main`。**

## 必须遵守的底线

- 未授权、未校对、未审核、未到公开时间、已撤回/删除的内容不得公开；权限在**后端**统一执行，不只藏前端。
- 不能用假数据或空按钮冒充完成；未实现功能明确标记。
- 数据库变更必须新增 Alembic 迁移，不删除现有数据库；写测试并验证升级路径。
- 日志/审计不得包含密码、令牌、API Key、未公开正文或不必要敏感信息；只用虚构测试数据。
- 不自行实现密码算法；需要加密时使用成熟库。
- 未经确认不合并 `main`、不公开发布、不改仓库可见性、不创建正式 Release、不做真实数据迁移或批量删除。

## 本地检查命令

以下命令已在本项目实际运行通过（Windows、Python 3.11.3、本轮 Node 26.15.1、npm 12.2.3）：

后端，在 `echo-mechanism\backend` 目录：

```powershell
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m alembic upgrade head
```

前端，在 `echo-mechanism\frontend` 目录：

```powershell
npm test
npm run build
npm audit --audit-level=moderate
```

后端 81 项测试、前端 46 项测试、预处理兼容 5 项测试当前通过；前端生产构建通过。所有测试只用虚构数据；
**不得提交真实扫描图片、OCR 正文、数据库、密码或 `.env`**。不要只读代码就声称已测试。提交 PR 时请如实写明
哪些已运行通过、哪些未运行、哪些当前环境无法运行。

## 修改依赖时

- 先在 `backend/requirements.txt`（运行依赖）或 `requirements-dev.txt`（开发/测试）中固定直接版本，
  安装并验证兼容后，用该虚拟环境重新导出 `backend/requirements.lock`（包含全部传递依赖，排除 pip/setuptools），
  同时更新文档。不要使用未经验证的 `latest`。
- 前端在 `package.json` 中固定版本并提交 `package-lock.json`；用 `npm ci`、`npm test`、`npm run build` 验证。
- 预处理兼容脚本的依赖固定在 `preprocessing/requirements.txt` / `requirements-ci.txt`（OpenCV 5.0.0.93、
  NumPy 2.4.6）；它们不加入后端运行时依赖。改版本请用 `preprocessing/tests` 的虚构图片重新实测。
- 当前前端为了兼容原生扩展被策略阻止的 Windows 环境，在 `package.json` 的 `overrides` 中把 Rollup 指向
  官方 `@rollup/wasm-node@4.71.1`。这个决定要保留到目标 Windows 环境重新验证；不要无理由删除。
- `scripts/setup_windows.bat` 在 SQLAlchemy 原生扩展导入失败时自动用官方纯 Python 模式重装同版本，
  修改依赖版本时请同时检查这一段和 `requirements.lock`。

## 修改 Windows 脚本时

- `.bat` 文件必须**仅含 ASCII 字符**并保存为 CRLF（无 BOM）；`echo-mechanism/.gitattributes` 已声明行尾。
  中文输出和复杂逻辑放在由入口调用的 Python 脚本中，避免 `cmd.exe` 在中文代码页下解析 UTF-8 批处理错位。
  不要引入系统 PATH 修改、管理员提权、
  自动删除数据库或覆盖 `.env` 的逻辑。
- 实际在 Windows 上运行脚本验证，并测试含空格/中文的路径、依赖已存在时的再次运行、端口占用与失败保留窗口。
- 修改后更新测试结果、进度、已知问题与交接文档。

## 新增文档

使用简体中文，面向编程初学者：说明命令在哪里执行、用什么程序、路径是否要修改、正常输出是什么、
出错如何排查。文档不要承诺尚未实现的功能。
