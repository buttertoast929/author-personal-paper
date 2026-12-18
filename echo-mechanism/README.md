# 回声机制 · Echo Mechanism

> 每一段被留下的文字，都有可能在未来得到回应。

**版本：v0.2.0（阶段 2 · 核心业务闭环）** · **当前状态：阶段 0/1 已在 `main`；阶段 2 已在 `feature/echo-mechanism-phase-2` 完成并验证，[PR #5](https://github.com/buttertoast929/author-personal-paper/pull/5) 等待项目所有者审阅，尚未合并。**

「回声机制」是一个为数字记忆、历史文字保存、跨时间回应和内容关联而准备的中文互动系统。
它未来会承接手写漂流本数字化项目经过**人工校对和授权**之后的内容，但本轮没有读取、
导入或公开任何真实漂流本资料。页面与测试中使用的都是虚构内容。

## 现在可以做什么

- 注册、登录、退出、恢复登录状态、修改显示名称/简介/展示时区。密码用成熟的 Argon2id 库散列；
  会话 Cookie 为 HttpOnly + SameSite=Lax，写操作校验 CSRF，登录/注册有频率限制。
- 创建原声、编辑、提交审核、归档；历史时间允许“不详 / 只知年份 / 年月 / 完整日期”，拒绝不存在的日期。
  新原声默认**私有、待审核、未授权**，创建者能查看自己的全部内容。
- 对原声确认或撤回公开授权，查看授权历史。公开展示必须**同时**满足：作者有效授权、管理员审核通过、
  已到 UTC 计划时间、生命周期有效、可见范围为公开。缺少任何一项都不可从公开出口读到。
- 公开原声列表与详情、**回声关系树**、创建回声、回复回声、选择私有/指定成员/公开、匿名显示、
  延迟公开（时间胶囊）、我的回声、编辑后重新审核和归档。
- “我的时间胶囊”只读取当前用户真实回声中的未来计划项目；未到期内容不会出现在普通用户或匿名访客的
  详情、关系树或公开列表中。到达时间后，后端按权限读取并幂等记录实际公开时间。
- 基础审核后台（待审原声/回声、通过/退回/拒绝、审核说明、用户概览）、授权管理、个人设置。
- 中文首页继续实时读取后端健康检查；真实业务页面全部调用后端 `/api/v1` 与 SQLite，没有静态假数据。
- 9 张业务表（含阶段 2 的 `user_sessions`）、迁移 `0002_user_sessions`、Windows 安装/启动/备份脚本、
  后端 50 项与前端 22 项自动化测试、Ruff/类型检查/生产构建。

## 现在还不能做什么

回声池随机发现、全文搜索与标签、收藏/举报/通知、时间轴与年度回顾、附件上传或受保护下载、
密码重置/修改、账号注销、数据导出、取消归档、真实漂流本档案导入和 AI 辅助**尚未实现**。
当前没有后台调度器：`published_at` 在满足条件的查询时幂等物化，而不是由定时任务推送。
完整边界见 [开发进度](docs/12-开发进度.md)、[已知问题](docs/13-已知问题.md) 与 [测试方案](docs/10-测试方案.md)。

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

### 第一次打开后怎样走完一遍

1. 在首页点“登录 / 注册”→“注册”。**第一个注册的本地用户自动成为管理员**；这是为单机小团队准备的引导方式，
   生产环境不应使用。后续注册用户是普通用户。系统不提供默认账号或默认密码。
2. 用刚才的账号登录后，点“留下我的原声”。填写虚构的标题和正文，把“期望的可见范围”选为“公开”，保存。
   原声详情页右侧会显示：待审核、未授权。此时公开列表里找不到它。
3. 在详情页点“确认公开授权”。再到“审核后台”找到待审核原声，填写可选的审核说明并点“通过审核”。
   现在条件全部满足，才可以在“公开原声”列表读到它。
4. 在详情页底部填写“回声正文”，可见范围可选公开/私有/指定成员；填写将来的“计划公开时间”并勾选匿名，
   还可体验时间胶囊。新回声仍是待审核，管理员到“审核后台”通过后，才能在关系树中看到。
5. 在关系树点击“回复这条回声”可以形成多级回复；登录用户可在“我的原声 / 我的回声 / 时间胶囊 /
   授权管理 / 个人设置”中管理。退出后可用另一个浏览器窗口或匿名窗口验证：私有内容、未到期胶囊和
   无权内容不可读；匿名回声对普通用户不显示真实作者。

> 本仓库原本已有 **Author Persona Lab** 项目。为保护已有内容，「回声机制」完整放在
> 子目录 `echo-mechanism/` 中；根目录原项目文件未被删除或覆盖。现有 GitHub 仓库地址与名称仍为
> `author-personal-paper`，没有自行改名或另建仓库。

## 项目结构

```text
echo-mechanism/
├── backend/                 FastAPI、SQLAlchemy 模型、Alembic、pytest
│   ├── app/api/             认证、个人资料、原声、回声、审核后台路由
│   ├── app/services/        权限、事务、审核、授权、关系树、序列化与审计
│   ├── app/schemas/         请求/响应模型
│   ├── app/core/            配置、密码哈希、限流
│   ├── alembic/versions/    0001_echo_core、0002_user_sessions
│   └── tests/               后端 API、权限、时间、约束与迁移测试
├── frontend/                Vue 3 + TypeScript + Vite 网页
│   ├── src/api/             通用 API 客户端与类型
│   ├── src/stores/          auth（登录会话）与 system（健康状态）
│   ├── src/views/           首页、登录注册、原声、回声、时间胶囊、授权、后台、设置
│   ├── src/components/      EchoNode 递归关系树
│   └── src/**/*.spec.ts     Vitest 测试
├── scripts/                 Windows 批处理脚本与只读辅助脚本
├── docs/                    项目文档（01–13 与 HANDOFF）
├── data/、backups/          本地 SQLite 与备份（均不提交）
├── .env.example             环境变量模板（不含秘密）
└── AGENTS.md / ROADMAP.md / CHANGELOG.md / SECURITY.md / CONTRIBUTING.md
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
**尚未达到生产部署标准**。生产方向至少需要 HTTPS/`ECHO_COOKIE_SECURE=true`、共享式限流、
独立安全的管理员引导、真实管理员审批流程与 PostgreSQL 实测；这些不在阶段 2 的已验收范围内。

## 第一次打开项目，先读哪几篇

- [01 · 项目说明](docs/01-项目说明.md)：这个项目想做什么、当前做到哪里。
- [08 · Windows 安装教程](docs/08-Windows安装教程.md)：从检查环境到注册、授权、审核和验证权限的每一步。
- [06 · 接口文档](docs/06-接口文档.md)：22 个路径、登录/CSRF、状态码与手工调用。
- [07 · 权限与隐私](docs/07-权限与隐私.md)：公开条件、匿名边界、时间胶囊和实际已验证的保护。
- [12 · 开发进度](docs/12-开发进度.md)：本轮实际执行了什么、测试结果和下一步。
- [HANDOFF](docs/HANDOFF.md)：下一次接手的同事或 AI 应该先做什么。

## 版本与许可

本项目当前代码与文档版本为 `v0.2.0`，没有创建、移动或覆盖 Release/标签；PR 合并须项目所有者明确确认。
外层仓库已有属于旧项目 Author Persona Lab 的 `v0.1.0` 标签，本阶段没有改动它。外层仓库根目录的
[MIT License](../LICENSE) 继续适用；引用和转载真实记忆内容前，请另行取得内容权利人的明确授权。
