# 更新日志

本项目遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 的结构；日期采用项目所在时区的日期。

## [未发布]

### Alpha 独立虚构体验环境《未寄出的四季》（feat/alpha-demo-experience，待审阅）
- 新增独立体验工具（非正式产品功能）：Pillow 本地生成 24 页/32 分区全虚构样本图片、24 处模拟 OCR 错误的 manifest 与模拟 OCR；不读真实北秋资料、不调用真实 OCR/付费 AI。
- 新增 `demo/` 的创建/启动/停止/重置/只读验证工具；两个独立 DB/附件/配置/Cookie，端口 8101/5181 与 8102/5182；根目录 `Demo-1..7*.bat`；`demo/runtime/` gitignore；本地随机演示密码不入库。
- 模式 A 仅13虚构账号与样本文件（业务零预置）；模式 B 通过正式 HTTP API 完整生成 27条目/25原声/40回声（5未来时间胶囊）/27审核/26档案授权版本/3跨页/5多作者页/4组多层关系。页面顶部条件显示全虚构横幅；未改 API/迁移/角色/业务功能。
- 新增体验教程、人工验收任务卡、演示账号说明、体验环境验收报告；未自动合并/未发布。
### R1.1 Alpha 验收收尾（`fix/alpha-acceptance-followup`，待审阅）
- 修复 Alpha-L01：原声关联卡不再把原声自身 coarse granted 显示成档案“全部 8 项”授权；新增 `originAuthorizationCoarseLabel` 与带 permissions 的 `archiveAuthorizationStatusLabel`，按真实权限计数/范围显示；新增授权标签回归测试（未授权、仅公开展示、部分、完整、撤回、两模型不同范围）和原声预览视图回归测试；未修改授权数据/后端权限。
- 修复 Alpha-L02：新增 `CURRENT_STATUS.md` 当前版本入口；更新 README/AGENTS/CHANGELOG/docs12/docs13/HANDOFF 的合并状态与测试数量，历史验收报告保留原始日期/结论。
- 修复 Alpha-L03：新增根目录 `pytest.ini` 将后端 pytest 与预处理 unittest 环境隔离；新增 `scripts/run_tests.py` 统一入口依次调用 backend pytest、preprocessing unittest、frontend test/build 并汇总失败；更新测试方案/README。实际：后端106、前端75、预处理5、构建通过，统一入口四套件 PASS。
- 修复 R11-B01（浏览器验收发现的阻断 UI 编辑问题）：允许既有档案生成原声的 PATCH 保留 `archive_import` 来源，拒绝伪造/改写档案来源；编辑页锁定来源并正确显示“档案条目生成（保留来源）”；新增后端/前端回归。
- 新增 R1.1 验收报告/浏览器完整验证记录/待决策规则/更新遗留清单；25/25 步完整浏览器正向 UI 业务验证通过（见 docs），补 19 张虚构截图及手机尺寸抽样检查。
- 不新增数字书架/主动投递/AI 推荐等产品功能；数据库迁移仍为 0009 未新增/未修改。
### 档案闭环 M4：原声生成、关联已有原声与撤回传播（PR #22，已合并）

- 新迁移 `0009_archive_origin_links`（28→**29 张业务表**）：`archive_entry_origin_links`（entry/origin 各自 UNIQUE、generated/linked、
  authorization_id、linked_by、`provenance_snapshot` JSON、created_at）；无回填/不改旧表。
- 新管理员 API：`GET .../entries/{id}/origin-preview`（阻塞/警告/正文/最新授权/当前关联）、`POST .../generate-origin`（私有待审核原声草稿+快照）、
  `POST .../link-origin`（关联已有原声不重复）、`GET /origin-links`、`GET /origin-candidates`；写需 CSRF+`archive:origin` 限流。
- 前置门槛：条目审核 approved + 最新档案授权有效且 `generate_origin=true`；生成原声固定 private/pending/missing，作者为当前管理员，支持匿名署名；
  关联已有原声不改其内容/作者，防重复一对一；公开关联还需条目 `public_display=true`。
- 统一公开闸门接入 `publicly_visible_origin`：有关联的原声必须条目仍 approved 且最新档案授权有效含 `public_display`，且保留原声自身审核/授权/计划公开条件；
  撤回/到期物化清空 published_at，匿名404/公开列表/推荐/池同源隐藏；重新授权恢复。
- 新页面 `/admin/archive/entries/:id/origin`「原声生成预览」：来源/正文/最新授权/阻塞原因、生成标题/匿名选项、关联已有原声候选、已关联卡片与来源/授权快照、去审核/授权/原声详情链接；
  内容条目管理卡片新增入口；CSS/新类型。
- 验证：后端 **105 passed / 81.20s**（M3 102 + `test_archive_origins.py` 3 项：预览阻塞/生成与快照；关联已有原声防重/公开原声需 public_display；
  公开闸门与撤回/到期传播）；Ruff 通过（101 files formatted）。前端 **20 files / 67 passed**（新增 `ArchiveOriginPreviewView.spec.ts` 2 项），构建 **93 modules / 913ms**。
  OpenAPI **57 paths / 72 operations**；迁移29表/metadata compare/升降级通过。
