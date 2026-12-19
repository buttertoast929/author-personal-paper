# Alpha · 业务闭环验证记录

验收时间：2026-12-19（Asia/Shanghai）  
候选提交：`e4ec2536d25c610ab2e76c5d50d72d93c4801e0b`  
独立环境：`%TEMP%\EchoAlpha 验收 20261219\author-personal-paper-e4ec2536d25c610ab2e76c5d50d72d93c4801e0b\echo-mechanism`（中文+空格路径），候选自己安装的全新 `.venv` 与 `node_modules`，独立 SQLite `data\echo-mechanism.db`；**不是原工作区数据库/演示库/真实库**。

## 1. 环境/测试命令结果

- `scripts\setup_windows.bat`（中文空格目录）→ **exit 0**，Python 3.11.3、Node 26.15.1、npm 12.2.3；全新 venv 按锁定依赖安装；npm 139 packages；空库迁移 0001→0009 成功；frontend 构建/测试后续通过。
- `scripts\start_windows.bat --no-browser --no-pause` → **exit 0**；后端 PID 18912、前端 15124；`GET /api/v1/health` `ok / 0009_archive_origin_links`；`GET /` 200。
- 后端测试（在候选 `backend` 目录）：`.\.venv\Scripts\python.exe -m pytest -q` → **105 passed / 0 failed / 0 skipped / 86.03s**。从候选 `echo-mechanism` 根目录直接跑同一 pytest 会收集 `preprocessing\tests` 出现 1 个 collection error（`ModuleNotFoundError: tests.test_preprocess_compat`），非文档规定命令，见遗留清单。
- 前端测试（在候选 `frontend` 目录）：`npm.cmd test` → **20 files / 67 passed / 0 failed / 0 skipped / 3.13s**。
- 前端生产构建：`npm.cmd run build` → **exit 0 / 93 modules / 1.03s**。
- 服务关闭重启：关闭候选专属 7 个进程（18912/17464/29652/15124/6560/15780/25100）→ 8000/5173 释放；再次 start_windows.bat → 新后端 PID 7556、前端 7320；health ok/前端200。
- 旧 DB 迁移：新建 `%TEMP%\EchoAlpha 验收 20261219\旧版 测试迁移.db`，先 upgrade 0005，插入旧 OCR raw/manual proofread，再 upgrade head → 0009；HEAD `0009_archive_origin_links`，29 张业务表，raw/manual 原文仍相同，生成 submitted v1（`restored` 备注为“导入时带入的既有校对文本（校对工作台启用前）”），collection 初始未归属 0。
- 实时 API 主链路脚本（候选 venv Python + urllib 独立 cookie jar）：`run_full_loop.py` → `FULL_LOOP_EXIT=0`；输出结构 `%TEMP%\EchoAlpha 验收 20261219\full_loop_results.json`。
- 实际浏览器：无头 Edge 159 CDP；`run_acceptance_browser.mjs` → `BROWSER_EXIT=0`；截图仅存于该临时目录（`browser-*.png`）。

## 2. 四类虚构账号

| 角色 | 显示名 | 注册/登录 |
| --- | --- | --- |
| 管理员 | 虚构管理员甲（首注册自动 admin） | 候选空库 `POST /api/v1/auth/register` 201；本次同时创建其他三个账号 |
| 作者 | 虚构作者林秋 | 201；被主条目 `author_user_id` 显式关联；回复回声者 |
| 普通参与者 | 虚构普通参与者小禾 | 201；被主条目非作者；浏览公开原声并发回声 |
| 无关联用户 | 虚构无关联用户小松 | 201；作为权限边界账号（未参与、无授权） |

密码为仅用于此独立临时库的随机虚构测试口令，不写入仓库；所有资料、姓名、账号均完全虚构，非真实人物。

## 3. 20 步业务闭环（实际实测）

状态定义：通过/部分通过/失败/未验证/当前不支持。以下 20 步均在独立候选空库实际执行；“浏览器”列如实标注是否用 UI 实际完成。

