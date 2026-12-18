# 回声机制 · Echo Mechanism

> 每一段被留下的文字，都有可能在未来得到回应。

**版本：v0.1.0（阶段 1 · 最小可运行系统）**  
**当前状态：阶段 0 与阶段 1 已完成并通过本地验证；业务功能尚未开放。**

「回声机制」是一个为数字记忆、历史文字保存、跨时间回应和内容关联而准备的中文互动系统。
它未来会承接手写漂流本数字化项目经过**人工校对和授权**之后的内容，但本阶段没有读取、
导入或公开任何真实漂流本资料。

## 现在可以做什么

- 打开一份安静、温暖、支持手机和电脑浏览的中文首页。
- 首页实时读取后端健康检查，确认 API、SQLite 数据库和迁移版本是否正常；这不是演示数据。
- 在浏览器打开 FastAPI 自动生成的接口文档。
- 使用 Alembic 从空数据库建立 8 张核心业务表，并运行 33 个后端测试与 9 个前端测试。
- 通过 Windows 脚本检查环境、安装依赖、启动前后端，并备份本地 SQLite 数据库。
- 在首页三个入口进入明确标注“尚未开放”的计划页，了解后续阶段会提供什么。

## 现在还不能做什么

注册、登录、发布原声、写回声、回声池、时间胶囊、搜索、审核后台、授权管理、档案导入和 AI
辅助等功能**尚未实现**。当前后端只有健康检查接口；没有默认管理员账号，也没有任何演示用户、
演示原声或假业务数据。完整边界见 [开发进度](docs/12-开发进度.md) 与 [已知问题](docs/13-已知问题.md)。

## 给 Windows 初学者的三步启动

你需要先自行安装：

1. **Python 3.11 或更高版本**（推荐从 python.org 安装，安装时勾选加入 PATH）。
2. **Node.js 24 LTS 或更新版本，最低 24.15.0**。
3. **npm 12.2.3 或更高版本**（新版 Node.js 通常附带；若版本不够，在安装 Node 后打开新的命令窗口运行
   `npm install -g npm@12.2.3`）。

安装好后，在文件资源管理器中进入本项目文件夹 **`echo-mechanism`**（不是外层旧项目文件夹）。
以下脚本不需要管理员权限，也不需要手动激活虚拟环境。推荐在 **Windows Terminal（终端）** 中依次运行；
若你的电脑可以直接双击 `.bat` 也可以。若双击时 Windows 智能应用控制拦截资源管理器启动 `cmd.exe`，
请不要关闭安全功能，改用终端即可（详见 Windows 安装教程）：

1. 在 `echo-mechanism` 目录运行 `.\scripts\check_environment.bat`，看到“基础环境符合要求”。
2. 运行 `.\scripts\setup_windows.bat`，等待出现“安装和数据库初始化均已成功”。
   首次运行需要联网；脚本不会覆盖已有 `.env`，也不会删除或重建已有数据库。
3. 运行 `.\scripts\start_windows.bat`。它会打开后端与前端两个窗口并尝试打开浏览器。

正常启动后，请访问：

| 用途 | 地址 |
| --- | --- |
| 中文网页 | <http://127.0.0.1:5173> |
| 后端服务 | <http://127.0.0.1:8000> |
| 接口文档 | <http://127.0.0.1:8000/docs> |

要停止服务，分别在后端、前端两个窗口按 `Ctrl+C`，或直接关闭这两个窗口。
每一步会看到什么、出错怎么办，请按 [Windows 安装教程](docs/08-Windows安装教程.md) 操作。

> 本仓库原本已有 **Author Persona Lab** 项目。为保护已有内容，「回声机制」完整放在
> 子目录 `echo-mechanism/` 中；根目录原项目文件未被删除或覆盖。现有 GitHub 仓库地址与名称仍为
> `author-personal-paper`，没有自行改名或另建仓库。

## 项目结构

```text
echo-mechanism/
├── backend/                 FastAPI 后端、SQLAlchemy 模型、Alembic 迁移与 pytest 测试
│   ├── app/                 应用代码（配置、数据库、健康检查）
│   ├── alembic/             数据库迁移
│   ├── tests/               后端测试
│   ├── requirements*.txt    直接依赖与锁文件
│   └── alembic.ini
├── frontend/                Vue 3 + TypeScript + Vite 网页
│   ├── src/                 首页、计划页、API 客户端、Pinia 仓库、样式与测试
│   └── package-lock.json    前端依赖锁文件
├── scripts/                 Windows 批处理脚本与只读辅助脚本
├── docs/                    面向初学者与后续开发者的项目文档
├── data/                    本地 SQLite 数据库位置（数据库不提交）
├── backups/                 本地备份位置（备份不提交）
├── .env.example             环境变量模板（不包含秘密）
├── AGENTS.md                后续会话必须继承的开发规则
└── ROADMAP.md / CHANGELOG.md / SECURITY.md / CONTRIBUTING.md
```

## 手动开发与测试（已安装依赖后）

下面的命令面向开发者。Windows 上打开“终端”或“命令提示符”，先进入本项目目录；不要与外层
Author Persona Lab 的命令混用。

后端（在 `echo-mechanism\backend` 目录执行）：

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip==26.3.1
.\.venv\Scripts\python.exe -m pip install -r requirements.lock
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

前端（在 `echo-mechanism\frontend` 目录执行）：

```powershell
npm ci
npm test
npm run build
npm run dev
```

Ubuntu/Linux 上的等价命令与部署边界见 [部署教程](docs/09-部署教程.md)。本版本是本地开发版，
**尚未达到生产部署标准**。

## 第一次打开项目，先读哪几篇

- [01 · 项目说明](docs/01-项目说明.md)：这个项目想做什么、当前做到哪里。
- [08 · Windows 安装教程](docs/08-Windows安装教程.md)：从检查环境到看到首页的每一步。
- [07 · 权限与隐私](docs/07-权限与隐私.md)：为什么未授权内容默认不公开。
- [12 · 开发进度](docs/12-开发进度.md)：本轮实际执行了什么、测试结果和下一步。
- [HANDOFF](docs/HANDOFF.md)：下一次接手的同事或 AI 应该先做什么。

## 版本与许可

本项目的目标版本为 `v0.1.0`。外层仓库已有一个属于旧项目 Author Persona Lab 的同名 Git 标签；
本次没有新建、移动或覆盖 Release/标签，也没有把开发分支合并到 `main`。
外层仓库根目录的 [MIT License](../LICENSE) 继续适用；引用和转载真实记忆内容前，请另行取得
内容权利人的明确授权。
