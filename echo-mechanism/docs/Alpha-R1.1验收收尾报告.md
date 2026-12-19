# Alpha R1.1 验收收尾报告

日期：2026-12-19（Asia/Shanghai）
基线：远程 main `5743440289320d911a789087bcfb9fde303abb19`（PR #23 已合并；业务候选仍为 `e4ec2536d25c610ab2e76c5d50d72d93c4801e0b`）
R1.1 分支：`fix/alpha-acceptance-followup`，独立 worktree，基于最新 `origin/main`；**未合并、未打标签、未发布 Release、未部署公网**。

## 0. 结论

- **可以进入 R2（建议先审阅并合并本 R1.1 修复 PR）**。本轮只修复已发现问题和补验证，不新增数字书架、主动投递、AI 推荐等产品功能；没有改动数据库迁移（仍 `0009_archive_origin_links`、29 张业务表、真实库未触碰）。
- 已修复 **Alpha-L01**（授权状态误导，含原声与档案两种模型、实际权限范围、当前档案闸门提示）、**Alpha-L02**（当前状态文档滞后及 CURRENT_STATUS 入口）、**Alpha-L03**（根目录 pytest 收集冲突及统一测试入口）。
- 浏览器正向验收发现并最小修复了一个原有阻断 **R11-B01**：档案生成原声的编辑页提交时发送既有 `source_type=archive_import`，后端 `OriginUpdateRequest` 不允许该值，导致所有者通过 UI 无法把生成的私有原声改为公开可见范围（通用校验错误兜底文案“提交的内容格式不正确…”）。修复后保留来源不可伪造/不可改写、原声快照不可变，未放宽授权；步骤 17 已通过 UI 重验。
- **25/25 步完整正向浏览器业务闭环通过**（实际 Edge 自动化、界面操作；包括多角色登录、审核、撤回、重启后重新登录）。所有截图来自完全虚构数据，保存于 `docs/ui-review/alpha-r11/`。手机 390×844 模拟检查了首页、档案工作台、原声生成预览：`innerWidth=scrollWidth=390`，无横向溢出。
- 最新结果：**后端 106 passed；前端 21 files / 75 passed；预处理 5 passed；构建 93 modules 通过；统一入口四套件 PASS**。与 R1 基线比较：后端 105→106（新增 1 项来源编辑回归），前端 67→75（新增 8 项授权文案/闸门回归），预处理 5→5，构建仍通过。

## 1. 修复与修改文件