| # | 业务环节 | 状态（主验证） | 实际证据 / 方法 |
| --- | --- | --- | --- |
| 1 | 导入虚构 manifest.json（两页） | 通过（实时 API） | `POST /api/v1/admin/archive/imports/preview` → new_pages=2/duplicate=0；`POST /imports` → imported_pages=2；`GET pages` total=2（虚构页_001/002） |
| 2 | 保存原始扫描和预处理图片 | 通过（实时 API/DB） | 导入详情 files：两页均 original/page/region（page1 `(original,0),(page,0),(region,1)`；page2 同）；文件副本在候选 `data\archive_files` 受保护目录，信息非公开；未对外公开图片 |
| 3 | 导入 OCR 原始结果 | 通过（实时 API） | 两页 `GET pages/{id}` 的 ocr_raw.text 分别为“虚构 OCR 原始文本：第一行…”与“第二页虚构 OCR 原文…”（第二页文档独立） |
| 4 | 在应用内进行人工校对 | 通过（实时 API；浏览器只读核验历史） | admin `POST .../proofreading/drafts` 与 `.../submit` 草稿/正式均 201；浏览器实际打开校对历史见 6 个版本卡 |
| 5 | 建立多个校对版本 | 通过 | page1 版本 1–6：`[6,5,4,3,2,1]` 状态 `[submitted,submitted,draft,submitted,draft,submitted]`；v2/v4 草稿、v3/v5/v6 正式 |
| 6 | 查看并恢复历史校对版本 | 通过（API 恢复；浏览器查看历史） | `POST .../revisions/{v1_id}/restore` expected5 → v6 submitted，`restored_from_version_no=1`；OCR raw 仍等于初始文本；浏览器历史标题显示“第6版 已提交 当前正式版 / … / 第1版 已提交” |
| 7 | 创建一页多个内容条目 | 通过 | 同一 collection/page1 创建两条：主条目 `ARC-EFE7AAC2B9`（跨页）与同页另一条 `ARC-F8F463074E`；浏览器条目列表实际显示2条 |
| 8 | 创建跨两个页面的完整内容条目 | 通过 | 主条目 sources ordinal 1=虚构页_001 v6、ordinal 2=虚构页_002 v1；proofread_text 含两页校对文字；`author_user_id` 显式=作者林秋，history/原始文字保留 |
| 9 | 登记档案授权 | 通过（实时 API；浏览器查看撤销后版本） | `POST /admin/archive/authorizations` v1 `partially_granted`；8 权限仅勾选 internal_view/public_display/generate_origin/allow_echo/allow_recommendation=true，其余 false；依据/凭证 `ALPHA-FICTIONAL-AUTH-001`；浏览器授权历史显示 v2已撤回、v1部分授权 |
| 10 | 完成档案审核 | 通过（API/浏览器） | `POST /admin/archive/reviews` decision approved + 说明；条目 review_status=approved；浏览器审核历史1条（ARC-EFE7AAC2B9、审核通过、虚构管理员甲、说明） |
| 11 | 由内容条目生成原声草稿 | 通过（API 生成；浏览器查看关联卡/快照） | preview eligible=true；`POST .../generate-origin` title“Alpha 虚构来信 · 由档案生成”，生成 origin `24255881-e431-4040-a435-1b5bed75fb06`；初态 private/pending/missing；关联 relation=generated；浏览器关联卡/来源快照显示（UI文案缺陷见 L01） |
| 12 | 预览并根据权限公开原声 | 通过（实时 API） | 管理员授予 origin public_display 授权（scope=public_display）、`POST /admin/origins/{id}/moderation` approved、owner PATCH visibility public；匿名 GET `/api/v1/origins/{id}`=200，body==entry.proofread_text；anon view title正确 |
| 13 | 普通参与者查看原声 | 通过（API；浏览器仅撤回后负向） | participant cookie GET `/api/v1/origins/{id}`=200；匿名也200；撤回后 participant/匿名均经浏览器实际显示“暂时读不到这段原声”404 UI |
| 14 | 普通参与者创建回声 | 通过（实时 API） | participant POST `/api/v1/origins/{id}/echoes` body“普通参与者小禾的虚构回声…” visibility public → 201；admin moderation approved；匿名 origin 200 |
| 15 | 作者回复回声 | 通过（实时 API） | author POST `/api/v1/echoes/{echo_id}/replies` body“虚构作者林秋的回复…” visibility public → 201；admin moderation approved；回复者=虚构作者账号 |
| 16 | 创建延迟公开的时间胶囊 | 通过（API；浏览器匿名负向） | author POST `/origins` visibility public、publish_at=2026-12-20T15:26:35Z（+1天）；admin moderation approved；author public_display 授权；到期前匿名 GET=404；浏览器匿名打开为“暂时读不到这段原声”404 UI |
| 17 | 查看回声关系 | 通过（实时 API） | participant GET `/api/v1/origins/{id}/echoes` 返回含参与者回声与作者回复的树；撤回档案授权后匿名 tree=404 |
| 18 | 撤回档案公开授权 | 通过（API/浏览器） | `POST /admin/archive/authorizations/{v1.id}/revoke` reason虚构 → 201 v2 revoked；浏览器授权历史显示第2版已撤回；审核仍 approved；原声自身授权记录仍 granted（独立） |
| 19 | 确认公开展示同步停止 | 通过（API + 浏览器） | 撤回后真正无 Cookie 匿名 `/api/v1/origins/{origin}`=404；匿名 `/api/v1/echoes/{echo}`=404；匿名关系树=404；管理员仍能读取；浏览器 participant 与匿名 UI 显示404“暂时读不到这段原声”；公开列表不计 |
| 20 | 重启服务，确认保存数据和关系仍在 | 通过（实际重启+新会话） | 关闭候选进程→Windows 启动脚本重启→健康 ok/frontend200；新会话读回 pages2（done）、page1 head6/official6/history6/restored1/raw保留、collection2条目（main approved/extra pending）、sources2页、auth2版 revoked+partial、link generated+snapshot2来源、DSB counts users4/pages2/revisions7/entries2/sources3/reviews1/auths2/links1/origins2/echoes2；匿名仍404、admin origin200、author胶囊200 |