- 无头 Edge 实际演示：补登记第4版部分授权（公开展示/生成原声/他人回应/随机推荐）→预览可生成→生成“虚构档案来信 · 原声草稿”
  `/origins/bd94b409-364c-4e40-90e2-8debec8ab11d`；快照三来源校对第4/4/1版；私有/待审核/未授权。实际模拟公开后匿名200；
  通过 API 撤回档案授权→真正无Cookie匿名404、published_at清空、gate false；重新授权（最终v8）→匿名200恢复。375–1920px/683等效200%无溢出；3张 M4 截图。
- 文档 docs/30 操作手册、31 实际测试报告、32 迁移0009说明；更新 docs/05/06/07/20、README、HANDOFF、AGENTS、CHANGELOG。
- **M4 完成待审阅、未合并。** 未做通用附件上传/下载、通知、解除关联/删除工作流；公开闸门未逐一强制 allow_echo/recommendation/download/external_ai。

### 档案闭环 M3：独立档案审核与 8 项授权登记（PR #21，已合并）

- 新迁移 `0008_archive_governance`：新增 `archive_reviews`、`archive_authorizations`、`archive_authorization_events`（25→**28 张业务表**）；
  不修改/回填旧表；不改原声 `moderation_records`/`authorizations`。
- 独立档案审核：`GET/POST /api/v1/admin/archive/reviews`；决定 approved/rejected/changes_requested，append-only；拒绝/需修改必须填写说明；
  同步目标 review_status，不触碰授权/可见性/原声；任何管理员操作仍需 CSRF/限流。
- 独立授权：`GET/POST /api/v1/admin/archive/authorizations`、`POST .../authorizations/{id}/revoke`；8 项布尔权限
  digital_save/internal_view/public_display/generate_origin/allow_echo/allow_recommendation/allow_download/external_ai；
  必填依据说明、可选凭证编号/到期时间；追加版本号，全 8 项=granted、部分=partially_granted、待确认/已拒绝必须无权限；
  撤回只可撤回最新有效版本，追加 revoked 版本+事件且保留权限快照；到期读取时幂等转 expired 并记事件；审核状态始终独立；
  粗粒度 authorization_status 仅镜像（rejected→missing），细粒度看授权版本；不写原声表/不公开/不调用外部 AI。
- 新中文页面 `/admin/archive/reviews`（待审队列/显示全部、选目标、审核决定+说明、审核历史）与 `/admin/archive/authorizations`
  （目标选择、8 项权限复选框、部分/全量提示、依据/凭证/到期、版本与依据列表、撤回原因/历史）；管理员后台顶部加入口；
  旧 M1/M2 页面/接口/权限均保持。
- 验证：后端 **102 passed / 77.02s**（M2 99 + 新增 `test_archive_governance.py` 3 项：审核独立/append-only/不授权；8项部分/全量/撤回/再授权/旧版本不可撤回；到期读取判定/过期不可撤回）；
  Ruff 通过（96 files）；前端 **19 files / 65 passed**（新增 `ArchiveGovernanceViews.spec.ts` 2 项）；生产构建 **91 modules / 891ms**；
  OpenAPI **52 paths / 67 operations**；迁移 28 表/metadata compare/升降级通过。
- 实际无头 Edge 虚构演示：审核条目通过→历史1条、待审条目0；授权登记 3/8 项(数字化保存/内部查看/公开展示)→第1版部分授权；
  撤回填原因→第2版已撤回（保留权限快照与撤回人/原因），审核仍通过；再登记 2/8→第3版部分授权；审计记录；授权页 8 宽度 375–1920/683 等效 200%无溢出；
  演示库既有3条原声时间戳早于 M3 且数量未增（更正 docs/25 先前误称演示 `/origins` 为空的表述；自动化临时库仍为0）。6 张 M3 截图。
- 文档新增 docs/27 操作手册、28 实际测试报告、29 迁移0008说明，更新 docs/05/06/07/12/13/20/25、README、CHANGELOG、HANDOFF、AGENTS。
- **M3 完成待审阅、未合并；M4 公开/转原声/关联已有原声/撤回传播与全部出口权限判定未实施；已登记授权不会自动公开/生成原声。**

### 档案闭环 M2：漂流本、内容条目与多页/多分区来源（PR #20，已合并）

- 新迁移 `0007_archive_entries`：新增 `archive_collections`、`archive_collection_pages`、`archive_entries`、`archive_entry_sources` 四表（21→25 业务表）；
  不修改/回填旧表旧数据；既有页面先保持未归属，由管理员在 UI 新建漂流本后归入。业务漂流本独立于导入批次。
- 新管理员 API：漂流本列表/创建/详情/修改、归入/移出页面、内容条目列表/创建/详情/编辑；匿名 401/普通用户 403，写需 CSRF+`archive:metadata` 限流。
- 一个档案页至多一本漂流本（跨本 409）；被条目来源引用的页面拒绝移出 409。内容条目可引用同页多个分区及跨多页来源，
  按提交顺序保存 `ordinal`、来源页、可选 region 文件与采用的**最新已提交正式校对版本**（自动，不采用草稿）；来源页必须属于同漂流本。
  拒绝重复来源、跨页 region、跨页/草稿 revision、未知作者账号。
- 条目含唯一编号（可手填或生成 ARC-…）、7 类型、作者显示名与**仅显式选择**的 author_user_id（不按姓名自动绑定）、
  可未知的真实日历历史时间、原始文字/校对文字快照（创建可留空由来源自动拼接）、备注与不是授权的 usage_scope；
  默认 `review_status=pending`、`authorization_status=missing`；更新内容后 review 回 pending，authorization 不被改动；
  **不创建 Origin、不公开、不授权**。审计只记 scope/count 元数据。