| ID/问题 | 修复内容 | 相关文件 |
| --- | --- | --- |
| **Alpha-L01** | `archiveAuthorizationStatusLabel` 增加可选 permissions 参数：只在真实 8 项权限全部 true 时才显示“已授权（全部 8 项）”；部分授权按真实启用数显示（如“部分授权（5/8 项）”）；无细粒度数据时只显示“已登记授权，具体范围请查看详情”。新增 `originAuthorizationCoarseLabel` 区分原声自身 coarse 状态，不再套用档案 8 项标签。ArchiveAuthorizationView、ArchiveOriginPreviewView 传入真实 permissions。关联卡补充“当前档案公开闸门：满足/未满足”并明确原声可见性/审核/授权是原声自身记录字段，不等于经档案闸门后的当前实际公开；档案授权撤回后显示未满足/不会公开展示。 | `frontend/src/utils/archiveEntries.ts`、`frontend/src/views/ArchiveAuthorizationView.vue`、`frontend/src/views/ArchiveOriginPreviewView.vue` |
| **Alpha-L01 回归** | 新增 6 项授权标签回归：未授权、仅 public_display、部分授权、真实全 8 项、已撤回、档案与原声模型范围不同；新增/扩展视图测试：原声 coarse granted 不显示全部 8 项，撤回后关联卡明确闸门未满足。 | `frontend/src/utils/archiveEntries.spec.ts`（新）、`frontend/src/views/ArchiveOriginPreviewView.spec.ts` |
| **R11-B01（本轮新发现，阻断 UI 编辑；已修复）** | UpdateOrigin 请求接受既有的 `archive_import` 来源类型，使档案生成原声可编辑标题/正文/可见范围；服务层拒绝把档案来源改为其他来源（409）、也拒绝普通原声伪装成档案来源（422）。原声编辑页展示“档案条目生成（来源固定）”并锁定来源选择；原声详情正确显示“档案条目生成（保留来源）”，不再误标“此刻写下的文字”。未改变原声审核/授权/公开条件和任何权限范围。 | `backend/app/schemas/origin.py`、`backend/app/services/origins.py`、`frontend/src/views/OriginEditorView.vue`、`frontend/src/views/OriginDetailView.vue` |
| **R11-B01 回归** | 新增后端回归：生成的档案来源原声可 PATCH 可见性为 public（200）且来源仍为 archive_import；尝试改为 user_text 被 409 拒绝。 | `backend/tests/test_archive_origins.py` |
| **Alpha-L02** | 新增 `CURRENT_STATUS.md` 作为当前版本/候选/测试数量/限制的单一入口；更新 README、AGENTS、CHANGELOG、docs/12 开发进度、docs/13 已知问题、docs/10 测试方案、HANDOFF；纠正 PR #22 待审阅/main fa279d9/旧数量等当前状态描述。未修改历史验收报告（保留原日期/结论/测试记录）。 | `CURRENT_STATUS.md`（新）、`README.md`、`AGENTS.md`、`CHANGELOG.md`、`docs/10-测试方案.md`、`docs/12-开发进度.md`、`docs/13-已知问题.md`、`docs/HANDOFF.md` |
| **Alpha-L03** | 新增根 `pytest.ini`：根目录 pytest 仅收集后端 `backend/tests`（并设置 `pythonpath=backend`），不把预处理测试当作失败/排除项；预处理仍在独立 OpenCV/NumPy 环境运行全部 5 项。新增 `scripts/run_tests.py` 统一入口，分别调用 backend pytest、preprocessing unittest、frontend test、frontend build，继续跑完并汇总每套件退出状态（任一失败非零）。 | `pytest.ini`（新）、`scripts/run_tests.py`（新）、`docs/10-测试方案.md`、`README.md` |
| **L01 撤回可见性回归** | 扩展 M4 撤回测试：撤回后匿名/普通读者原声与回声树 404；管理员仍可读原声、授权历史含最新 revoked 与原因。 | `backend/tests/test_archive_origins.py` |
| **R1.1 验收记录** | 新增本报告、浏览器完整业务验证记录、待决策业务规则；更新遗留清单；保存 19 张虚构页面截图。 | `docs/Alpha-浏览器完整业务验证记录.md`、`docs/Alpha-待决策业务规则.md`、`docs/Alpha-遗留问题清单.md`、`docs/ui-review/alpha-r11/*.png` |

未修改旧 R1 四份验收文档及旧测试报告，未改迁移/数据库数据，未改真实库/账号。

## 2. 测试前后比较与实际运行

| 套件 | R1 基线 | R1.1 最新 | 说明 |
| --- | ---: | ---: | --- |
| 后端独立 `pytest`（在 backend 目录） | 105 passed | **106 passed / 86.62s** | 新增 1 项来源编辑/不可伪造回归 + 原撤回测试追加断言 |
| 项目根目录 `pytest` | 1 collection error（preprocessing tests 包名冲突） | **106 passed / 88.93s，exit0** | `pytest.ini` 让根 pytest 仅收集后端；预处理由独立 unittest/统一脚本运行，未删除 |
| 前端全部 `npm test` | 67 passed / 20 files | **75 passed / 21 files / 2.95s** | +8 项 L01/闸门回归；旧测试全保留 |
| 图片预处理独立 unittest | 5 passed | **5 passed** | OpenCV 5.0.0/NumPy 2.4.6 系统 Python；`preprocessing/tests/test_preprocess_compat.py`，未排除 |
| 前端生产构建 | 93 modules | **93 modules / 1.06s 通过** | Vite 资产输出正常 |
| 统一入口 `scripts/run_tests.py` | 无（R1 只有分套件命令） | **四套件全 PASS，exit0** | 后端106、预处理5、前端75、build93；逐套件独立环境，不靠测试排除 |

实际命令（worktree `echo-mechanism`）：