**方法边界**：20/20 步主验证通过的是实时 API；实际浏览器成功完成的工作台/校对历史/条目/关联预览/审核/授权历史查看，以及撤回后404与未到期胶囊404见 §4。**未把 API 结果描述成浏览器全部正向操作完成**；浏览器完整正向 UI E2E 标记“部分通过/未验证步骤”列入遗留。

## 4. 实际浏览器核验记录（无头 Edge 159，候选 fresh server）

- 管理员会话：`/admin/archive/library` 显示“档案工作台 | collections=1 | pages=2 | Alpha 虚构秋日漂流本”；
  `/admin/archive/pages/{page1}/proofreading/history` 渲染 **6 个 `.proofread-revision-card`**（标题第6版已提交当前正式版/第5版已提交/第4版草稿/第3版已提交/第2版草稿/第1版已提交）；
  `/admin/archive/entries` 显示两条 `ARC-EFE7AAC2B9 · 书信 | ARC-F8F463074E · 手写便条`；
  `/admin/archive/entries/{main}/origin` 渲染关联卡“Alpha 虚构来信 · 由档案生成”，快照“虚构页_001·整页·校对第6版；虚构页_002·整页·校对第1版”；卡显示原声可见性公开/审核通过/授权已授权（文案缺陷 L01）；
  `/admin/archive/reviews` 渲染1条审核历史（条目 ARC-EFE7AAC2B9、虚构作者林秋、审核通过、说明）；
  `/admin/archive/authorizations?...` 渲染2记录标题“第2版 已撤回 | 第1版 部分授权”。