- 新中文页面：档案工作台（漂流本列表/创建、档案页、内容条目计数）、漂流本详情（信息编辑、归页/移出、页面卡片、条目列表）、
  页面浏览器（原图/整页/分区切换、只读 OCR 与当前正式校对、上一页/下一页）、内容条目列表与筛选、新建/编辑条目（来源勾选多页多分区、正文快照、备注/使用范围）。
  管理员后台/档案页详情加入口；新建条目留空文字时后端按来源页自动生成快照。旧 M1 校对/版本/导入/图片权限保持不变。
- 验证：后端 **99 passed / 64.66s**（新增 `test_archive_entries.py` 3 项：漂流本权限/归页；多分区多页来源/不自动绑定作者/校验；更新回待审核不改授权/被引用页移出 409）；
  前端 **18 files / 63 passed**（新增 `ArchiveM2Views.spec.ts` 3 项）；生产构建 87 modules 通过；Ruff 通过；OpenAPI 实测 **49 paths / 62 operations**。
  无头 Edge 实跑独立演示库虚构素材：新建漂流本、归入 2 个虚构页、选页1分区#1+#2+页2整页创建条目 `ARC-222B756A94`；
  实际读回 3 个来源、校对版本 v4/v4/v1，两页自动拼接文字均有；条目 pending/missing，`/origins` 为空；
  页面浏览器 2 个分区、大图 naturalWidth=640、切分区加载；375/390/683/768/1024/1366/1440/1920 px 工作台无横向溢出；6 张 M2 截图。
- 文档 docs/24 操作手册、25 实际测试报告、26 迁移说明；更新 docs/05/06/07/12/13/20/README/CHANGELOG/HANDOFF/AGENTS。
- **M2 完成待审阅、未合并；M3 独立审核与 8 项授权登记、M4 转原声/关联已有原声/撤回传播未实施。**

### 档案闭环 M1：OCR 人工校对与版本历史（PR #19，已合并）

- 先完成架构审查与 M1–M4 总体实施计划；复用 `archive_sources`/`archive_pages`/`archive_files`（region 行作为分区身份）/`archive_text_versions(ocr_raw)`，
  不重复创建导入批次、页面、分区、原始 OCR 实体；M2–M4 尚未实施。
- 新迁移 `0006_archive_proofread_revisions`（21 张业务表）：新表 `archive_proofread_revisions`，页内递增版本号/唯一约束、
  draft/submitted、正文、校对说明、不确定/未识别标注片段、created_by、时间、恢复来源自关联。旧库已有 manual proofread 回填 v1 submitted；
  新导入带上游 proofread 同样生成 v1；OCR raw 永远只读、旧当前正式文本兼容副本只在正式提交/恢复时更新。
- 新管理员 API `/admin/archive/pages/{id}/proofreading`（workspace/历史）、`.../drafts`（201 新草稿版本）、`.../submit`（201 新正式版本）、
  `.../revisions/{revision_id}/restore`（仅 submitted，生成新版本）；全部管理员、写需 CSRF+限流，`expected_version_no` 并发冲突 409 不写库。
  草稿不替换正式文本；正式正文/标注变化把已审核页重置 pending；审计只记版本元数据不记正文/说明/标注。
- 新中文工作台（1440 两栏/375 单列）：原图/处理后整页/分区切换、缩小放大/复位、拖动平移、上一页/下一页、只读 OCR 原文、
  人工校对 textarea、选中标记不确定/未识别、校对说明、保存草稿/提交确认、dirty/离开提醒、历史版本列表与恢复到新版本、冲突“读取最新版本”；
  档案详情加“进入人工校对工作台”“校对版本历史”入口。无新依赖、不使用 localStorage 存正文。
- M1 验证：后端 **96 passed**（新增 4 项校对测试：权限/CSRF、草稿提交审核重置/raw不变/审计、恢复/草稿限制、并发一成一败；另迁移回填1项）；
  前端 **17 文件 60 passed**（新增工作台 4 项）；生产构建通过（76 modules）；ruff 通过；OpenAPI 44 paths/52 ops。
  无头 Edge 实跑虚构档案：图片加载、150%缩放、拖动 translate(38,26)、分区切换、草稿第2版/提交第3版/恢复第4版、OCR原文不变；
  375/390/768/1024/1366/1440/1920px 无横向溢出、683px 等效200%无溢出；6 张截图 `docs/ui-review/archive-proofread-*.png`。
- 文档：docs/20 架构审查与计划、docs/21 操作手册、docs/22 实际测试报告、docs/23 迁移0006说明，并同步 docs/05/06/07。
- **M1 完成并暂停，未合并 PR #19**；M2 条目/多页多分区、M3 授权审核、M4 转原声均未做。

### H1-C：时间胶囊、原声书写与管理后台（PR #18，已合并）

- 时间胶囊：改为自然中文（作者预览与普通用户不可访问、到期仍需审核/授权/可见范围）；去 UTC/后端/数据库/关系树等技术字样；
  卡片显示内容提示、预计开启日期与剩余天数、明确时区、可见范围、审核状态、当前状态、实际公开时间（仅 published_at 有值）和原声链接；
  状态不会仅因到期写成已公开。新增全部/尚未开启/已经开启（按约定时间）筛选，并明确“已经开启”不等于公开。
