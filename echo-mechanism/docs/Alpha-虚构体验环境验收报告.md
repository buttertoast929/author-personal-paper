# Alpha 虚构体验环境验收报告 ·《未寄出的四季》

日期：2026-12-20（Asia/Shanghai）
基线：远程 main `03391670a9eb27cae60805d2598092245b2e54e7`（PR #24 / Alpha R1.1 已合并）；本任务分支 `feat/alpha-demo-experience`（待所有者审阅，不自动合并）。
性质：**独立体验环境/演示工具**，不是正式产品功能；没有新增数字书架、主动投递、AI 推荐，没有新增 API/迁移/角色/权限。既有数据库迁移仍 `0009_archive_origin_links`（29 张业务表）。

## 1. 已交付

1. **完全虚构《未寄出的四季》24 页样本**：Pillow（系统 Python 3.11/Pillow 12.3.0、Windows 本机中文字体 Microsoft YaHei/SimSun/SimHei/SimKai）本地生成 960×1350 模拟纸张页，24 页 = 14 文字 + 8 混合 + 1 图像 + 1 空白；32 个分区；页眉页脚/图片水印/内容声明均为全虚构。不是实拍、不是真实北秋资料。
2. **当前真实导入器兼容的 fixture**：`manifest.json` 1.0、`input/` 原图、`pages/` 24、`regions/` 32、`ocr/data/pages/` 24 个模拟 OCR JSON。**明确 `source=fictional-ocr-simulator-v1（全虚构模拟，非真实OCR）`**；无真实 OCR/付费 AI 调用。没有 annotations，所以模式 A 校对从零开始；`校对参考-全虚构.json` 只在 fixture 根作为可选核对答案，不进入 OCR 数据目录。
3. **人工植入 24 处模拟 OCR 错误**（约 20–30 范围中央）：每页 1 处形近/漏笔字，例如 WJDS-P03 “老愧树”（正：老槐树）、P07 “纸鸳”（纸鸢）、P24 “漂流木”（漂流本）。`sample-summary.json`/校对参考记录每处正确词与错字。
4. **两个独立环境**：`demo/runtime/a` 与 `demo/runtime/b` 各自拥有数据库 `data/echo-mechanism.db`、附件 `data/archive_files`、独立 `demo.env`、日志与独立 Cookie 名。A 端口 **8101 API / 5181 Web**，B **8102 / 5182**，可同时运行，区别于正式默认 8000/5173。
5. **明显演示标识**：顶部深棕色横幅“演示环境 · 全部虚构 + 模式名 + 请勿输入真实个人信息或真实档案”，由启动器设置 `VITE_DEMO_LABEL` 条件渲染；正常正式启动不显示。健康检查服务名也带“未寄出的四季 · 模式 A/B”。两环境均为独立健康检查。
6. **Windows 初学者工具**：`echo-mechanism` 根目录 `Demo-1-创建体验环境.bat`、`Demo-2-启动从零体验.bat`、`Demo-3-启动完整体验.bat`、`Demo-4-停止演示.bat`、`Demo-5-重置演示.bat`、`Demo-6-查看账号说明.bat`、`Demo-7-查看体验路径.bat`。运行代码在 `demo/`（`fictional_book.py`、`generate_fixture.py`、`seed_demo.py`、`manage_demo.py`、`verify_demo.py`）；运行数据在 `demo/runtime`，已整体 `.gitignore`。
7. **人工教程/任务卡/账号说明**：见本报告末尾“交付文档”；面向无编程经验用户，用页面/按钮实际文案写步骤并列出当前做不到的功能。

## 2. 模式与账号

- **模式 A 从零体验**：独立 DB 只含 13 个虚构账号（1 admin + 12 user），**业务表零**：archive_pages=0、archive_collections=0、archive_entries=0、archive_origins=0、archive_authorizations=0、origin links=0、origins=0、authorizations=0、echoes=0；附件目录为空。仅有本地虚构预处理结果/模拟 OCR（及可选校对参考）。管理员可亲自操作导入→校对→建漂流本→建条目→审核→授权→生成→发布→回声→撤回。已通过浏览器在模式A实际做只读预览：24 new / 0 duplicate / 0 failed，未点确认导入，验证后 DB 仍全零。
- **模式 B 完整体验**：通过正式 HTTP API/TestClient（`seed_demo.py`）创建账号、导入24页、逐页提交校对、创建27条目与多分区来源、逐条审核、逐条档案授权、逐条生成原声、原声审核/授权/公开、回声/回复/胶囊；**没有直接 INSERT/UPDATE 业务表**；仅最终验证用只读 sqlite 查询。数据库当前13账号（1 admin+12 user）。
- **档案整理角色**：当前只有 admin/user，没有独立档案整理角色；管理员云舟兼任整理者，说明文档与账号文件明确标注。
- **账号安全**：统一随机本地演示密码只写在 `demo/runtime/演示账号-请勿提交.txt` 和 `demo/runtime/accounts.json`（均在忽略目录）；仓库不提交密码；账号邮箱全部 `@wujide.example.test`，显示名全部“虚构…”。