```powershell
# 后端独立：在 backend 目录
..\author-persona-paper\echo-mechanism\backend\.venv\Scripts\python.exe -m pytest -q
# 根目录 pytest（仅后端测试）
..\author-persona-paper\echo-mechanism\backend\.venv\Scripts\python.exe -m pytest -q
# 预处理独立（独立 OpenCV/NumPy Python）
C:\...\Python311\python.exe -m unittest discover -s .\preprocessing\tests -v
# 前端
npm.cmd test ; npm.cmd run build
# 统一入口（真实项目默认用 backend\.venv\Scripts\python.exe；worktree 本次用 ECHO_BACKEND_PYTHON 复用已安装 venv）
$env:ECHO_BACKEND_PYTHON=...; $env:ECHO_PREPROCESS_PYTHON=...; & $env:ECHO_BACKEND_PYTHON .\scripts\run_tests.py
```

测试套件边界：后端 22 个测试文件覆盖 API/权限/时间/约束/工作流/导入/校对/条目/治理/原声/迁移/备份/Windows 脚本等；预处理 5 项覆盖 Unicode 路径图片读写、暗边裁剪、透视/倾斜/检测/分类与脚本 CLI manifest；前端 21 文件覆盖核心视图、管理台、H5/答辩体验、原声/回声/胶囊/档案与 L01。统一入口默认 backend `.venv` + 系统预处理 Python + npm；环境变量只能指定已有环境，不会安装依赖或跳过测试。

## 3. 浏览器完整业务验证

**25/25 步已实际通过界面完成**，详见 `docs/Alpha-浏览器完整业务验证记录.md`。使用独立临时 SQLite 与独立附件目录、四个虚构账号、两页完全虚构 manifest；账号注册/夹具/服务启动是测试准备，业务步骤全部由 Edge CDP 真实点击/输入/选择/提交（没有用 API 声明为 UI 成功）。初始浏览器运行在步骤17因 R11-B01 失败，修复并用新后端重载后重做了步骤17，继续完成18–25；不存在未修复的阻塞步骤。

关键页面截图：登录首页、导入预览、档案工作台、人工校对、版本历史、跨页条目、部分授权、原声生成预览、原声详情、回声关系、时间胶囊、授权撤回后页面（共12类）及后续重启/手机证据。截图目录 `docs/ui-review/alpha-r11/`，只含虚构姓名/内容，无登录令牌、无本机账号隐私资料。手机 390×844 检查首页/档案工作台/原声生成预览，无横向溢出；这是抽样检查，不等同全站移动端完整验收。

## 4. 边界行为（记录，不改语义）

见 `docs/Alpha-待决策业务规则.md`：重新授权满足条件后经既有物化逻辑自动恢复公开；缩小权限按最新版本 `public_display` 是否仍 true 决定是否隐藏（其他权限位不自动执行）；条目修改不覆盖旧原声正文/来源快照但使条目回待审核，从而档案闸门未满足、公开原声被隐藏；跨页来源只能按 entry（或独立 page，但 M4 闸门不读 page 授权）整体处理，没有按来源页单独撤回传播；时间胶囊到期也不能绕过已撤回的档案授权。均只记录并按现有代码/测试证据，未新增产品语义。

## 5. 当前候选与 R2

- **可合并/可审阅候选**：分支 `fix/alpha-acceptance-followup`（基于 main `5743440`；PR #24 创建后以 GitHub 的 head 为准），修复代码+回归测试+验收文档为一个可审阅提交链。**未合并前 main 仍是 `5743440`，不是 R1.1 修复版本**。
- **R2 建议**：可进入 R2 的规划/实施阶段；但必须先由项目所有者审阅并确认合并本 PR。R2 范围由所有者决定。当前仍不是生产就绪：L04–L12（附件/通知/删除与解除关联、逐出口权限、安全/HTTPS/MFA、PostgreSQL/真实规模、全站无障碍/跨浏览器）等未解决/未验证，不得直接处理真实资料或公网部署。
- 本轮未修改授权记录、未新增业务功能、未改权限、未改迁移、未覆盖真实库或用户文件；原工作区未提交用户文件保持不变（开发在独立 worktree）。
