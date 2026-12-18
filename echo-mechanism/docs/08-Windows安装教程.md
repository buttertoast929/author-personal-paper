# 08 · Windows 安装教程（给第一次接触编程的你）

这份教程对应版本 `v0.1.0` 的阶段 1。全程不需要管理员权限，不需要手动修改系统 PATH，不需要手动激活
虚拟环境，也不需要懂 Docker。你只需双击几个本项目的 `.bat` 文件。**不要对外层旧项目 Author Persona Lab
的文件运行任何覆盖操作。**

## 1. 你需要先准备什么

在“开始菜单”搜索并打开“命令提示符”或“Windows PowerShell”，分别输入以下命令并按回车来查看是否已安装：

```text
py -3 --version
node --version
npm --version
```

本项目要求：

- **Python 3.11 或更高版本**。推荐安装 python.org 的 Windows 安装包，安装时勾选 “Add python.exe to PATH”。
  `py -3 --version` 正常类似 `Python 3.11.3`；有多个 Python 时优先用 Windows Python Launcher 选择最新的
  Python 3，高版本（如 3.12、3.13）也满足要求。
- **Node.js 24 LTS 或更新版本，最低 24.15.0**，从 <https://nodejs.org/> 下载 Windows 安装包。
- **npm 12.2.3 或更高版本**，通常随新版 Node.js 一起安装。若 `npm --version` 低于 12.2.3，在命令提示符运行：
  `npm install -g npm@12.2.3`。这条命令需要能访问互联网，安装后关闭并重新打开命令窗口。

如果命令显示“不是内部或外部命令”，说明程序没安装或没加入 PATH。重新安装并勾选相应选项，然后**重新打开**
命令窗口。项目脚本不会自动修改你的系统 PATH，也不会安装 Python/Node 本体。

## 2. 打开项目并检查环境

在文件资源管理器找到本项目文件夹 **`echo-mechanism`**（它在外层 `author-persona-paper` 文件夹里面）。
确认这个文件夹里能看到 `scripts`、`backend`、`frontend`、`docs` 和 `README.md`；**不是**只看到
`author_persona` 等旧项目文件的外层文件夹。

### 推荐方法：在 Windows Terminal（终端）运行

1. 按 **Win 键**，搜索并打开 **Windows Terminal**（中文系统通常叫“终端”）。如果任务栏已有终端图标，也可直接打开。
2. 先进入本项目的 `echo-mechanism` 文件夹。把下面第一行的路径换成你电脑上的实际位置；如果终端已经显示
   当前就在 `echo-mechanism>`，可跳过第一行。第二行是本次要执行的检查命令：

```powershell
cd "C:\你的文件夹位置\echo-mechanism"
.\scripts\check_environment.bat
```

> **为什么推荐终端？** 有些 Windows 电脑启用了“智能应用控制”，会阻止资源管理器通过双击启动 `cmd.exe`，
> 弹出“智能应用控制已阻止可能不安全的文件”。这不是 Node/Python 没装好。点“正常”关闭提示，**不要关闭安全功能**，
> 改用在 Windows Terminal 中运行即可。另外，本项目所有 `.bat` 入口只含 ASCII 字符，中文显示和逻辑由 Python 负责，
> 以避免旧版中文批处理在 cmd 中解析错位。若你的电脑双击 `.bat` 正常，也可以继续双击。

正常应看到：

```text
[正常] Python：3.11.x
[正常] Node.js：24.x.x
[正常] npm：12.2.3
[通过] 基础环境符合要求。
下一步：运行 scripts\setup_windows.bat 完成安装与数据库初始化。
```

如果某个版本不满足，窗口会保留中文错误和暂停；按提示升级对应程序。常见文案包括：

- “没有找到 Python 3.11 或更高版本”：安装/修复 Python，确保 `py` 或 `python` 可用并重开窗口。
- “没有找到 Node.js”或“需要 24.15.0 或更高版本”：安装 Node.js 24 LTS 最新版后重开窗口。
- “没有找到 npm”或“需要 12.2.3 或更高版本”：重装最新版 Node，或运行上面的 npm 升级命令。

## 3. 第一次安装与初始化

确认环境检查通过后，在同一个 Windows Terminal 窗口中运行 `.\scripts\setup_windows.bat`：