## 3. 实际生成规模（本地运行时精确计数）

| 项目 | 要求/目标 | 实际 |
| --- | --- | ---: |
| 虚构页面 | 24 | **24** |
| 分区 | — | **32** |
| 虚构参与者账号 | 约12名 | **12**（另有1管理员；共13账号） |
| 原声 origins | 15–25 | **25** |
| 回声 echoes（包含5枚未来时间胶囊） | 30–50 | **40** |
| 时间胶囊（当前模型=未来公开的回声） | 5 | **5** |
| 多层回声关系组（≥2层回复；含3层） | ≥3 | **4组**（根→回复→再回复…；最长4层节点） |
| 跨页条目 | ≥3 | **3组**（WJDS-P04+05、P10+11、P15+16） |
| 多作者页面 | ≥4 | **5页**（WJDS-P06/P09/P14/P18/P21） |
| 模拟 OCR 错误 | 约20–30 | **24处** |
| 内容条目 | — | **27** |
| 条目来源 | — | **30** |
| 档案审核记录 | — | **27**（全部条目独立审核通过） |
| 档案授权版本行 | — | **26**（2 granted /23 partially_granted /1 revoked；25个有原声的条目+听澜撤回产生1新版本） |
| 原声自身授权记录 | — | **22**（22条公开原声 granted） |
| 原声关联 links/快照 | — | **25** |
| 校对版本 | — | **24页官方v1**（模拟OCR原始错字保留） |

**原声状态实测**

- 3 条私有、待审核、原声授权缺失：`春雨里的泥土香（待审草稿）`、`热豆浆与路灯（待审草稿）`、`冬至的旧书页（未获公开授权）`。
- 22 条 visibility=public / 原声审核 approved / 原声授权 granted（其中 **20 条当前实际公开**；1 条未来预约、1 条来源授权被撤回由统一闸门隐藏）。
- 未来预约：`一扇没有关上的窗（预约）`（WJDS-P09 乔木；发布时刻=创建时+5天）；撤回隐藏：`雪夜借走的手套`（WJDS-P21 听澜；档案授权第2版 revoked，原声自身仍保留）。
- 实际公开原声列表（匿名 HTTP）**total=20**。三待审/一预约/一撤回均不出现在公开列表。

**回声状态实测**

- 33 条 public + approved + 已到时的公开回声；
- **5 条 public + approved + 未来（时间胶囊）**：所有者分别林秋1枚、小禾2枚、知夏1枚、拾光1枚；`/capsules`仅自己可见；
- 1 条 private + approved（归舟）；
- 1 条 public + pending（小禾在“汽水杯底的话”下待审核）。
- 4 组多层根：分别挂在 e02/e03/e12/e26；节点深度最大4层节点（g2a→g2b→g2c→g2d）；数据库 parent_echo_id 非空14行。

**页内状态样例**：P19 未获公开授权；P20 部分授权（4/8，含公开）；P01封面、P02说明、P23空白页、P24后记；P17无日期（unknown）；P12/P18/条目仅年份(2019/2022)；P22匿名；3组跨页；5页多作者。

## 4. 运行验证与隔离