- 参与者会话（真实 cookie）：`/origins/{origin}` 渲染“暂时读不到这段原声 / 没有找到这段原声。它可能尚未公开、已被撤回，或你没有查看权限。”；
- 匿名（清 cookie）：`/origins/{capsule}` 同样 404 UI（未到期）；不是直接展示内容。
- 浏览器脚本最终 `BROWSER_EXIT=0`；实际屏幕截图保存在临时验收目录，未提交仓库。

## 5. 数据一致性实测（补充 API/SQL）

| 检查 | 结果 | 证据 |
| --- | --- | --- |
| OCR 原始结果始终保留 | 通过 | 校对 6 版后 page1 `ocr_raw.text` == 导入初值；旧库迁移 raw 原文相同；page2 raw 独立 |
| 人工校对可追溯 | 通过 | versions 1–6 非覆盖（v2/v4 draft, v1/v3/v5/v6 submitted）；恢复 v1 生成 v6 且 restored_from_version_no=1 |
| 原声保留来源条目/校对版本 | 通过 | archive_entry_origin_links provenance_snapshot sources `[虚构页_001 v6, 虚构页_002 v1]`，auth version1/依据/凭证/权限；origin link 存在 |
| 重复导入不产生重复档案 | 通过 | 同一 manifest 再 preview：new_pages=0 duplicate_pages=2 total_pages=2；pages 仍2（未重复 commit 或新增页面；archive pages 仍2） |
| 重复生成不产生重复原声 | 通过 | 已关联条目再 `POST .../generate-origin` →409；DB Origin 数量2（生成主原声 + 胶囊），关联1（unit test also 409） |
| 跨页条目正确页面顺序 | 通过 | source ordinal [1,2] → `虚构页_001` then `虚构页_002`；snapshot 顺序同 |
| 一页多作者授权范围独立 | 通过（实际 API；页面图公开风险见下） | 同页两条目：主 approved→授权 partial→revoked，extra 始终 pending/missing（不共享审核/授权）；8权限逐项 true/false 正确，无整页图片公开接口 |
| 未授权部分可能被整页展示 | 通过（当前范围） | 档案页/图片仍管理员专属；M4公开对象是原声正文文本，不暴露整页图片或未授权原文；未实现附件/公开档案页，因此无整页图片展示路径可绕过 |
| 档案撤回影响相关原声/附件 | **部分通过** | 原声与回声/关系树全部匿名404（实测）；重新授权可恢复（unit test）。**附件功能当前不支持**，无附件可验证，不算通过附件撤回 |
| 档案修改不静默覆盖已公开原声 | 通过（实际 API） | 生成后修改条目 proofread_text/历史年（1952）→条目回 pending、历史日期1952，但 origin body 与原长度 unchanged、snapshot sources/授权版本不变（修改后条目另需重审，未覆盖原声） |
| 历史日期与数字化日期区分 | 通过 | 生成时条目历史 unknown → origin `content_time={precision:unknown, year:null}`，`digitized_at` 为生成时刻（与 created_at 同次时间但不同字段）；编辑条目为1952不改已生成原声当时的 content_time；未用入库日期补历史日期 |
| 删除/归档/撤回语义一致 | **部分通过/未验证** | 已验证授权撤回隐藏、原声仍保留且管理员可见、重新授权恢复；档案删除/解除关联 UI/API 当前不支持，未验证；附件/通知路径没有实现 |

## 6. 结论

- 公网/普通用户公开对象仅原声正文与通过既有原声审核的关联回声；档案原图/截图/OCR raw 全文仍只管理员。撤回档案授权后公开原声、回声、关系树全部匿名隐藏（API 404 + 浏览器 UI 404）。
- 完整主链路由实时 API 验证通过，数据一致性检查大部分通过；部分附件/删除/解除关联为未支持边界，浏览器完整正向 UI 闭环未全部实际走完。这两点必须在试用前向测试者说明。
