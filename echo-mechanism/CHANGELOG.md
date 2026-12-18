# 更新日志

本项目遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 的结构；日期采用项目所在时区的日期。

## [未发布]

### 修复

- 修复 Windows 批处理在中文代码页终端中出现“环境中设置/…p_windows.bat 不是内部或外部命令”、后端窗口无法启动的问题。
  所有 `.bat` 入口现在只含 ASCII + CRLF；中文输出、安装、启动、备份逻辑移至 Python，消除 cmd.exe 解析 UTF-8 批处理的错位。
- 新增批处理编码回归测试与中文 PowerShell/终端可直接使用的验证说明。

### 计划中

- 阶段 2：注册登录、原声与回声、关系树、权限、审核、授权、时间胶囊。
- 阶段 3：回声池、随机发现、搜索与标签、个人档案、时间轴。
- 阶段 4：漂流本 manifest 导入、OCR 与人工校对、原件关联。
- 阶段 5：生产级部署、Docker Compose、全面权限与恢复演练。
- 阶段 6：可配置 AI 适配器（可选、默认关闭）。

## [0.1.0] - 2026-12-17

阶段 0（项目初始化）与阶段 1（最小可运行系统）。**这不是完整产品，只是可实际运行的基础。**

### 新增

- 在 `echo-mechanism/` 建立独立子项目，保留外层 Author Persona Lab 文件不动。
- 面向初学者的中文文档、AGENTS.md、ROADMAP、SECURITY、CONTRIBUTING、环境变量模板与进度/交接文档。
- FastAPI 应用和 `GET /api/v1/health`：检查数据库连接及 Alembic 版本；`/docs` 可打开接口文档。
- SQLAlchemy 2.x 的 8 张核心表：`users`、`origins`、`echoes`、`attachments`、`authorizations`、
  `content_permissions`、`moderation_records`、`audit_logs`。
- Alembic 初始迁移 `0001_echo_core`：SQLite 外键、CHECK、唯一约束、部分唯一索引、复合外键与索引。
- SQLite 连接显式 `PRAGMA foreign_keys=ON`；应用不会自动建表，需通过 Alembic 迁移。
- Vue 3 + TypeScript 中文首页：真实后端连通状态、加载/正常/错误/重试状态；三个入口进入明确标示的计划页。
- 项目蓝图页、404 页、响应式纸张/书信风格、键盘焦点和减少动画偏好支持。
- Windows 脚本：`check_environment.bat`、`setup_windows.bat`、`start_windows.bat`、`backup.bat` 及辅助脚本。
- GitHub Actions 工作流 `Echo Mechanism CI`：后端 Lint、测试、迁移与真实 ASGI 健康冒烟；前端测试与生产构建。
  实现提交 `9dfb3ca` 的运行 `50067714373` 已在 Ubuntu 上通过两个 job（24s / 25s）。
- 自动化测试：31 个后端测试、9 个前端测试（初始版本）；批处理修复后新增 2 项回归测试，当前 33 个后端测试。

### 安全与兼容性

- 内容默认私有、审核待处理、授权缺失；没有默认账户、默认密码或自动授权。
- 健康检查失败不回传异常堆栈、数据库地址或内部内容。
- 历史时间精度 CHECK 约束拒绝缺少对应年/月/日的错误组合，不用 NULL 绕过。
- 通过 `@rollup/wasm-node` 兼容原生 Rollup 被 Windows 策略阻止的环境；SQLAlchemy 在需要时自动纯 Python 回退。
- 本地 Python 验证使用 Windows Python 3.11.3；前端使用 Node 24.22.3、npm 12.2.3；前后端依赖均锁定。

### 尚未提供

- 所有用户/内容/审核/授权/导入业务接口；登录与管理员后台；附件上传；搜索、导出、通知；AI。
- Docker Compose、生产部署、数据库恢复批量脚本、正式 Release。