```powershell
.\scripts\setup_windows.bat
```

首次运行必须联网下载 Python/npm 包，可能等待几分钟，请保持窗口打开。

脚本按顺序做这些事（输出会显示编号进度）：

1. 再检查环境；如果项目根目录没有 `.env`，从 `.env.example` 复制创建一份；**如果 `.env` 已存在则保留不动**。
2. 在 `backend\.venv` 创建独立 Python 虚拟环境（只影响本项目，不污染系统 Python），使用其中 Python 安装
   `backend\requirements.lock` 的固定版本；先升级到 pip 26.3.1。若 Windows 应用策略阻止 SQLAlchemy 的
   预编译扩展，会自动切换 SQLAlchemy 官方纯 Python 模式（功能相同，可能稍慢），不需要你手工编译。
3. 在 `backend` 运行 `alembic upgrade head`，创建/升级 `data\echo-mechanism.db`。**已有数据库不会被删除或重建。**
4. 在 `frontend` 运行 `npm ci`，按 `package-lock.json` 安装前端依赖到 `frontend\node_modules`。
   脚本不会覆盖 `.env`，不会创建默认账号/密码，不会导入真实资料。

成功时窗口显示：

```text
[完成] 安装和数据库初始化均已成功！
下一步：运行 scripts\start_windows.bat 启动回声机制。
启动后浏览器会打开 http://127.0.0.1:5173
```

可以再次运行安装脚本；它会识别已有环境并保留配置/数据。第一次安装若失败，按窗口提示排查，修好后可安全重试。
**不要在失败时手动删除 `data` 里的数据库**，先保留现场并查看下面排错。

## 4. 启动与访问

在终端的 `echo-mechanism>` 提示符后运行 `.\scripts\start_windows.bat`。它会：

1. 检查 Python、Node.js、npm 和虚拟环境/前端依赖；没完成安装时提示先运行 setup。
2. 检查本机 `8000` 与 `5173` 端口是否空闲；被占用时给出中文提示并停止，不会关闭任何已有程序。
3. 再确认数据库迁移到最新（只升级、不删除数据）。
4. 打开标题为“回声机制 · 后端（8000）”和“回声机制 · 前端（5173）”的两个日志窗口，等待两者真实响应后
   自动尝试用默认浏览器打开 <http://127.0.0.1:5173>，并显示三个地址。

正常可访问：

- 中文首页：<http://127.0.0.1:5173>。首页下方“系统连通状态”应显示“系统已就绪”、
  服务版本 v0.1.0、SQLite · 本地开发数据库、迁移版本 `0001_echo_core`。
- 后端根索引：<http://127.0.0.1:8000>
- 接口文档：<http://127.0.0.1:8000/docs>

**停止服务**：分别点击两个新打开的日志窗口（黑色命令行窗口），按 `Ctrl+C` 或直接关闭。只关闭启动时的
主窗口不一定停止两个子窗口；下次启动前请确保它们已关闭。服务默认只监听本机 `127.0.0.1`，同一 Wi-Fi
下的其他设备不能直接访问，这是开发环境的安全默认值。

## 5. 备份数据库

需要保留一份可靠副本时，在终端的 `echo-mechanism>` 提示符后运行 `.\scripts\backup.bat`。窗口正常显示：

```text
[完成] 备份已保存并通过完整性校验。
备份文件：...\echo-mechanism\backups\echo-mechanism-YYYYMMDD-HHMMSS.db
```

备份只读取当前 SQLite，不会改动正在使用的内容；`backups` 不提交到 Git。恢复步骤与风险见
[09 · 部署教程](09-部署教程.md) 的“备份与恢复”。备份可能包含个人数据，请妥善保管，不要上传公开仓库。

## 6. 常见问题排查