- 创建原声：正文桌面最小高度 490px（小屏 300px）、起始14行、宋体约1.08rem/行高1.95；标题/正文/标签实时计数与提交前错误聚焦；
  可见范围留主表单，来源/匿名/历史时间/计划公开时间收进默认收起的更多设置（编辑默认展开）；新增本地保存前预览、未保存提示、站内离开 confirm 与 beforeunload。
  默认私有、待审核、未授权与审核/授权分离不变；不使用 localStorage 长期存正文，未实现自动保存草稿。
- 管理后台：顶部“运营工作台”优先展示待审核原声/回声与北秋档案导入，待处理提醒，站内分区导航；权重整段移至页面下部默认折叠 details，
  管理员仍可展开保存；保留所有审核表单/按钮/权限与系统信息。当前后端无审计查询 API，仅记录本次打开页面的审核成功记录（刷新不保留、无审核说明），不造假历史。
- 前端 16 文件 **56 passed**（新增时间胶囊 2 项、编辑器 1 项、管理员 1 项，保留既有覆盖），生产构建通过；后端回归 **91 passed**（无后端改动）。
  无头 Edge 实测三页面 375–1920px 无横向溢出、683px 等效200%重排；时间胶囊/原声预览/管理后台运营优先与折叠状态截图见 docs/ui-review/capsules-*、origin-editor-*、admin-*。
- **H1-C 完成并暂停，未合并 PR #18**；未做全站旧样式迁移、持久审计 API、自动保存草稿。

### H1-B：回声池阅读体验（PR #17，已合并）

- 回声池普通卡片移除“推荐分 / 100”和常驻权重条；后端原始推荐 score/加权分项/排序、管理员权重配置与完整推荐说明页不变。
- 推荐理由改自然中文（正在等待第一封回信 / 来自约 N 年前的一段文字 / 与你偏爱的 N 个主题相遇 / 过去的今天 / 一次偶然的相遇）；
  公开天数按当前阈值区分“沉静了许久”、“公开还不到一天”与真实约数，不编造等待时长；未知理由不直接显示内部文案。
- 明确两种回声口径：底部改“你当前还读不到回声 / 你当前可读到 N 条回声”；公开等待与账号可见数同时存在时给出说明，不改权限/统计。
- 发现入口重排为“偶遇一段原声 / 翻阅原声集 / 等待回声 / 历史上的今天”+“随机换一批”；高级筛选收进默认关闭的 details，筛选与 URL 深链接保留且同步。
  结果摘要/空状态改自然中文；权重算法说明与近期浏览说明移至默认收起的 details，完整推荐说明仍可进入 `/discovery-rules`；近期浏览清除仍可用。
- 回声池卡片桌面 2 列（≤760px 单列），摘要 16px/行高 1.9，辅助文字对比与字号提升；保留纸张、宋体、墨绿/棕金视觉。
- 前端 15 文件 **52 passed**（新增/更新回声池自然理由及口径测试，不删旧功能覆盖）、生产构建通过；后端回归 91 passed（无后端改动）。
  无头 Edge 实测 375–1920px 无横向溢出、683px 等效 200% 重排、details 默认收起、快捷入口 URL/随机换一批/演示读者口径样例；截图见 docs/ui-review/pool-*.png。
- **H1-B 完成后暂停**；未做 H1-C，未合并 PR #17。

### 第一轮正式产品化 H1-A：导航与首页体验（PR #16，已合并）

- 导航重组：未登录“首页 / 发现 / 关于回声 / 登录注册”；登录后“首页 / 发现 / 时间胶囊 / 我的信笺 / 管理员专属管理后台 / 关于回声”。
  发现菜单含回声池、公开原声、等待回声、历史上的今天（后两项支持现有筛选的 URL 深链接）；我的信笺菜单收纳我的原声、我的回声、我的授权、我的邀请、个人资料、退出登录。
  Esc/外部点击/路由切换关闭，≤900px 改用可键盘操作的菜单按钮；原路由保留，新增 `/about` 为 `/roadmap` 别名并改写“关于回声”页。
- 普通用户信息净化：首页移除版本号、阶段、健康检查/SQLite/迁移等技术提示，页脚移除版本；管理员后台增加默认折叠的“系统信息与开发资料（仅管理员可见）”，保留版本和接口文档入口。
- 首页保留品牌标语、主布局、信纸/邮戳/墨绿视觉，动作改为“偶遇一段原声 / 留下我的原声 / 我的时间胶囊”，补充原声/回声概念、登录后个人快捷链接及待确认的漂流本背景说明（不编造年份/人数/经历）。
- 基础视觉变量统一：字号/行高/间距/阴影/焦点/动效时长；正文 16px、行高 1.8、长文 1.95；辅助色 `--ink-soft` / `--warm-deep` 调深并通过对比度实算；保留减少动效媒体查询。
- H1-A 测试：前端 15 文件 **51 passed**（新增 3、更新原测试且不删除既有功能覆盖）、生产构建通过；后端回归 **91 passed**（无后端改动）。
  无头 Edge 实开验证 375/390/768/1024/1366/1440/1920px 无横向溢出、683px 等效 200% 重排、Esc/外部点击菜单关闭；前后对比截图见 `docs/ui-review/`。
- **本轮只完成 H1-A 并暂停**：回声池推荐分/权重/筛选（H1-B）、时间胶囊/创建原声/管理后台整体布局（H1-C）、数据库/后端权限均未改。

### 成员邀请改为一次性高熵邀请（PR #15，待审阅）