- 生成/迁移：`alembic upgrade head` 在两个独立空库均到 `0009_archive_origin_links`；正式数据库 `echo-mechanism/data/echo-mechanism.db` 仍 `0004_archive_import`（只读核对，未迁移/未写入）。`analysis_engine/`、`family_survey/`等原工作区用户文件未动。
- 启动：实际用 `Demo-2`/`Demo-3` 启动两模式（新 PID），`GET /api/v1/health` 两服务 ok/0009；服务名分别包含“模式 A 从零体验/模式 B 完整体验”；实际 Edge CDP 打开两首页看到深棕演示横幅。
- 模式 B 浏览器实测：管理员 UI 登录 → 管理后台 → 档案工作台显示“业务漂流本1、已导入档案页24、内容条目27”；漂流本《未寄出的四季》24页·27条目；模式 A 管理员 UI 登录后只读预览24页/可新增24/重复0/失败0，未写库；模式 A 之后 DB 仍全零。截图保存在本机 runtime/browser-verify（非提交）。
- 隔离：只读核对三个数据库路径互不相同；A/B附件目录互不相同；全部数据在 `demo/runtime`（gitignore）；A/B健康与公开列表分别0/20；模式B全部公开原声按匿名入口仅20条。
- 工具实测：`Demo-1` 幂等创建不覆盖已有数据；`Demo-4` 停两个演示后两端口健康失败，正式 8000/5173 未被该脚本停；再用 `.bat` 启动两模式均成功；`reset --mode b --yes` 只重建 runtime/b 后再次完整种子成功（A未受影响）；随后又实测完整 `reset --yes`（both），两演示先停止且只重建 runtime/a、b，重种子成功、正式库仍0004。
- 只读校验脚本 `python -m demo.verify_demo --live`：全部 checks=true（含24页/27条/25原声/40回声/5胶囊/4多层/3跨页/5多作者/隔离/邮箱域名/两live公开数量与服务名）。
- 保持唤醒：本机额外运行标准 Windows `SetThreadExecutionState(ES_CONTINUOUS|ES_SYSTEM_REQUIRED|ES_DISPLAY_REQUIRED)` Python 进程（PID 45352，独立于演示服务），不修改电源策略；可通过删除 `%TEMP%/echo-keep-awake.stop` 触发停止。该辅助仅本次会话使用，不提交。

## 5. 变更文件/测试

**新增**

- `echo-mechanism/demo/`：`__init__.py`、`fictional_book.py`、`generate_fixture.py`、`seed_demo.py`、`manage_demo.py`、`verify_demo.py`
- `echo-mechanism/Demo-1..7-*.bat`（7个双击入口；其中1–5为要求的创建/两种启动/停止/重置；6/7为账号/路径辅助）
- 文档：`docs/Alpha-虚构漂流本体验教程.md`、`docs/Alpha-人工验收任务卡.md`、`docs/Alpha-演示账号使用说明.md`、本报告
- `.gitignore`：`demo/runtime/`

**修改（仅 Demo 环境标识/端口支持，不新增产品业务）**

- `frontend/src/App.vue`、`frontend/src/styles/main.css`：仅当 `VITE_DEMO_LABEL` 存在时显示全虚构横幅；正式启动不显示。
- `frontend/vite.config.ts`：默认仍5173/8000；仅当演示启动器设置 `ECHO_DEMO_WEB_PORT/ECHO_DEMO_API_PORT` 时切到对应端口/代理；日常正式开发行为不变。

**测试**：本任务未修改后端业务/迁移/正式测试。改完前端配置后运行既有 `npm test`、`npm run build` 以及 `scripts/run_tests.py`（后端106、预处理5、前端75、build93模块）应全通过；本报告在第6节记录实际复查结果。生成的样本数据/账号/运行截图不提交。

## 6. 最终复查与限制

- 最终实际复查：`demo/` 新增脚本 `ruff check demo` **All checks passed**、`compileall demo` 通过。改完 Demo 横幅/Vite条件端口后：`scripts/run_tests.py` **四套件全 PASS**（后端 106 passed / 96.55s；预处理5 passed；前端21 files /75 passed；构建93 modules / 1.23s）；`npm test` 独立运行 75 passed，`npm run build` 通过。所有既有正式测试保留，未新增/删除测试。
- 本次已修复/不处理的产品边界仍按 `Alpha-遗留问题清单`：附件/通知/解除关联/删除未实现；非公开 scope 未逐出口强制；无生产安全/并发/PostgreSQL。体验环境只在本机虚构数据，不对外部署。
- 当前完整环境所有档案生成原声所有者是管理员（M4 现状），虚构作者账号不是原声 owner；作者可公开阅读/回复/拥有自己创建的时间胶囊。
- 所有生成页面、OCR、校对参考只在运行时目录；重置/重新生成后账号密码与随机 ID/预约时间会变，文档所述“标题/页号/角色”稳定，文档不依赖具体 UUID。
- 任务未自动合并本分支、未打标签/Release、未部署。