| 现象 | 先检查什么 | 怎么处理 |
| --- | --- | --- |
| 双击提示“智能应用控制已阻止可能不安全的文件” | 是否通过资源管理器双击了 `.bat` | 点“正常”关闭提示，不要关闭安全功能；改用上面的 Windows Terminal 方法运行 |
| 终端输出出现“环境中设置”或“p_windows.bat 不是内部或外部命令” | 是否仍在运行修复前的旧批处理 | 更新到包含批处理编码修复的版本；所有 `.bat` 应为纯 ASCII，中文提示由 Python 输出，然后重新运行 `.\scripts\start_windows.bat` |
| 双击一闪而过/提示不是内部命令 | 是否在正确的 `echo-mechanism\scripts`；文件是否完整 | 用 Windows Terminal 进入 `echo-mechanism` 后运行 `.\scripts\check_environment.bat` 看完整中文提示；不要把脚本移到旧项目根目录单独运行 |
| 环境检查说 Python/Node/npm 缺失或过旧 | 按第 1 节在**新的**命令窗口查版本 | 按提示安装/升级，重开窗口后重跑检查。不要用管理员权限硬改系统目录 |
| 安装时网络错误/pip 超时 | 网络连接、代理/防火墙是否拦截 | 保持网络，稍后在终端重新运行 `.\scripts\setup_windows.bat`；脚本保留已有文件可重复运行，不会重建数据库 |
| 提示 SQLAlchemy 原生扩展被应用控制策略阻止 | 这是脚本自动回退的提示，不一定是错误 | 等它显示“官方纯 Python 安装模式”，完成后应继续并最终成功；若最终失败，记录错误并保留现场 |
| `npm ci` 报告脚本/权限问题 | 查看 npm 错误原文、磁盘空间、缓存目录写入权限 | 确认 Node 24/npm 12 版本正确且网络可用后重试；不要手动删除 `data` 数据库。公司/学校电脑策略需按管理员指引处理 |
| 启动提示端口 8000/5173 被占用 | 是否上次的回声机制窗口还开着，或别的程序占用 | 如果已有实例，直接访问现有地址；否则关闭对应程序后再运行 start。脚本不会替你结束进程 |
| 提示“还没有完成安装或依赖不完整” | 是否成功运行过 setup 并看到完成文案 | 运行 `.\scripts\setup_windows.bat`，成功后再 start |
| 后端窗口报数据库/迁移错误 | 查看上方完整错误，确认写入权限、磁盘空间 | 不要删除数据库；保留副本并查看 `docs\13-已知问题.md` / 提 Issue 时用虚构示例。需要修复后再重试 |
| 启动成功但浏览器没自动打开 | 默认浏览器设置或窗口焦点 | 手动在浏览器地址栏输入 <http://127.0.0.1:5173> |
| 首页显示“暂时没有收到后端的回应” | 后端窗口是否还开着，8000 端口是否被别的程序替换 | 按页面提示点击“再叩一次门”；保持后端窗口运行，查看后端窗口是否有红色错误。如果提示迁移不匹配，关闭两个窗口后重跑 setup/start |
| 中文目录/带空格路径能否使用 | 保持项目整体路径完整即可 | 脚本所有路径都相对自身位置并加引号；实际在含中文、空格的工作区目录验证过 |
| 命令提示符里中文显示乱码 | 终端字体/代码页 | 脚本已切到 UTF-8 并设置 Python UTF-8；用 Windows Terminal 或新版 cmd 字体查看；看到退出码 0 和完成文案即可 |

仍然无法解决时，可以记录：执行的脚本、完整中文错误文案、Python/Node/npm 版本、是否在 Windows 上运行。
**不要**把真实姓名、真实手写内容、照片、密码、API Key 或数据库/备份文件贴到 GitHub Issue。可以先用虚构内容复现。

## 7. 给愿意多学一点的你：这些文件在哪里

- 配置模板：`echo-mechanism\.env.example`；setup 会复制成同目录 `.env`（不会提交）。用记事本打开可改
  `ECHO_CORS_ORIGINS` 等非秘密设置；阶段 1 不需要任何 AI Key。
- 独立 Python：`echo-mechanism\backend\.venv\Scripts\python.exe`，无需 `activate` 即可被脚本直接调用。
- 数据库：默认 `echo-mechanism\data\echo-mechanism.db`；备份在 `echo-mechanism\backups`。
- 手写批处理：`scripts` 内；改为代码后用 `git diff`/测试验证，不要自行加 `del`、覆盖 `.env` 或重置数据库的命令。
- 开发命令与测试要求：本项目根目录 `README.md`、`CONTRIBUTING.md`、`docs\10-测试方案.md`。