- P2-01 隐私修复：移除按邮箱/用户名解析成员的路径；`member_identifiers` 非空一律 422，不区分/回显账号；旧成员关系继续有效。
- 新增迁移 `0005_member_invitations` / 表 `membership_invitations`：资源恰一、`permission=view`、`max_uses=1`、接受/撤销/过期时间；
  只存 `secrets.token_urlsafe(32)` 的 SHA-256 摘要，明文只在 201 创建响应返回一次；不写日志/审计。
- 新增 API `/api/v1/invitations`、`/mine`、`/accept`、`/decline`、`/{id}/revoke`：仅内容作者可为自己的 active+selected 原声/回声创建；
  72h、一次、只给 view 成员资格、不改管理员；接收者登录+CSRF 主动确认/拒绝；条件 UPDATE + 同事务写权限；已用/过期/撤销/拒绝 410；
  已接受不可撤销；并发同一邀请只成一人。
- 中文界面：新增“我的邀请”与“接受成员邀请”，支持创建邀请、复制一次性链接、输入邀请码/确认加入、拒绝、状态列表与撤销；
  原声/回声编辑页移除邮箱成员输入并引导使用邀请。
- 回归：后端 84→**91 passed**（新增 7）、前端 46→**48 passed**（14 文件，新增 2）、build/audit 通过；迁移/Concurrent accept 测试使用临时 SQLite。

### Windows 全新安装可复现性（PR #14，已合并）

- 修复全新 Python 3.11 venv 自带 pip 22.3.1 在 Windows 中文 GBK(cp936) 下读取 `backend/requirements.lock` 中文注释时的
  `UnicodeDecodeError`：锁文件说明注释改 ASCII，37 个 `name==version` 锁定行与版本完全未变、无 BOM。
- `scripts/setup_windows.py::run()` 为所有子进程在环境副本中补默认 `PYTHONUTF8=1`；6 个 Windows 入口保留 `setlocal` 内局部
  `set "PYTHONUTF8=1"`（不改系统 PATH/代码页/注册表）；失败返回非零且不会显示完成。
- 新增 3 项后端回归（81→84）：锁文件 ASCII+37 pin、入口顺序+无 setx、setup 子进程 UTF-8 且不修改父环境。
- 实跑（Windows 11 中文版 x64，Python 3.11.3/3.6 并存，Node 26.15.1/npm 12.2.3）：全新 venv 升级 pip 26.3.1 安装 37 包、
  空库迁移 0004、后端 **84 passed**、前端 **13 files 46 passed**、build/audit 通过；全新英文、含中文+空格目录真实 `setup_windows.bat`
  和 `start_windows.bat` 均 exit0/健康200/代理200；重复 setup 后 DB SHA 不变、`.env` 保留；缺失锁文件故障时 exit1 无误报成功。
- 详见 [19-Windows全新安装复验报告](docs/19-Windows全新安装复验报告.md)。仅证明本机/本轮范围；第二台干净 Windows PC/VM、Win10、ARM64、
  无预装 Python/Node 环境、离线/代理等仍未验证。
### 我的内容管理列表分页（PR #12，已合并）

- 修复 P2-07：`MyOriginsView`、`AuthorizationsView`、`MyEchoesView`、`CapsulesView` 不再固定只取第一页 50/100 条，
  新增 `fetchAllPages` 按 `total/limit/offset` 读取全部页（空页/达到 total 即停止；安全页数上限内避免无限请求）。
- 新增 7 项前端回归（分页工具 3 + 四个真实页面 4）；前端 39→46 passed，build/audit 通过；不改后端、数据库或权限规则。
- 接管更新：PR #11 已合并（mergedAt 2026-12-18T09:03:07Z，merge `cea104c`；main CI `50262383142`/`50262383257` success）；
  README/ROADMAP/docs 12/13/HANDOFF 的旧“PR #11 待审阅”同步纠正。
  PR #12 随后已由项目所有者合并：mergedAt 2026-12-18T09:19:10Z，merge `ad850691`；合并后 main CI success。

### 独立项目验收（PR #13，已合并）

- 按所有者要求暂停新增功能后新增 docs/14–18 验收文档（项目全面验收报告、40 项实际功能清单、技术债务、正式运行前清单、下一阶段计划）。
- 验收实测：当时后端 81 passed、全新前端副本 46 passed/build/audit、空库迁移与临时前后端健康连接通过；40 项等权 A=27/B=6/C=1/G=6；
  场景五（档案→校对/授权→关联原声→他人回声）不通过；没有做新一轮完整浏览器自动化，证据口径见报告。
- **当时新发现 P1**：全新 Python venv 在 Windows 默认编码直接安装 `requirements.lock` 会 UnicodeDecodeError（中文注释）。
  已在 PR #14 修复并复验（见上）；原验收结论保留为历史；PR #13 由所有者合并（merge `6ee7beb`）。

### 独立质量审计修复（PR #11，已合并）

- P1：修复原声编辑页对非 selected 原声发送空成员名单导致保存 422；后端对空名单宽容，非空成员仍仅 selected 允许。
- P1：首次本地用户并发注册用 SQLite `BEGIN IMMEDIATE` / PostgreSQL advisory lock 串行化，恰只产生一个 bootstrap admin。
- P1：备份现在复制并校验档案图片副本；失败删除半套数据库备份，成功时独立目录恢复实测可通过受保护文件接口读取。
- P2：档案图片 URL 跟随 `VITE_API_BASE_URL`；关系树取满 20 层；编辑加载失败隐藏空白表单；退出失败保留登录态并提示、
  成功回首页卸载残留管理员视角数据；归档原声隐藏无效按钮/回复表单；CI 加 Python 3.11–3.14 矩阵与 Windows batch job；
  修 README 手工命令/Node 25 误放行。
- P3：偏好接口不再探测私有标签；空白/`#` 标签筛选返回 422 而非 500；docs 补 `npm.cmd`/PowerShell 提示。
- 新增 16 项后端测试（65→81）、6 项前端测试（33→39）；详见 [测试与修复报告](docs/测试与修复报告.md)。
  PR #11 已由项目所有者合并：mergedAt 2026-12-18T09:03:07Z，merge `cea104c`；合并后 main CI success。

### 合并后补丁（PR #10，已合并）

- 兼容 `ocr_proof` 已归档页面：活动 `annotations` 缺失时回退 `data/archives/batch_*` 的冻结人工校对快照，
  保存 `archived_at` 与 `engine=ocr_proof_archive`；归档快照无 raw OCR 时不伪造；新增第 7 个后端档案测试（当时总计 65）。
  PR #10 已由项目所有者合并：mergedAt 2026-12-18T03:25:48Z，merge `0cabff43`；合并后 main CI success。

### 计划中

- 阶段 3 后续：全文搜索、收藏/举报、通知、个人档案、时间轴。
- 阶段 4 后续：真实数据的人工校对/审核/授权及发布工作流、可视化删除/回滚。
- 阶段 5：生产级部署、PostgreSQL 实测、Docker Compose、全面恢复演练。
- 阶段 6：可配置 AI 适配器（可选、默认关闭）。

## [0.4.0] - 2026-12-18

阶段 4 · 北秋漂流本独立档案导入。已在本地通过自动化、虚构样例和 Edge 真实页面验证；
**[PR #9](https://github.com/buttertoast929/author-personal-paper/pull/9) 已由项目所有者合并到 main**
（mergedAt 2026-12-18T02:36:59Z，merge `a8da7fcc`；合并后 main CI success）；未发布标签/Release。
真实扫描/OCR/数据库未提交到仓库或测试；真实数据未自动导入。后续 OCR 归档校对快照兼容见 [未发布] PR #10。

### 新增

- 迁移 `0004_archive_import`：`archive_sources`、`archive_pages`、`archive_files`、`archive_text_versions`、
  `archive_import_failures`；19 张业务表。
- 管理员 API：`POST /admin/archive/imports/preview`（只读）、`POST /admin/archive/imports`（确认）、
  `GET /admin/archive/imports`、`GET /admin/archive/imports/{id}`、`GET /admin/archive/pages`、
  `GET /admin/archive/pages/{id}`、`GET /admin/archive/files/{id}`（管理员会话的受保护图片）。OpenAPI：35 paths / 43 ops。
- manifest 1.0 严格校验与只读预览：可定位的版本/字段/类型错误在写库前 422；预览返回 `preview_token`；确认必须带
  `expected_manifest_sha256` 与 `expected_preview_token`，变化时 409，不写库。
- 独立私有档案：导入固定 `visibility=private`、`review_status=pending`、`authorization_status=missing`；不创建 Origin，
  不进回声池；上游 `auth_level`/`authorization_status` 仅作 `upstream_*` 标签，绝不当作授权。
- 文件关联：内容寻址的受保护副本；`original` / `page` / `region` 三类，分区保留 box 与 index，需管理员会话读取。
- OCR 与人工校对：可选 `ocr_proof/data` 的 `pages`（`merged_text`/`blocks`/`source`）与 `annotations`（`text`/`status`/
  `meta.date`/`meta.auth_level`/`updated_at`）按 page_id 匹配；两种版本分开保存；历史日期支持未知/年/月/日并校验真实日期；
  没有 OCR 数据时状态为 missing，不伪造原文。活动 annotation 缺失时回退读取 `ocr_proof/data/archives/batch_*/`
  已归档导出快照（冻结的人工校对终稿），保留 `external_status` 与 `archived_at`；若活动校对稿存在则优先。
- 去重/失败：内容指纹全局唯一（原始、完整页、分区、OCR/校对、日期、分类/元数据）；重复跳转已有页不重复建档；同 manifest
  摘要下文件/内容变化作为冲突失败；新 manifest 摘要且内容变化允许相同 page_id 新版本，旧版保留。失败/上游错误/重复
  page_id/越界路径/缺文件等都有 `archive_import_failures` 记录与错误代码，正常页继续导入。
- 路径安全与来源追溯：安全相对路径解析、根目录/符号链接越界拒绝、可选 input_dir 重定位；批次/内容指纹/相对路径/哈希/
  分类/预处理元数据均可追溯；API 不返回本地绝对路径，错误消息清洗已知根目录。
- 前端：`/admin/archive` 只读预览/确认导入/预览页表/失败原因/最近结果/历史列表；`/admin/archive/pages/:id` 私有档案详情
  （受保护原图、整页图、分区图；OCR 原文与人工校对文本块）；审核后台入口；版本 `v0.4.0`。
- 预处理脚本兼容性：对用户提供的原脚本做最小修补（`findNonZero` 掩码 dtype、`findContours` 2/3 返回值、
  `HoughLinesP` (N,1,4)/(N,4) 形状），留原始备份；仓库审查副本在 `preprocessing/`，固定 OpenCV 5.0.0.93 / NumPy 2.4.6。
- Windows 初学者教程：`docs/17-Windows批量导入教程.md`；技术分析 `docs/15-预处理脚本审查与兼容性.md`、`docs/16-档案导入模块.md`。

### 验证

- 后端 `pytest -q` → **65 passed**（阶段 3 的 58 + `test_archive_import.py` 7）；Ruff check/format 通过。
- 前端 `npm test` → **10 文件 / 33 passed**；`npm run build`（vue-tsc+Vite）通过；`npm audit` 0。
- 预处理兼容测试 **5 passed**（虚构合成 PNG/倾斜线/四边形/CLI manifest），系统 Python 实测 OpenCV 5.0.0.93 + NumPy 2.4.6；
  CI 使用同版本 headless 轮子。
- 真实 Edge 用虚构样例验证：管理员 `/admin/archive` 填 manifest/输出/OCR 路径 → 预览“可新增 1 / 失败 2” → 确认导入
  “新增 1 / 重复 0 / 失败 2” → 详情页显示原图、完整页、分区图、OCR 原文、人工校对、历史日期、私有/待审核/未授权。
- 真实数据库从 `0003_discovery` 升到 `0004_archive_import`（不删库）；临时库/模型一致性/降级再升级通过。

## [0.3.0] - 2026-12-18

阶段 3 · 回声池与内容发现。已在功能分支通过本地自动化、虚拟样例和 Edge 真实页面验证；
**由项目所有者确认合并：[PR #7](https://github.com/buttertoast929/author-personal-paper/pull/7) 于 2026-12-18T02:00:12Z
合并，merge `62ee2fe`；未发布标签/Release。**

### 新增

- 迁移 `0003_discovery`：`tags`、`origin_tags`、`user_topic_preferences`、`origin_views`、`discovery_settings`（含默认权重行与和=100 CHECK）。
- 回声池 API：`GET /pool`（推荐/随机/最新/最早）、`/pool/on-this-day`、`/pool/tags`、`/pool/rules`、`/pool/preferences` GET/PUT、
  `/pool/views` POST/DELETE、管理员 `PUT /admin/discovery/weights`。OpenAPI 现为 29 个路径 / 36 个操作。
- 候选顺序：统一 `publicly_visible_origin` 权限过滤 → 筛选 → 近期浏览去重 → 评分 → 排序分页；空候选正常 200 空状态。
- 六项可配置推荐权重（默认 30/20/15/15/10/10，和必须为 100）：尚未收到公开回声、历史时间距离、主题偏好、
  长时间未被发现、时间纪念意义、随机探索；每条推荐返回 `score/components/weighted/reasons`，页面有独立规则说明。
- 筛选：`unanswered`（只按当前公开可见回声计）、历史 `year`、`tag`、`published_after/published_before`、最新/最早公开排序、
  固定 seed 随机探索；`mode=random` 可换一批；`seed` 保证分页可复现。
- 历史上的今天：仅日期精度为日、往年同月同日且已通过全部权限过滤的公开原声；`as_of` 可指定参照日期。
- 近期浏览去重：登录用户服务端 72 小时记录（可 POST/DELETE）；匿名访客 localStorage（72 小时，不含正文）传 `exclude_ids`。
- 原声标签：创建/编辑原声 `tag_names`（最多 8 个，规范小写/去重）；改标签与改正文一样重新待审并撤回旧授权；`pool/tags` 只统计公开候选。
- 主题偏好：个人设置页勾选公开标签，最多 10 个；只影响已通过权限过滤候选的排序。
- 前端新页面：`/echo-pool` 真实回声池、`/discovery-rules` 推荐规则；审核后台新增权重配置；设置页新增主题偏好；
  详情页显示标签并记录浏览；首页/导航指向回声池；版本 `v0.3.0`。
- 真实浏览器验证：回声池展示默认权重、4 段虚构公开候选与推荐分/理由；启用“历史上的今天”只剩精确日期匹配的 1 段；
  从回声池打开原声再返回后显示“权限过滤后 4 段 · 近期浏览避让 1 段 · 当前可发现 3 段”；规则页显示“先有权限，才有推荐”。

### 安全与边界

- 不使用外部 AI、向量数据库、点赞/人气排行；`long_undiscovered` 按实际公开时长计分（无独立曝光埋点）。
- 私有、指定成员、未授权、未审核、未到期、已撤回/归档/删除内容在评分前排除；私有/未来回声不计入“尚无公开回声”。
- 匿名本地近期浏览只存原声 ID 与时间；登录服务端浏览记录只能本人清除，不提供给匿名访客。

### 测试

- 后端新增 `test_discovery.py` 8 项，总数 58 passed；Ruff check/format 通过；迁移临时库/真实旧库升级到 0003。
- 前端新增回声池/规则、最近浏览工具、管理权重与主题偏好测试，总数 31 passed；vue-tsc + Vite 构建通过；npm audit 0。

## [0.2.0] - 2026-12-18

阶段 2 · 核心业务闭环。已由项目所有者确认，[PR #5](https://github.com/buttertoast929/author-personal-paper/pull/5)
于 2026-12-18T01:11:29Z 合并，合并提交 `93ca29d9ddfbb25605234fe8ad01cad2b0c828a8`；未发布标签/Release。

### 新增

- 注册、登录、退出、`/auth/me`、资料更新；Argon2id（`argon2-cffi` 25.1.0）密码哈希、未知账号 dummy hash、统一登录失败提示。
- `user_sessions` 表与迁移 `0002_user_sessions`；HttpOnly + SameSite=Lax Cookie、数据库仅存 SHA-256 令牌摘要、会话绑定 CSRF、过期/撤销检查。
- 注册/登录限流、写接口按用户限流、统一中文 422、403、429 提示；CORS 启用明确本地来源 + credentials。
- 原声：创建、公开列表、我的原声、详情、编辑、提交审核、归档；历史时间真实日历校验，UTC 入出，响应时间统一带 `Z`。
- 授权：作者确认/撤回 `public_display`、授权历史；内容编辑自动回到待审并撤回原授权；归档/撤回立即清除公开时间。
- 管理员：概览、待审原声/回声队列、通过/退回修改/拒绝、审核说明、用户概览；审核记录与审计写入。
- 回声：创建、回复、我的回声、详情、编辑、重提、归档；关系树按可见节点构建，隐藏父节点会连同后代隐藏；深度 ≤20、每页/树深上限、完整父链防循环检查。
- 可见范围：私有、指定成员（用户名/邮箱解析为真实已注册用户）、公开；匿名对普通用户隐藏作者，作者本人/管理员仍可见。
- 时间胶囊：未来 `publish_at`、UTC 比较与用户时区展示；查询时幂等物化 `published_at`；未到期内容不进入普通用户或匿名访客的详情、列表、关系树。
- 前端新 API 客户端、auth Pinia store、登录守卫、真实页面：登录/注册、公开原声、创建/编辑原声、详情与递归回声树、我的原声、我的回声、时间胶囊、授权管理、审核后台、个人设置。
- 首页三入口改为真实 `/origins`、`/origins/new`、`/capsules`；导航按登录状态与管理员角色显示；版本更新为 `v0.2.0`。
- 测试：后端从 33 增至 **50** 项，前端从 9 增至 **22** 项；覆盖认证、CSRF、限流、匿名、授权、审核、私有、指定成员、时间胶囊、循环/深度、迁移与时间时区。

### 安全与边界

- 公开必须同时满足有效授权 + 审核通过 + 已到计划时间 + 有效生命周期 + `visibility=public`；无权与未公开详情统一 404。
- 写操作必须登录 + 正确 CSRF；普通用户调用管理员接口返回 403；只有作者能编辑/授权/归档。
- 详情、列表、关系树与我的回声均经过统一服务；隐藏父节点不会通过子回声泄露。
- 审计 details 白名单过滤，测试确认不含密码、正文、令牌。
- 首个本地注册用户成为管理员，方便单机闭环；同账号可审自己的内容（无四眼原则），生产前必须替换引导与审批策略。详见 [已知问题](docs/13-已知问题.md)。

### 测试/验证

- 后端 `pytest -q`：50 passed；Ruff check / format 通过；Alembic 临时库升级、降级、再升级与 `compare_metadata` 通过。
- 前端 `npm test`：6 个文件 22 passed；`npm run build`（vue-tsc + Vite）通过。
- Windows 一键启动实际升级本地库 `0001_echo_core → 0002_user_sessions`；Edge 实测注册、创建原声、授权、审核、创建/审核回声、回复、设置未来匿名胶囊、审批、退出后核验；匿名访客只看到 2 条已到期的公开回声，未来胶囊正文不可见。
- 修复真实浏览器发现的时间序列化问题：SQLite 读回的 naive 时间曾在 JSON 中不带时区，导致前端按本地时间误读 8 小时；现在所有响应 datetime 字段带 UTC `Z`。

### 继承自上一分支

- `.bat` 入口保持纯 ASCII + CRLF、无 BOM，中文由 Python 输出；批处理编码修复 PR #3 已合并，不再使用过期的“PR #3 OPEN”说明。
- 保留 SQLAlchemy 官方纯 Python 兼容回退与 `@rollup/wasm-node` 前端 override。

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
- Vue 3 + TypeScript 中文首页：真实后端连通状态、加载/正常/错误/重试状态。
- 项目蓝图页、404 页、响应式纸张/书信风格、键盘焦点和减少动画偏好支持。
- Windows 脚本：`check_environment.bat`、`setup_windows.bat`、`start_windows.bat`、`backup.bat` 及辅助脚本。
- GitHub Actions 工作流 `Echo Mechanism CI`：后端 Ruff/测试/迁移/ASGI 健康冒烟；前端测试与生产构建。
- 自动化测试：33 个后端测试、9 个前端测试；Ruff、类型检查、生产构建通过。

### 安全与兼容性

- 内容默认私有、审核待处理、授权缺失；没有默认账户、默认密码或自动授权。
- 健康检查失败不回传异常堆栈、数据库地址或内部内容。
- 历史时间精度 CHECK 约束拒绝缺少对应年/月/日的错误组合，不用 NULL 绕过。
- 通过 `@rollup/wasm-node` 兼容原生 Rollup 被 Windows 策略阻止的环境；SQLAlchemy 在需要时自动纯 Python 回退。
- Windows `.bat` 入口只含 ASCII + CRLF；真实中文终端发现并修复了 UTF-8 中文批处理被 cmd 截断的问题（PR #3，后已合并）。

### 尚未提供

- 附件上传；搜索、导出、通知；AI；Docker Compose、生产部署、正式 Release。
