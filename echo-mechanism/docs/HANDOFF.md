# 回声机制 · 交接文档（HANDOFF）

## E0-01 · 最新交接（2026-12-27）：开放Agent平台设计与BIC-0.1-DRAFT（仅文档/契约，未实现）

- **本轮分支**：`docs/echo-agent-platform-foundation` 独立worktree，基于已合并PR#35/36的main树 `14e7ab21…`（远端main `2bd0ee66…`）。只新增`docs/platform/E0-01-*`、`contracts/`与更新AGENTS/ROADMAP/HANDOFF；没有修改现有业务代码/模型/迁移/运行API，没有启动/停止正式服务、没有读取真实正文或改真实库、无部署/Release/标签/外云/模型下载，不改小程序。未合并，等待所有者审阅。
- **Alpha核对**：已有本地R4.1B-2C迁移/2D切换完成证据：候选已切为日常入口；0012 head，release `0.4.0-r4.1b2a-a86177c`。人工验收后20条修订=10 legacy v1（未改）+10 native submitted v2；10页/32图私有保持。旧稳定0011及备份保留。Git尚未集成2B–2D脱敏记录/旧顶部状态滞后→建议作为必要文档收尾（不在本轮改真实环境）。详见[Alpha收尾状态](platform/E0-01-Alpha收尾状态.md)。
- **实际检查**：30模型表、75路由操作、25后端测试文件、66前端spec；无既有正式Agent/MCP/A2A实现。本轮重新运行后端145 passed（1个既有Starlette弃用警告）。复用现有用户/内容权限/审核/授权/档案/OCR/审计/备份；Agent身份/Grant/Task/Message/Result/Activity/Budget为建议新增领域，不把Agent塞进users或复用档案授权；私人档案首期对Agent API无路由/无Grant类型。
- **交付**：11份平台文档 + `contracts/README.md`、`CHANGELOG.md`、`openapi/echo-api-v1-draft.yaml`（OpenAPI3.1自包含，35操作=5现有锚点+30建议）、9份Draft2020-12 JSON Schema、4虚构示例、4份设计文档、`scripts/validate_contracts.py`（不用业务模块/不连DB）。离线解析与Schema验证通过，但**proposed API/0013迁移均未实现**。统一契约状态、跨域边界、2027路线详见[统一接口契约](platform/E0-01-统一接口契约.md)、[双工作区交接摘要](platform/E0-01-双工作区交接摘要.md)。
- **下一轮首选**：E1-01 Agent身份/能力＋未来0013迁移（Owner批准后，独立分支/SQLite隔离测试）；随后E1-02 Grants、E1-03 Tasks/Messages/Results/Activity/Budget、E1-04独立外部客户端、E1-05两外部Agent互操作（Bot关闭仍成功）。B1-01人工策展→B1-02偏好→B1-03北秋来信并行但不阻塞E1；W1等待W0-01输出。未决事项详见授权边界/路线；不要自动合并本PR或自行开始生产/微信/真库/真实模型。

最后更新：2026-12-20 · **R4.1B-2A 正式Alpha候选环境部署与迁移放行准备（独立分支 `feature/r4.1b-2a-candidate-readiness` 基于已合并PR#35）：PR#35已复核并无变化合并为 `a86177c1…`（head4a7保留）；建立独立旁路版本化候选 `0.4.0-r4.1b2a-a86177c`（最新0012）与全新空库，实际启动仅127.0.0.1:18775/18776、健康、未注册/未迁移后停止；当前稳定Alpha0011原样运行可回退；新增候选迁移计划工具（身份/目标/来源白名单/程序指纹/管理员ID绑定、计划哈希确认、重复拒绝，仅真实preflight blocked待owner注册、全虚构候选流程通过）；旧演示A实际危险入口已可逆禁用（Demo-1/2/5中文拒绝stub+manage_demo守卫，原字节备份/DB哈希未变/B仍运行）；本轮未正式迁移。全后端145、前端78、新PR未合并。详见 docs/R4.1B-2A-* 与下节。**

## R4.1B-2A. 最新交接：正式候选0012旁路部署、放行准备与旧演示A保护（2026-12-20）

- **PR#35安全合并**：重新核对OPEN head4a7/base4e71/22files/+2569−11/22CI SUCCESS/CLEAN未变；0012不改旧0006/不自动修复旧错时，legacy submitted_at=NULL/created_by=NULL/管理员仅imported_by；UI不显示已提交，原rehearsal保护未减。按正常merge commit得 `a86177c1f5599fc456ab617740b1277431a49a03`，树1f830eac=已审head树；源分支保留，未强推。新独立worktree `alpha-r41b-2a`/分支 `feature/r4.1b-2a-candidate-readiness`，后续建独立PR不自动合并。
- **候选部署**：稳定Applications/Echo与Runtime/Alpha未覆盖；新增 `Applications/Echo/releases/0.4.0-r4.1b2a-a86177c`（本地已审树，独立venv副本+构建前端API18775+新版alpha_control+发布metadata/VERSION）。新增 `Runtime/AlphaCandidate` 独立config/DB/档案/log/run/candidate-identity（formal_candidate，独立随机cookie命名空间/cloud keys空/无旧会话/模型Ollama existing只有qwen3-vl）。全新空库 alembic head=0012，integrityok，业务all0（discovery_settings初始化1）；实际start smoke health ok服务新名/version/0012、网页200、仅127.0.0.1:18775/18776监听、A stable仍0011/18765/66、Ollama模型存在；已stop，state不存在、候选port closed、users0/pages0/OCR0（f36c...hash after smoke）。新增Shortcuts startup/stop/check candidate三bat，原6 stable bat未改。所有者需本人双击 `启动正式候选Alpha.bat`、打开 http://127.0.0.1:18776/register 注册唯一管理员（不告诉AI密码），停候选后告知继续；未由DS注册/读取密码。
- **基线/备份**：Legacy Original_0004/DemoA_0009 DB+全部图片与manifest仍一致（35/32 files，missing/bad0）；活源SHA与manifest before/after一致、全部逻辑表/schema与备份一致(0 diff)，仅SQLite backup副本schema_cookie头差异预期；无备份后新数据。Alpha两份旧Alpha备份manifest匹配，当前live仍0011空白；新BeforeUpgrade在线baseline（634880/SHA9f7236…，源前后c0b5519…不变）+config/state/version/shortcut hashes/local evidence已存。新目录命名不覆盖旧备份。旧A/B DB哈希在保护前后未变。
- **候选迁移工具（新PR）**：`candidate_migration.py` service/CLI preflight/plan/apply/verify。formal_candidate identity+allowed target exact+formalRuntime禁止/无reparse/stopped/唯一admin/onlyinit tables；plan core绑定源DB/manifest/allowlist SHA+候选release commit/tree/program fingerprint/ops fingerprint+target DB SHA/admin_id，plan_id=core SHA；apply需精确confirmation且freshcore完全一致、state absent；单事务/staging/失败rollback、completed verify；重复/任何变化拒绝。原rehearsal工具未弱化。真实preflight exit3 blocked唯一 `owner_admin_not_registered`（target admin0，schema0012，blank；10页/32图10/10/12/10文本/排除计数读取均通过；未生成真实plan/未apply）。**全虚构候选4 tests passed**：注册前后门槛、计划绑定/篡改/错confirm/DB header变化拒绝、正确apply后文本/时间/来源/无伪造/admin/private、匿名API401/403、重复拒绝、程序指纹变化/允许目录错拒绝、backup恢复全表行摘要/图一致；全backend145 passed、frontend78 passed+build、ruff new passed。真实本地路径/manifest/admin ID（注册后才有）只本地私有，不Git。
- **旧演示A实际保护**：原4文件备份/原SHA保存在BeforeUpgrade私有manifest；3危险bat（Demo-1/2/5）原件改名 `.disabled-r41b2a-original`，原位GBK/CRLF中文拒绝stub(exit3)实际cmd验证无乱码/no cmd error；旧worktree manage_demo.py加guard（create/reset/_start入口早拒）+stdlib r41b2a_protection.py+lock json。旧A/B DB原哈希未变，A8101/5181 closed、B8102/5182仍200；DB application_id/user_version0无metadata→guards拒绝reset/create/startA，startB允许。完全虚构副本apply→verify→restore字节恢复通过；恢复须私有脚本 `-Confirmed`，未正式撤销。无真实旧reset执行。
- **交付/下一步**：五份 docs/R4.1B-2A-*（候选环境部署、正式管理员注册教程、正式迁移放行清单、正式切换与回退方案、旧演示环境保护记录）+本 HANDOFF。**本轮停止在真实数据写入前**：候选仍空白/停，正式Alpha仍0011，未注册正式admin，未真实迁移/切换；下一放行需所有者亲自注册管理员并停候选→助手重新preflight/生成真实计划含admin/DB hash→所有者确认plan_id/来源/版本等→才可另行确认apply；之后正式切换仍需额外确认。新ops PR不自动合并。

## R4.1B-1. 最新交接：选择性迁移工具、历史时间语义与隔离演练（2026-12-20）

- **Git/范围**：PR #34（R4.1A 脱敏文档）已复核 head `45030837…`、8文件/+249−5、22 CI SUCCESS、CLEAN后合并为 main `4e71a4e6d527ea16900e0ae0892bcf2856cfe850`，源分支保留。新独立 worktree `alpha-r41b-selective` / 分支 `feature/legacy-selective-migration` 基于最新main，文档提交后建独立PR，**不自动合并**。新业务只涉及时间语义/0012/选择性工具/API-UI历史导入字段与测试；仍无真实正文/图片/ID/凭据/本地私人路径进入Git/日志。
- **时间缺陷方案/边界**：选择方案C安全绕过。已发布0006未改；新增 `0012_archive_legacy_provenance`（新head/模型/schema常量/alpha_control期望同步0012）给 `archive_sources`、`archive_proofread_revisions` 增加 record_origin=native/legacy_import、legacy source/status/operator_ref/raw time、imported_at/by等字段与约束。legacy记录可 status=submitted而submitted_at=NULL，created_by=NULL，created_at=旧记录时间，imported_by=新管理员仅执行迁移。严格 `legacy_time.py` 接收datetime及ISO字符串（日期+时分秒、可选微秒/Z/±offset；naive按应用SQLite UTC存储约定附着UTC并保留原始raw）：缺失/非法抛错绝不回退now；旧raw `legacy_recorded_at_raw` 原样。API/校对历史新增legacy来源显示“历史导入（旧系统完成）/旧系统记录时间/未经本系统重新提交”，不显示新“已提交于”。**原0004整库升级的0006时间缺陷仍在，0012不自动修复旧回填/不覆盖native新版本；不能宣称全局修复。**
- **选择性工具/守卫（仅rehearsal）**：`legacy_selective_migration.py` 服务+CLI：init-root/inspect/plan/dry-run/migrate-rehearsal/verify/report。目标必须带根标记、在标记根内、schema0012、全新空库且仅1个正式注册的新管理员；拒绝Runtime/Alpha、重解析点link/junction、相对/contains/同源绕过。源仅0004独立只读备份副本（SHA必须匹配私有allowlist，mode=ro/query_only/前后SHA）。私有allowlist含明确10个page UUID、32file UUID、10manual text UUID、source UUID和expected counts；不按文件名/数量猜。仅复制1来源记录（旧4外部路径置NULL）、10页原字段、32附件（10/10/12）、10旧manual text，并生10 legacy revision；绝不复旧虚构/OCR/失败/旧账号/密码哈希/会话/密钥/演示13账号/旧全局origins echo auth/审核等。写前全检→staging复制附件→单事务DB→移动附件→completed→verify；异常rollback/标记failed；重复/完成/非空无state拒绝，不原位续写，只能全新目录重建；不存在生产写入模式。
- **真实隔离演练结果（仅本地受限目录；输出仅统计）**：R4.1A备份独立只读副本→全新0012目标→正式FastAPI/register创建唯一新随机虚构admin→CLI plan/dry-run/migrate/verify/report。目标：pages10/source1/files32（original10/page10/region12）/archive_text_versions10/archive_proofread_revisions10 legacy；image_hash_matches32、missing0/orphan0、text exact10、created_at10、raw10、submitted_at fabricated0、legacy source/olddone/operatorref10、new admin only1、旧账号会话0、OCR0/entries0/reviews0/auth0/links0/collections0/origins0/echoes0/failures0/invitations0、FK0、private/pending/missing/done保持。源DB SHA未变；迁移后目标备份700,416bytes/SHA `9e8634165325d7a8c1adba273244e2a75fa742ebdff7f84d5a5d53ca4b859564`、32文件，独立恢复目录全表行摘要一致/32图/sha/size一致/HTTP登录schema0012历史导入语义一致，原始时间与源逐页10/10。重复迁移exit1拒绝，计数不变。真实正文/PII未输出/未截图/未入Git。
- **测试/质量**：全后端 **141 passed**（新增时间/迁移选择性17项 + 现有迁移6项含模型metadata upgrade/down）；前端 **78 passed（22 files）**、生产build成功；Ruff check/format（新增/修改）通过。新增测试覆盖字符串/datetime/微秒/带offset/Z/naive UTC、缺失和非法、重复执行、无state非空目标、已有native新版本不覆盖legacy、非法时间零写。私有allowlist/mapping/完整证据只存在 `<Alpha根目录>/Evaluation/R4.1B-1/`（allowlist SHA f66bf5ec…；Git不引用实际路径/ID）。
- **正式边界/待所有者确认**：正式Alpha仍空白0011、未改Alpha DB/运行代码/账号、未正式迁移；本轮仅R4.1B-1本地演练及新分支。旧演示A已停但旧 `Demo-2/5` 入口仍未改（改主分支不会保护旧worktree）；本轮未改旧入口/未删A DB/资料，仅设计通用fail-closed守卫（DB环境标识+数据来源/白名单+路径检查，不能靠目录名/确认框）和可逆改名+只读拒绝占位方案，**待所有者确认启用**。下一步需所有者确认权威来源/白名单/账号映射（推荐A：opaque legacy operator ref，新管理员只imported_by）/切换回退窗口/旧演示A保护；不可直接正式迁移。
- **文档交付**：[R4.1B-1 选择性迁移工具](R4.1B-1-选择性迁移工具.md)、[R4.1B-1 历史时间语义修复](R4.1B-1-历史时间语义修复.md)、[R4.1B-1 隔离演练验收](R4.1B-1-隔离演练验收.md)、[R4.1B-1 迁移数据白名单](R4.1B-1-迁移数据白名单.md)、[R4.1B-1 账号映射方案](R4.1B-1-账号映射方案.md)、[R4.1B-1 正式迁移执行计划](R4.1B-1-正式迁移执行计划.md)，另附 [R4.1B-1 演示环境保护方案](R4.1B-1-演示环境保护方案.md)。历史R4.1A五文档与原始备份不变；正式迁移未完成不等于已可正式执行。

## R4.1A. 最新交接：历史数据保护、恢复、双库差异与隔离迁移（2026-12-20）

- **PR #33**：复核 head仍 `343acb53ef4127fcc01d03e193e639dcfbb6a924`、仅预期10 md+1 py（+1082/−4）、无硬编码凭据/真实数据/新业务；三处unlink仅自身临时探针/Alpha状态文件；启动停止只自己的状态+命令行验证进程树，备份不覆盖并验文件。22 CI SUCCESS。按授权合并为 `14d31179…`（父35eb3b9+343acb53），源分支保留；合并后main脚本blob与D盘实际部署完全相同。
- **本地保护备份（不在Git）**：`<Alpha根目录>/Backups/Legacy/Original_0004/<timestamp>/`、`DemoA_0009/<timestamp>/`、`MigrationRehearsal/<timestamp>/`；ACL限当前用户/SYSTEM/Administrators。SQLite在线backup API（源journal_mode=delete，无WAL伴随文件）＋按archive_files复制全部受保护图片并校验size/SHA。**Original0004**：20表，421888 bytes，sha `a0b22571…`，35图片(original11/page11/region13)；**DemoA0009**：30表，634880 bytes，sha `d22c9647…`，32图片(10/10/12)。两边 integrity=ok、FK违规0、缺0/孤立0/size错0/SHA错0；源SHA前后未变；独立复制恢复均表计数一致、全部图片匹配。外部引用只记录未访问：原主库2条来源×4字段、演示A1条×4；应用内部图片无缺失依赖，外部原件未备份。
- **双库差异（只备份副本，脱敏标签P01–P10）**：共同10页/原主库多1旧虚构页；同manifest SHA/10新增。10页 original/page/region SHA/size/count/order一致（32文件；region总计12），storage_key同、文件UUID全不同。page metadata除content_fingerprint(10页差)、proofread_status(原done10 vs A missing10)、upstream_auth_label(原非空同标签10 vs A null10)外均10页相同（含历史日期四字段、visibility private、review pending、archive authorization missing、上游OCR/人工/授权状态pending）。旧0004无archive_proofread_revisions/entries/auth/reviews/origin_links表（该版本不支持）；0009这些表存在且均0；0004`archive_text_versions`=12(manual10真实+1旧虚构、ocr_raw1旧虚构)；共同10页只有manual10无ocr_raw；0009 text_versions0。0009另有1容器/10归页、13用户(1admin+12demo)；0004为1admin。旧全局origins/echoes 0004=6/3、0009=1/0、authorizations5 granted/1 granted均无revoked_at；无页面关联不能算10页关系。**原主库0004有人工劳动，演示A没有；不能自动决定权威副本。**
- **隔离迁移演练**：目标均打印脱敏标签 `REHEARSAL-…`，guard通过只在MigrationRehearsal副本；用最新main14d Alembic。0009→0011实际两步通过：30→31表，旧29业务表共同列精确不变，10页/32图片/origins1/echoes0不变，OCR runs0、proofread revisions0，integrity ok/FK0。0004→0011实际跑0004→0005→0006→0007→0008→0009→0010→0011：20→31表，旧19业务表共同列精确不变；页11→11、35图片树摘要一致、旧origins6/echoes3不变、旧状态private/pending/missing仍然；OCR runs0、structured/source_ocr列存在且旧记录NULL；0006回填11条submitted v1（含10真实+1虚构），正文逐条相等11/11、操作者11/11、status/version正确，**但created_at/submitted_at各只有1个值且都=迁移运行时刻，与旧manual_proofread.created_at不对应0/11（差约52–53h）**。旧表archive_text_versions.created_at仍保留原值；原因：0006以sa.text读SQLite date为str后回退now。**结论：0004技术升级执行成功但时间语义验收未通过；不能直接正式迁移。** 详见 [R4.1A-隔离迁移演练](R4.1A-隔离迁移演练.md)。
- **演示A防误用**：确认无Established连接、最后会话/登录/审计约13h前；用演示自身`_stop_one('a')`只停A并移state.a，B仍8102/5182健康。写本地警告标记A目录及Runtime/Demo；未改DB/程序。`Demo-5 reset`会删重建both/a，高风险禁止；`Demo-2/start-a`可重启A；`Demo-4`会停both；`Demo-1`按已有summary不覆盖但不应运行；纯虚构B可继续，长期干净演示另新建。详见 [R4.1A-演示环境数据隔离说明](R4.1A-演示环境数据隔离说明.md)。
- **交付/建议**：五份 R4.1A 文档（保护报告、差异、演练、正式方案建议、演示隔离）+ 本 HANDOFF/ROADMAP；更新README状态。本地私人报告及标签映射仅在D盘Legacy，不入Git。正式候选推荐**原主库0004（需所有者确认，非自动决定）**，因只有它有人工文本；不建议直接重导manifest（demoA同manifest重导0人工版本，且新UUID/版本关系不继）；优先方案C选择性迁移10页及必要关联到干净0011（排除旧虚构页/旧全局无关记录/演示账号；账号映射另需所有者决策）；若接受旧杂物且修复时间缺陷，B可备选。**下一步不可直接正式迁移**：需所有者选源/范围、修复或绕开0006时间回填缺陷并重演通过、审阅隔离清单、保留备份和回退。正式Alpha仍空白0011，未导入真实数据、未OCR/云。

## R4.1. 历史交接：本地 Alpha 统一工作环境与独立验收（2026-12-20；PR #33 后已合并为 main 14d31179）

- **Git**：按所有者条件确认 PR #31 仍是已审 head `00842554…`、4 文档/+377−1/22 CI SUCCESS 后合并（`b3b7d725…`）；PR #32 实际 base 原为 PR #31 分支，PR #31 合并后通过 GitHub REST 重定 main，重新确认仅4个 R4-OCR-1D 文档（+198−2）、22 CI SUCCESS 后合并（`35eb3b96…`）。未删除/强推分支，未覆盖未知修改。PR #31/#32 均仅文档；最新 main 35eb3b9。
- **环境盘点（只读）**：`author-persona-paper` 原库 **0004**，11 页=真实10页（木一1…木一10）＋1旧虚构，内部35图片文件约75.29MB，12 text versions/6 origins/3 echoes；有21个既有未提交状态项，三份备份仅0001且无档案。**重要：`alpha-demo-experience` 模式 A 的 DB 实际为同 manifest 复制的真实10页（0009，32图片），不可当纯虚构/不可 reset；模式 B 是24页WJDS全虚构。** 运行中旧服务：8000临时旧验收、8101/8102+5181/5182演示、8121/5191+Edge9229、8131/5201+Edge9231、8141/5211+Edge9241均未动。旧 venv/node_modules 多为 junction，不能删共享目标。真实主库/demoA副本目前无完整备份。详见 [R4.1-本地环境盘点](R4.1-本地环境盘点.md)。
- **统一环境**：`<Alpha根目录>/Applications/Echo` 由 Git archive main 35eb3b9（tree4827ec6）提取，独立 venv，Vite 生产构建（VITE_API_BASE_URL=18765）复制 dist；`Runtime/Alpha` 独立配置/空白 SQLite0011/空 archive_files/日志/运行状态/备份。未复制任何旧账号/API Key，无预置账号；首用户由所有者在 UI 手动注册。OCR config为 external=false/mock=false/Ollama=true/11434/qwen3-vl:4b-instruct-q4_K_M/8192/4096/300。Alpha 用18765/18766（8765已被非本轮进程占用；启动器冲突保护未杀它）。`alpha_control.py` 六个入口位于 Shortcuts，start/stop/check/backup/open-data/logs 均已实际调用；重启需先stop；只停记录的Alpha树，未停Ollama或旧服务。详见 [R4.1-统一Alpha环境部署](R4.1-统一Alpha环境部署.md)、[Windows日常使用手册](R4.1-Windows日常使用手册.md)。
- **独立数据库迁移/恢复复验**：从明确全虚构的 demo B 复制为 0009 隔离库（24页/25修订/27条目/30来源/25原声/40回声/26授权）→0011，全旧表共同列一致；写2个虚构OCR runs（含结构化JSON）、draft v2/submitted v3/draft v4，v4/source run2、v3/source run1；对缺失授权虚构条目授权全8项再撤回，最终granted3/partial23/revoked2。备份1,155,072 bytes（sha `022d2699…`）＋56图片文件/80引用行，无模型文件；恢复独立目录后31表全行哈希一致。独立18785真实Uvicorn+HTTP：health0011、历史2、draft4/official3、结构化/raw一致、源关联正确、图片200且匿名401、撤回未重开、胶囊5/0等。空库→0011也通过。详见 [R4.1-数据库迁移及恢复复验](R4.1-数据库迁移及恢复复验.md)。
- **独立浏览器20步验收（全虚构）**：路径含中文/空格的新 Runtime，空白0011；新随机管理员、新App名/端口。真实 Edge159：从停止状态经.bat启动→登录/注册→导入1页→OCR（provider Ollama，其它未配置；181字符）→人工改200→保存draft v1→识别历史1→提交正式v2（非机器初稿）→创建漂流本/条目R41-ACCEPT-001→审核页/条目各通过→授权8项→生成私有待审核原声草稿→退出→.bat停止（18765/66释放、旧服务仍活）→.bat重启→真实重新登录→原数据/页面/草稿/正式/审核授权/原声仍在→在线备份638,976 bytes＋2文件图片+manifest→恢复到独立restore_check目录/18795独立HTTP，登录、OCR history1/官方v2/保护图片/授权/private原声/全表一致。只结束验收 Edge 与验收专用停服务；正式 Alpha 空白库仍0用户/0页，经正式 `启动回声机制.bat` 重新启动并打开默认浏览器（http://127.0.0.1:18766/），当前运行。详见 [R4.1-本地环境盘点](R4.1-本地环境盘点.md) 与本地 Evaluation证据。
- **真实10页准备**：只读元数据确认原库0004（真实10页+1旧虚构、人工修订/原声等），demoA为同manifest副本0009且未校对。未复制实际图片、未输出正文/OCR、未修改/升级真实库。**真实迁移必须等所有者另行授权**：决定权威副本（建议原主库）、完整备份DB+35图片、在隔离副本演练 **0004→0011**（本轮未做，是硬门禁）、验收页UUID/编号/图片哈希/历史/授权/私有不丢。现在可做准备但不能直接执行。详见 [R4.1-真实资料迁移准备](R4.1-真实资料迁移准备.md)；升级/回退流程见 [R4.1-版本升级与回退](R4.1-版本升级与回退.md)，旧环境仅建议不清理见 [R4.1-旧环境整理建议](R4.1-旧环境整理建议.md)。
- **仍未验证/注意**：未模拟 Windows 重启（只测应用停止→重启、登录、数据持久化）；未对真实0004库做迁移演练；新 Alpha 没有 RapidOCR `.ocr-venv`（UI会显示未配置，Ollama可用）；本轮本地运维脚本/文档 PR 未自动合并。正式 Alpha 是空白，未写入任何真实资料。

## R4-OCR-1D. 历史交接：OCR辅助整理小批量试运行准备与实机复核（2026-12-20；PR #32 已合并）

- **PR #31 审计**：实际 head `00842554e750f34db20f512d9fa1c7b920855ed0`，base main `b7f0e9a…`；4个文件仅 `docs/HANDOFF.md` +15/−1 与三份 R4-OCR-1C docs（+164/+136/+62）；22项 CI全SUCCESS，OPEN/MERGEABLE/CLEAN。全文/补丁无原始手写图片/裁剪图/数据库/原始API响应/API Key/密码/Token/真实私人正文/本机绝对路径/测试账号；报告只引用完全虚构样本的 OCR 文本和尺寸/hash，不附图片或 raw API JSON。**适合合并；本轮没有实际合并/删除分支/强推**，等所有者确认。
- **文档交付**：`docs/R4-OCR-1D-人工校对试运行记录模板.md`（13个必需字段空表+CSV表头+本地记录规则+仅虚构示例行）、`docs/R4-OCR-1D-当前使用边界.md`（初稿定位、不可自动成人工/公开/审核/作者日期、保护证据、1D实机验收、风险/操作要求）、`docs/R4-OCR-1D-真实资料小批量操作说明.md`（前置授权/备份/环境/外部关闭/Ollama确认、1–3页逐页流程、停手条件、禁止事项；仅说明未执行真实资料）。本 HANDOFF。未改业务代码/UI文案/Schema/DB/真实档案。
- **实机验收（独立新库，只同一张虚构页）**：新 worktree `<alpha-ocr-1d>`/branch `feature/r4-ocr-1d-pilot-docs`（基于已审PR #31同树）；仅从 owner-provided `MOHE-HANDWRITING-001` 原图/标准建立新单页manifest，原图/标准hash与前一致；新空 SQLite migrate0011，新后端 `127.0.0.1:8141`、新前端 `http://127.0.0.1:5211`、独立Edge159 headless CDP9241；只有本地Ollama qwen3-vl:4b-instruct-q4_K_M，外部Qwen/GLM/Mock disabled；无云端、无新模型、无真实资料。测试帐号凭据仅在ignored runtime，不入Git/公开文档。
- **验收步骤结果**：真实Edge注册虚构管理员→预览1新增/0失败→确认导入1页→打开人工校对（初始无OCR、无人工版本、历史0）→选Ollama+处理后整页→点识别本页→第1次成功：06:18:28.791→06:18:37.844 UTC≈9.052s，181字符；自动预填editor=raw、dirty=false，页面仍显示未提供人工校对；DB该时点runs=1,revisions=0,text_versions=0,entries=0,reviews=0,authorizations=0，page proofread missing/review pending/auth missing/private，作者日期仅候选未确认。→operator对照原图/标准发现漏整条批注、划去普通当正文、署名误读、标点/末尾句号、图画描述并入正文等，手工将初稿修订为owner标准全文200字符（char-level edit distance84，含标点/空白）→点保存草稿：Revision v1 draft200字符，source_ocr_run_id=首run `81306110764e47c080a0326de69717bf`；status校对草稿，审核仍待审核、授权仍missing、private；entries/reviews/authorizations仍0。→点重新识别：第2次成功 06:19:04.940→06:19:08.746 UTC≈3.806s，raw_text181与第1次逐字相同；history=2；人工草稿仍200字符/正确修订内容未被覆盖，dirty=false；提示“已有或正在编辑的人工校对内容已保留”。→只重启本次8141后端（健康ok/schema0011），真实Edge重开：OCR原始区存在（181、标识ollama qwen）、人工修订文本200保留、历史按钮“查看识别历史（2）”、状态草稿/待审核/未授权/私有；DB最终runs=2均succeeded, revisions=1 draft, text_versions=0, entries=0, reviews=0, authorizations=0。**没有提交机器初稿、没有正式提交任何校对版本**；人工编辑是验收代理按标准完成，操作墙钟5.78s不具人类效率代表性。
- **保护核对**：源码/界面显示“对照左侧图片逐字校对。OCR 原文只读…不会自动成为公开原声。”、“只读原始记录·IMMUTABLE”“人工修改永远不会覆盖这里”、“已预填…预填不等于人工校对完成”、“作者/日期候选（未确认）”、“保存草稿…还没有替换当前正式文本”、“提交需确认”。指定的逐字提示“机器识别结果仅供校对参考，请逐字对照原图确认。”当前源码未逐字出现；按本轮已有保护只更文档/不做文案代码变更的要求，未改UI代码；建议后续统一文案。注意：前端不要求必须编辑才能点提交，人工必须实际校对、不得直接提交机器初稿；责任在操作流程/复核。
- **下一步**：技术链路与人工保护已复验，**可进入受控的 R4 人工校对试运行准备/1–3页小批试运行**；但**不是现在自动处理真实资料**。开始真实资料前必须由所有者明确授权范围，先备份并验证DB与图片、确认正式/试运行环境最新schema与回滚、外部Qwen/GLM关闭且Provider确认为本地Ollama；每批仅1–3页、每页人工逐字对照、尤其检查批注/划改/署名/日期/图画；校对完成后再审核授权、不得直接用OCR公开、保留原始扫描、异常立即停手。本轮未处理任何真实档案，未新增模型/DB结构。

## R4-OCR-1C. 历史交接：复杂手写页面分区识别对照实验（2026-12-20）

- **合并/范围**：PR #30 已合并，merge commit `b7f0e9a5472f0bfdc7711534fa6cefcae9f0f7d5`（PR #29 此前 c0a4d76）；从 main 建独立 worktree `<alpha-ocr-1c>` / 分支 `feature/r4-ocr-1c-zone-experiments`。本轮只新增三份报告/方案 + 本 HANDOFF，不改业务代码/提示词/Schema/DB结构、未自动合并。
- **边界/输入**：只使用前序 B.1 的原图（1280×1622 JPEG，SHA256 `012b198c…21dd74`）与原人工标准（896bytes，SHA256 `d192ced2…ca7b5`）。未读真实漂流本、木一9.jpg、原ocr_proof、其他私人目录。未云端、未下载模型；Ollama v0.40.25 + qwen3-vl:4b-instruct-q4_K_M，temperature0、ctx8192、predict4096，`ollama ps` 100%GPU；结果/裁剪/提示/Schema/原始响应/19个JSON全在ignored `data/ocr1c-zones`，图片/截图未进Git。原B.1测试库只读核对仍1页/3 OCR run/1草稿，未改；正式DB未连接写入。
- **坐标限制**：样本无独立坐标文件；由AI测试操作者目视原图+坐标网格显式定框，非模型/自动检测输出（`manual_regions.json`），**非所有者本人标注**，若要求所有者本人标注需复核。原图px坐标：B正文外框 `[70,210,1250,1310)` +人工遮白批注 `[1045,220,1278,375)`/图画 `[475,900,780,1180)`；C批注 `[1045,220,1278,375)`；D紧裁 `[635,345,820,425)`；补充D整行 `[260,350,1110,420)`；E图画 `[475,900,780,1180)`。
- **实验矩阵**：A整页生产基线；B0正文裁剪+原提示 / B1+指定正文提示；C0原提示 / C1指定批注提示 / C2批注结构澄清 / C3最小annotation Schema+聚焦提示 / C4原提示+最小Schema；D0紧裁原提示 / D1-D2紧裁划改提示原/扩展Schema / D3-D5整行原提示、划改提示原/扩展Schema / D6整行最小Schema聚焦提示(告知人工标注含划改) / D7紧裁同 / D8整行原提示+最小Schema；E0图画原提示 / E1图画指定提示。共19条件：19 succeeded/json_valid/validation_ok，failures0。
- **基线A**：同一原图/生产提示/生产Schema raw_text与B.1 Echo基线逐字相同；严格CER42.00%(ref200/hyp181,S5/D49/I30)，wall8.391s(本次首调重载2.565s)/GPU峰6874。B0=B1完全相同(150chars)；相对正文参考178chars严格CER19.10%(S6/D28/I0)，但相对整页原始34.83%不能等同公平；去空白/图画描述诊断5.93%→5.19%只小幅且“很旧”变“普通”、署名/标点仍错；正文提示无效果。
- **批注C**：C0原提示`【鱼是\n拖住】.` CER100%/kind body；C1指定提示`【这是\n批注】.` CER80%（内容4字对，但错误括号/换行/句点/kind body）；C2生产Schema+澄清→`[批注] [直是] [批注]` kind comment CER60%；C3聚焦最小Schema→root kind annotation, text`[批注] 一直是推经` CER50%；C4原提示+最小Schema→comment/`【直是推经】` CER90%。**无一次同时正确文字+前缀/标点+kind**。C3/C4顶层kind未用segments。
- **划改D**：紧裁D0/D1/D2=`页着落/页著译`，D2 has_strike=false；整行D3/D4/D5=`我把这段话写在一页普通的纸上。`（无~~，把普通当正文），D5 false；D6整行最小Schema聚焦提示=`我把这段话写在一页~~很~~很旧的纸上。` has_strike=true但错标“很”、漏“普通”，严格行CER14.29%(ref21/hyp20)；D7紧裁`页着落` true但无标记；D8原提示+最小Schema=`…普通的纸上。` true但无~~。**无可靠划改成功**。
- **图画E**：E0原提示：kind image、page_type text、55字过度描述，相对8字参考CER625%（S3/I47）；E1指定图画提示：kind image、page_type image、`[图：一个房子]`严格CER0%。**裁剪+简短提示明确成功且归因分离（同Schema只换提示）**。
- **归因**：裁剪去除上下文污染/使E kind可行；提示在E可分离改善、C部分改善、B无变化、D无解决；扩展/最小Schema可强制字段但不能保证内容，C3/C4结构对内容错，D6错标、D7/D8字段与文本矛盾。不是非法JSON问题（19/19合法）；不能把字段通过当识别成功。
- **时间/显存**：所有19任务本地GPU，peak范围6862–6908MiB，**全局采样峰6908(C3)**，free min992(C3)，RAM max20590.9MB；A后其余热请求0.828–4.781s（短小批注/最小Schema约0.8–2.2s、B约3.5–4.8s、E约1.7–3.5s，含prompt cache影响不能直接排名）。各任务原始GPU samples、prompt/eval token、load_duration均在结果JSON。**人工校对真实计时未测**（manual_correction_seconds=null；编辑距离仅代理，不作为人工时间）。
- **下一步**：**不接入正式识别流程**；不给所有页自动裁剪、不做批量任务、不迁移DB、不换模型、不下载8B、不云端、不改正式提示/Schema。仅值得继续离线小样实验：E图画分类最先验证；补充更多完全虚构手写页+所有者确认坐标；C/D需更强预/后处理与跨字段一致性；所有输出保留人工校对为必需。详见三份文档：[R4-OCR-1C分区识别对照报告](R4-OCR-1C分区识别对照报告.md)、[R4-OCR-1C提示词实验记录](R4-OCR-1C提示词实验记录.md)、[R4-OCR-1C下一步方案](R4-OCR-1C下一步方案.md)。文档改动位于分支 `feature/r4-ocr-1c-zone-experiments`，待审阅，不自动合并。

## R4-OCR-1B.1. 最新交接：真人手写虚构样本验收（2026-12-20）

- **代码/范围**：前序 PR #27、#28 已合并，PR #29（仅文档）已合并为 main `c0a4d76c1d193655ca903a0ff0a997502910fc70`。新 worktree `<alpha-ocr-1b1>` / 分支 `feature/r4-ocr-1b1-handwriting` 从 main 新建；本次仅新增验收报告与文档更新，无业务代码改动、无新修复 PR、未自动合并。旧真实10页、旧R3、原墨河程序未动。
- **仅授权输入**：所有者指定目录/图片/标准路径均实际存在。只读取 `MOHE-HANDWRITING-001.jpg`（JPEG/RGB/1280×1622，205,082 bytes，SHA256 `012b198c702a03a198f28aa8c4525d3e83462ef5cfe35504ca6c2dd6ed21dd74`，无EXIF）和 `MOHE-HANDWRITING-001.json`（896 bytes，SHA256 `d192ced2bea792472a80963f345a02aa6ff73002a6bd490bf0853f72686ca7b5`）；未列出/读取任何其他私人目录、真实扫描、木一9.jpg、原 ocr_proof。原始图片/参考未改；副本在 ignored 测试data，公开Git不含手写图、原图截图或账号凭据。
- **独立环境**：新空 SQLite 迁移至0011；新后端 `127.0.0.1:8131`、新前端 `http://127.0.0.1:5201`、独立Edge159 headless CDP9231；Ollama v0.40.25 + `qwen3-vl:4b-instruct-q4_K_M` 100%GPU ctx8192；外部/Mock关闭、无云端调用。只重启本次8131后端，重启后测试页仍有效。旧测试环境在5191/8121；**B.1结果只在5201/8131独立单页库**。测试账号凭据只在ignored runtime，不入Git/公开文档。
- **三轮真实推理**：全 `provider=ollama,status=succeeded,prompt=mohe_handwriting_zh_v1,done_reason=stop`、合法严格JSON。v1首次(卸载后重载)墙钟**9.099s**/load3.017/prompt3454/eval252，GPU采样峰6746MiB、空闲最低1154、util max100%、RAM峰17846.1MB；v2热**4.023s**峰6773MiB/free min1127/util max98%/RAM峰17856.5；v3（保存草稿后重识别）**3.739s**。三轮 raw_text/structured_result 逐字完全相同。总显存8151MiB；`ollama ps` 4.4GB 100% GPU，`/api/ps size_vram==size==4,351,915,458`，无CPU回退/OOM。
- **真实手写质量**：对用户标准严格 `eval_ocr.py` CER **42.00%**：ref200/hyp181, S5,D49,I30, edit84; 0失败；newline17→15、blank6→6、paragraph6→6但newline_count_preserved=false；标记▢/⟦⟧/~~实际0/0/0。辅助诊断（非成绩）：去全部空白 S4/D19/I28 CER33.33%；仅正文去空白/开放式图描述 S4/D1/I3 CER5.93%。标准含25个尾随空格、独立批注和开放式图描述，严格CER包含这些；不得把5.93%当验收成绩或宣传准确率。
- **实际偏差**：v1-v3输出同1个body段、page_type=text（标准mixed、3段body/annotation/image）。漏掉整条`[批注] 这是批注。`；图中划去的“普通”却输出为普通正文（未~~标记，标准不收入）；署名标准“墨河测试员”→输出“墨河计划成员”；标点改动（纸上，→。；看到这里，→删逗号；想说：→，）；标准英文后单独`。`未输出；图画被写成较长`[图：简笔画小房子，有门和窗，地基用三条短线表示]`并入正文、非独立image且与标准`[图：一个房子]`不同。模型author_guess="墨河计划成员"/date_guess="2026年12月20日"/date_raw.../date_precision=day/confidence=medium/uncertain_chars=0；仅候选不入已审核元数据。模型自评不是准确率。标准kind="annotation"不在当前Schema枚举(comment等)，故仅按text评估，不算kind准确率。
- **工作台/持久化**：真实Edge预览导入仅1页(新增1,失败0)→工作台初始无OCR/无人工版本→选Ollama+处理后整页→识别→自动预填(181chars=OCR原文,无Revision)→用人工标准三段`\n\n`连接(200chars)填入编辑器保存草稿v1→DB草稿200字符与标准逐字一致，source_ocr_run_id关联v2 `bfbffa0348ec4557b5d9f88f7142a912`；v3重识别后OCR原文更新但人工草稿仍标准稿(保留)，历史3→仅重启8131→真实Edge重开仍见OCR原文181/人工草稿200/历史3/校对草稿；DB pages=1,runs=3,revisions=1,text_versions=0。验收截图仅本地ignored runtime，未入Git。
- **判定**：技术链路通过；**质量未达可直接采用的高准确转录，需要人工校对，不能宣称真人手写识别准确**。不能把前序合成字体C CER4.26%或三页合成6.44%覆盖真实手写42%。建议后续再评估分区域(批注/划去/图画)与提示词/后处理；任何代码修改独立分支+回归、不自动合并。仅一张完全虚构真人手写单页，结果不能外推全部真人手写。完整报告 [R4-OCR-1B.1真人手写虚构样本验收](R4-OCR-1B.1真人手写虚构样本验收.md)。

## R4-OCR-1B. 最新交接：本地千问视觉模型正式部署与真实识别验证（2026-12-20）

- **合并/代码**：PR #27 `MERGED` merge `251657e`；PR #28 `MERGED` merge `a0d732709c874a8e1f5d0ed77ff1c01cc9886f4f`（head2397d2c，37 files/+2163/-45，22 CI pass）。在最新 main 上建独立 worktree `<alpha-ocr-1b>` / 分支 `feature/r4-ocr-1b-deploy`；本轮只加实测文档/证据，无业务代码改动，无新修复 PR。原主工作区未提交用户文件和旧R3/原墨河未动。
- **实际软件/模型**：官方 Ollama Windows stable **v0.40.25** 安装成功（官方 release `OllamaSetup.exe`, SHA256 606044…fad2489 与官方digest匹配，Authenticode Valid/Ollama Inc.，per-user silent，不需管理员）；服务实际 `127.0.0.1:11434` 仅回环。`ollama pull qwen3-vl:4b-instruct-q4_K_M` 成功：ID84f7ed8042fa，digest84f7ed8042fa7cdbd902f7dcb7d0370e032095047cc3244179f263b77b5bc318，精确3,337,225,651 bytes；`ollama show` qwen3vl/4.0B/Q4_K_M/context262144/vision/projector clip415.35M/Apache2.0/requires0.30.0。未下载2B/8B/其他模型，未改驱动/CUDA，未装LM Studio，未调用付费API。
- **独立环境**：新worktree `.env`(ignored) 设置 approved参数 `ECHO_OCR_OLLAMA_*`（timeout300/ctx8192/predict4096）、外部=false/mock=false、CORS5191、独立DB `data/ocr1b-test/echo-mechanism-test.db` + 独立archive_files。新DB从0迁移到 **0011**；真实10页DB/旧R3DB未升级未改。测试后端 **127.0.0.1:8121**（最新代码，重启后PID40996；原后端owner41632已停）、前端 **127.0.0.1:5191**、Edge159独立headless CDP9229、Ollama11434正在运行。旧R3 8000/8101/8102、5181/5182仍保持原进程/端口。原始主工作区 `.env` 未修改；R3 是启动器注入环境而无该.env。测试管理员 `ocr1b-admin@example.test` 密码在忽略的 `data/ocr1b-test/runtime/test-account.txt`，不入Git。
- **四层真实验证**：L1服务启动 passed；L2文本 `/api/chat` 真实回复“你好” (wall44.078s, load30.071s, prompt15/eval2 tokens)；L3真实图片→文字 A/B/C全 succeeds；L4真实Edge页面识别→Pydantic→测试DB→自动预填→人工改→保存→重识别→历史→重启后仍存在全通过（详见网页验收）。真实模型输出三页：A6segments/B7/C4，合法JSON/正确page_id/idx连续，无截断；`archive_ocr_runs=4`(A v1/v2+B+C),proofread revisions=1(A草稿v1 linked A v1),archive_text_versions=0,failures=0。
- **性能真实值**：`ollama ps` 4.4GB **100% GPU** ctx8192 llamacpp；`/api/ps` size_vram==size==4,351,915,458B。nvidia-smi每0.2s采样：首次文本采样峰6597MiB；A首次OCR（先stop后重新加载）wall37.305s/load3.336s/prompt29.360s/eval4.564s peak6803MiB/max util99%；A重识别4.596s peak6808；B6.985s peak6811/util100%；C4.797s peak6828/util100%。**全局采样峰6828MiB**，总8151MiB，最低空闲1072MiB；无OOM/无CPU回退/未调参数。基线GPU已用约1.57GB也含桌面/浏览器，数据是采样峰值非硬件积分。
- **质量实测**（scripts/eval_ocr.py）：A ref121/hyp125,S4,D0,I4,CER6.6116%；B ref158/hyp152,S1,D8,I2,CER6.9620%；C ref47/hyp49,S0,D0,I2,CER4.2553%；合计ref326,S5,D8,I8,CER**6.4417%**，失败0/3，换行完全保留1/3页；▢/⟦⟧/~~实际均0（样本没有模糊/涂改字样，该能力未测）。差异：A弯引号→直引号+模型拆段多换行；B繁体/英文/便签正确、™→TM、图画描述简略[图：太阳]→不是参考的一个黄色…、page_type返回text非mixed、date_raw提取2026-12-20为候选；C全部47字符正确仅拆段多2换行。模拟手写=华文行楷字体，**不是真实手写验收**。模型自评medium不等准确率。
- **网页20步验收**：真实Edge159通过真实表单注册首位测试管理员并自动登录→导入3虚构图(3新0失败)→打开A校对(初始无OCR)→查看引擎选Ollama/处理后整页→点击识别→真实结果→结构化/自评显示正确→原文自动预填工作副本→改“测试样本”→“校验样本”→保存草稿v1→重识别v2→人工草稿仍保留→查看历史两次→仅停/重启8121测试后端→重新打开仍见v2原文+人工校验样本+2次历史。截图：`docs/ui-review/r4-ocr-1b/{A-after-restart-history,B-complex-layout-result,C-simulated-handwriting-font-result}.png`。未正式“提交校对”正式版，保存的是草稿版本；没有用API代替浏览器操作，DB只做只读佐证。
- **墨河格式真实适配校验**：对4个真实成功run调用 exporter：A/B/C blocks_n=6/8/4等于merged_text非空行数，line_map_ok=True；all_blocks_no_bbox=True；segments_n=6/7/4；blank lines preserved in merged_text；真实B导出segments完整、meta.model_candidates含date_raw/date_precision/confidence_self_report medium，无meta.author/date，coordinate_status=model_returned_no_coordinates。
- **文档/下一步**：[本地部署实测报告](R4-OCR-1B本地部署实测报告.md)、[GPU性能实测](R4-OCR-1BGPU性能实测.md)、[识别质量实测](R4-OCR-1B识别质量实测.md)、[网页操作验收](R4-OCR-1B网页操作验收.md)、[本地模型使用手册](R4-OCR-本地模型使用手册.md)。**真实手写/连笔字/日文/韩文/密集长文/模糊/涂改/缺字/批注留言等仍未测；需所有者提供完全虚构真实手写页；不得将当前模拟手写字体成绩替代真人手写。** 未经另行确认不在真实10页上识别、不升级真实DB、不下载其他模型、不调用付费云、不公网部署。当前测试访问 http://127.0.0.1:5191 ，测试库3页/4 runs/1草稿。
- **部署后回归**：代码未改；相关后端 OCR 测试18 passed/6.60s，前端22 files/77 tests + build通过；完整PR#28 CI（22 checks）此前已pass。新增的只是本报告/截图/手册；文档提交与PR不自动合并。

## R4-补充. 历史交接：R4-OCR-1A 补充 · 本地视觉模型/千问结构化/墨河规范（2026-12-20；已合并 PR #28）

- **合并状态**：所有者明确要求“合并”后，已用 `gh pr merge 27 --merge` 合并 PR #27（head `079067a`，merge commit `251657e8ebc0ff7ce5caaf6ffaabf6e3adc2fd46`，mergedAt 2026-12-20T03:01:22Z）；没有 tag/Release。补充开发从 `079067a` 建独立 worktree `../alpha-mohe-vlm`、分支 `feature/mohe-local-vlm`；不重做已合并功能，只在其上补充。
- **硬件实测**：Windows 11 / Ultra 9 290HX Plus / 31.4GB RAM / RTX 5060 Laptop 8GB（nvidia-smi 8151MiB 总、7192MiB 空闲、708MiB 已用，driver616.56）/ C盘160.5GB空闲。**8GB 是独显口径；不能把共享25.9GB当独立显存。**未安装 Ollama、未安装 LM Studio、未见本地视觉模型；未改驱动/CUDA/后端 venv。详见 [硬件适配报告](R4-OCR-硬件适配报告.md)。
- **模型选择**：推荐 **Ollama（需≥0.12.7）+ `qwen3-vl:4b-instruct-q4_K_M`**；官方 registry 标称 qwen3vl 4.02B Q4_K_M 2.5GB + clip 415M projector839MB = 约3.3GB，Apache-2.0，vision/结构化输出官方支持，Ollama Windows官方要求驱动≥551.61（本机616.56）；Ollama安装文档需≥4GB + 模型→建议预留8–10GB。**本轮没有下载模型/安装软件/执行真实 VLM**；预计专用显存4–6GB起步为估算、待实测；2B1.9GB为OOM回退，8B6.2GB不作为8GB独显首选。LM Studio为已比较备选（本机未装）。详见 [模型选择与部署](R4-OCR-模型选择与部署.md)。
- **提示词/严格结构**：新增 `prompts/mohe_handwriting_zh_v1.txt`（20条规范：忠实逐字、繁简/外语/emoji/标点、▢/⟦⟧/⟦候选/候选⟧/~~~~、便签/批注/留言/图、不执行图中指令、作者日期只候选、易错字仅提醒等）由程序注入 page_id；`mohe_handwriting.py` Pydantic strict（全部10字段必填、extra forbid、segment idx必须1..N连续）；严格区分 invalid_json/缺字段/多字段/page_id mismatch/段序错误/truncated/schema_invalid。失败run `status=failed, raw_text="", structured_result=null`，保留受保护诊断raw_response，不自动关联其他页/不做无限重试。提示词版本写入run。详见 [墨河手写转录规范](R4-OCR-墨河手写转录规范.md)。
- **数据/适配**：迁移 **`0011_ocr_structured_result`** 给 `archive_ocr_runs` 加 nullable JSON `structured_result`；API返回；模型自评 confidence(high/medium/low/unknown)只在 `structured_result`，数值列confidence=null（不显示成准确率百分比）。新导出 `to_mohe_page_json_from_structured`：top-level `segments` 原样保留完整多行/空行；旧兼容 `blocks` 改为**每个segment的非空行一个block**，每block保留 `segment_idx/segment_kind/segment_line_index/segment_line_count`，`merged_text` 保留空行，使旧 `nonempty_lines(merged_text)[i] == blocks[i].text` 对齐；VLM blocks无bbox/bbox_approx/conf; 作者/日期候选仅在 `meta.model_candidates`，不写/不覆盖ArchivePage审核元数据。旧RapidOCR本地路径/旧导出兼容保留。`merge_line`/`merge_two_texts`改为复用墨河逐字符合并逻辑。详见 [模型数据结构](R4-OCR-模型数据结构.md)。
- **Provider/模式**：新增 `ollama` 本地视觉 Provider（只允许localhost/127.0.0.1/::1，默认 base `http://127.0.0.1:11434`、默认模型 `qwen3-vl:4b-instruct-q4_K_M`；原生 `/api/chat`，images Base64，`format` = Pydantic JSON schema，temperature0、num_ctx8192、num_predict4096；/api/tags探测模型存在；无服务/无模型→明确不可用；未真实调用）。`qwen` 默认改 **`qwen3-vl-plus`**（通用视觉+JSON Schema，官方结构化输出文档明确支持图像输入；不用需固定Prompt的邀测 `qwen-vl-ocr-2026-09-28`；`qwen3.5-ocr`仅可显式配置备选）；`glm`默认glm-4.6v复核；外部仍默认关闭/无Key/未调用/未计费，外部四闸门不变。D双模型自动仍未实现。详见 [架构](R4-OCR-识别引擎架构.md)（顶部补充说明）及模型选择文档。
- **质量评估**：新增 `backend/app/services/ocr/evaluation.py` + `scripts/eval_ocr.py`：标准字级 Levenshtein CER=S+D+I/reference_chars（按原字符含标点/换行）、S/D/I、换行/空行/段落分隔、▢/⟦⟧/~~ 标记实际数量、每页duration（从run时间）、可选telemetry峰值显存与人工校对秒数、失败/缺失页单独计数不伪装CER0；算术单测通过。**尚未有真实手写样本/真实本地VLM结果，所有真实模型CER/显存/耗时均未测；字体渲染假手写不算手写验收。**详见 [识别质量评估](R4-OCR-识别质量评估.md)。
- **验证**：后端最终 **124 passed / 105.06s**（原115 + 新9：5结构/Provider +3评估 +1 API structured result；本机Python3.11.3）；前端 **22 files / 77 passed**；`npm.cmd run build` 通过；ruff check/format通过；新增 .env.example/check脚本更新。Alembic 已实跑升级到0011→降级0010（structured_result列移除）→再升级成功，heads 仅 `0011_ocr_structured_result (head)`。环境检查脚本在本补充 worktree 显示 RapidOCR `.ocr-venv` 缺失（该未提交 venv 位于旧 worktree，不影响本次代码测试）且 Ollama CLI/本机服务未检测到；没有自动下载。真实本地视觉模型未安装、真实VLM识别未执行；未下载大型模型；未触碰真实10页/原始墨河文件；未重启旧R3演示服务。补充 PR 待创建（最终回复给编号），不自动合并。
- **新文档**：[硬件适配报告](R4-OCR-硬件适配报告.md)、[模型选择与部署](R4-OCR-模型选择与部署.md)、[墨河手写转录规范](R4-OCR-墨河手写转录规范.md)、[模型数据结构](R4-OCR-模型数据结构.md)、[识别质量评估](R4-OCR-识别质量评估.md)。旧 R4 文档顶部已注明补充更新与历史基线。
- **下一步**：所有者确认是否批准安装 Ollama/下载3.3GB `qwen3-vl:4b-instruct-q4_K_M`（或先提供完全虚构手写样本/确认云配置）；安装后运行真实VLM/准确率/显存评估，当前不宣称手写能力；需要云端时另行授权外部AI/费用，禁止默认外发。

## R4. 历史交接：R4-OCR-1A 首次单页自动识别引擎（2026-12-20，已合并 PR #27）

- **分支/边界**：`feature/mohe-ocr-engine` 独立开发分支（基于 R4-OCR-0A 文档分支 `docs/r4-ocr-integration-review`，它基于 main `0339167`）；未改墨河原程序/原始文件/真实 data，未在所有者真实10页上运行 OCR，未自动停止或重启正在使用的 R3 演示服务，未自动合并 PR/标签/Release。PR 见最终交付回复与 GitHub。
- **实现**：`backend/app/services/ocr/` 统一 Provider 架构（local/qwen/glm/mock；registry/service/normalization/merger/base/schemas；固定本地 worker；提示词 `handwriting_zh_v1`）；本地 **RapidOCR 3.10.1 + onnxruntime 1.32.0 CPU**，独立 `backend/.ocr-venv`（319MB，pip check 0；不入库），实际模型 `PP-OCRv6_det_small + PP-OCRv6_rec_small + cls`；Qwen 默认 `qwen3.5-ocr`、GLM 默认 `glm-4.6v` 的官方核对配置接口，**外部默认关闭、无Key、未真实调用**；Mock 仅测试默认禁用。
- **保存/权限**：新增迁移 `0010_archive_ocr_runs` 的追加式 `archive_ocr_runs`（首次/后续/失败/超时都保留；旧导入 OCR/人工校对/审核/授权/原声不被覆盖，无新磁盘目录，R2 全库备份自动包含并新增测试）。来源支持处理后整页（默认）/原始扫描/当前分区，绑定 archive_page_id + ArchiveFile UUID/SHA，不按文件名，同名不同漂流本不串页。外部调用四重闸门：外部总开关+Key配置、逐次确认、必须填写授权依据、既有授权最新有效且 external_ai 覆盖（有引用条目时要求所有条目；无条目则页级）。本地/admin-only。
- **界面/API**：`ArchiveProofreadView` 增加 Provider 选择、整页来源/分区选择、识别本页/重新识别本页、识别当前分区、查看识别结果、查看识别历史、载入人工校对编辑器（替换前确认）；无人工校对且无脏编辑时自动预填工作副本（不创建 Revision）；已有草稿/正式人工文本保留。`ArchivePageDetailView/BrowserView` 优先 `page.ocr_current`。API：`GET /admin/archive/ocr/providers`、`GET .../pages/{id}/ocr/runs`、`POST .../pages/{id}/ocr/recognize`、`GET .../ocr/runs/{run_id}/export/mohe`；工作台 GET/草稿/提交/恢复响应统一附 `ocr_runs`/`ocr_providers`，页面详情附 `ocr_current`；旧 `ocr_raw` 仍是导入原文通道。
- **实际真实验证（非 Mock）**：本机 Windows 11 中文/24逻辑核/31.4GB RAM/RTX5060 8GB（但CPU onnxruntime）；独立临时 SQLite 迁移0010 + 独立临时档案存储 + 完全虚构1280×520印刷中文图 5 个非空行→RapidOCR实际5 blocks、真实坐标/真实均值 confidence0.999、68字符与预期一致（标点正确）；**差异：故意放的空行被合并，未保留空行**；本地 worker 冷启动约2.1s。经 Echo API 真实识别 HTTP201→人工草稿/提交 official v2→重建应用重开仍见原 OCR run/人工 official 文本；旧 `ocr_raw` 仍空，未冒充导入原文。**仅印刷体，不等于手写验收**；下一 pending 由所有者提供完全虚构手写样本。
- **测试/构建**：后端最终 **115 passed / 92.10s**（原106 + 新9，1条框架 warning）；前端 **22 files / 77 passed**；`npm.cmd run build` 成功；`ruff check app tests ../scripts` 全过；新 `.bat` ASCII+CRLF；后端 `.venv` 与 OCR venv `pip check` 均通；Alembic 全新升级到0010、降级0009、再升级成功（含 proofread `source_ocr_run_id` 列回退）；R2备份恢复新表通过。最终全量/CI以 PR head 为准。
- **新文档**：[识别引擎架构](R4-OCR-识别引擎架构.md)、[Windows安装教程](R4-OCR-Windows安装教程.md)、[单页识别使用说明](R4-OCR-单页识别使用说明.md)、[识别结果数据规范](R4-OCR-识别结果数据规范.md)、[隐私与费用说明](R4-OCR-隐私与费用说明.md)、[单页识别验收报告](R4-OCR-单页识别验收报告.md)；以及 R4-OCR-0A 的四份盘点/方案文档。`.env.example`/`.gitignore`/setup+check脚本同步。
- **下一步/待所有者**：(1) 审阅是否合并本分支 PR；合并前看最终PR状态/CI，不自动合并；(2) 批准前不要用真实10页试识别；若批准，先R2备份、更新迁移、重启到新代码（旧R3服务不会热加载），再用页面按钮；(3) 提供完全虚构手写样本评估本地/外部质量；(4) 若要真实外部Qwen/GLM，需另行明确授权、后端配置Key/端点/模型、逐次确认与外部AI授权覆盖；“公开展示”或单个作者授权不够，本轮未产生付费调用。
- **已知限制（详见验收报告§6）**：手写未验收；外部未真实成功调用/未计费；无批量任务/自动重试/并发队列/模型路由/自动双模型全书/自动纠错；没做真实浏览器人工点击（真实本地API TestClient + Vue/jsdom单测 + build）；当前旧R3对话/演示服务/真实数据未动。既有目录解析旧发现/历史OCR补录未在本轮修改。

## 0. R1.1 历史交接（以下为旧阶段记录，非当前最新）
- **R1 文档已合并**：PR #23 已合并，main `5743440`；Alpha 业务候选/已合并代码 `e4ec2536d25c610ab2e76c5d50d72d93c4801e0b`（PR #22）。R1.1 修复尚未合并：分支从最新 origin/main 建立，代码+回归+验收文档待审阅 PR，不自动合并/标签/Release/部署。
- **已修复**：Alpha-L01 授权误导（档案 8 项标签现在按真实 permissions 计数/范围；原声 coarse 状态独立 `originAuthorizationCoarseLabel`，不再声称全部8项；关联卡新增当前档案公开闸门是否满足的提示，区分原声自身字段 vs 实际公开）；Alpha-L02 当前状态文档滞后（CURRENT_STATUS.md 权威入口；README/AGENTS/CHANGELOG/docs10/12/13/HANDOFF 更新；历史验收报告保留原日期/记录）；Alpha-L03 测试收集（根 `pytest.ini` 仅收后端；`scripts/run_tests.py` 独立环境统一入口，不删除预处理测试）。
- **新发现并已最小修复的阻断**：R11-B01：档案生成原声在编辑页保存可见范围时 PATCH 发送 `source_type=archive_import` 被旧 schema 拒绝（422）——所有者无法通过 UI 把生成原声改为 public。已允许既有 archive_import 保留且来源不可改写/不可伪造，编辑页正确显示锁定来源，原声详情来源标签修正。修复后步骤17浏览器重验通过；不新增权限/不改变公开闸门。
- **R1.1 最新测试**：后端 **106 passed / 86.62s**（从 backend 目录），根目录 pytest（pytest.ini 配置）**106 passed / 88.93s**；前端 **21 files / 75 passed / 2.95s**；预处理独立 **5 passed**；生产构建 **93 modules / 1.06s 通过**；统一入口 `scripts/run_tests.py` 四套件全部 PASS。比 R1：105→106、67→75、预处理5不变、build不变。
- **完整浏览器正向验证：25/25 步通过**（独立临时 SQLite/附件目录、4虚构账号、2页虚构manifest，Edge 159 CDP 界面点击/输入；未用 API 代走业务步骤）。25步包含：管理员登录→导入预览/确认→页分区/OCR→校对草稿→历史/恢复→同页多条目→跨页主条目→档案审核→部分授权→生成原声→原声审核/授权→公开→参与者读/回声→作者回复→时间胶囊→关系树→撤回→参与者404→重启后新浏览器登录检查。首次脚本在17命中R11-B01；修复重载后重做17并续跑18–25成功。截图19张在 `docs/ui-review/alpha-r11/`（12类关键页+重启/手机/补充）；手机390×844首页/档案工作台/原声预览，inner=scroll=390无横向溢出（仅抽样，不是全站移动端验收）。
- **R1.1 交付文档**：[Alpha-R1.1验收收尾报告](Alpha-R1.1验收收尾报告.md)、[Alpha-浏览器完整业务验证记录](Alpha-浏览器完整业务验证记录.md)、[Alpha-待决策业务规则](Alpha-待决策业务规则.md)、[Alpha-遗留问题清单](Alpha-遗留问题清单.md)。边界规则仅记录不改语义：重新授权满足条件自动恢复；缩小范围按最新 entry 授权 public_display 判断，其他位未逐出口强制；条目修改保留旧原声快照但条目回待审/闸门隐藏；跨页按 entry 整体授权、page 级不传播；时间胶囊到期不绕已撤回档案授权。
- **当前结论**：**可进入 R2（建议先审阅并合并 R1.1 PR）**；不是生产就绪，不直接处理真实资料/公网。L04–L12 等未实现/生产前条件仍有效；真实库仍 `0004_archive_import` 未触碰；R1.1 独立测试库只含虚构数据，服务当前运行于 `%TEMP%\EchoR11-20261219` 独立 worktree 数据库（非工作区/真实库）。
- **下一步**：所有者审阅 R1.1 PR；合并前不要使用修复分支代替 main 候选；后续 R2 范围由所有者决定，不新增数字书架/主动投递/AI推荐。
## 1. 三分钟摘要

- **仓库/位置**：`buttertoast929/author-personal-paper` 的 `echo-mechanism/` 子项目；外层 Author Persona Lab 未改。
  仓库未改名/改可见性/另建仓库。项目版本仍为 `v0.4.0`，未创建新 Release/标签。
- **已合并到 main**：
  - PR #2 `b0d8f7d`，PR #3（批处理 ASCII/CRLF）2026-12-18T00:29:38Z；
  - 阶段 2 PR #5：2026-12-18T01:11:29Z，merge `93ca29d`；
  - 阶段 3 PR #7：2026-12-18T02:00:12Z，merge `62ee2fe`；合并后 Echo CI run `50205774272`、tests `50205774169` success；
  - **阶段 4 PR #9**：mergedAt **2026-12-18T02:36:59Z**，merge **`a8da7fccc92c1161bdcc3d1db3e93bd18fd84ca5`**；合并后 Echo CI `50210797546`、tests `50210797549` success；
  - **OCR 归档快照补丁 PR #10**：mergedAt **2026-12-18T03:25:48Z**，merge **`0cabff4336fe7a2dbfe5cd7005575e2daef3600c`**；
    合并后 Echo CI push `50217088315`、tests push `50217088370` success。
  - **独立质量审计修复 PR #11**：mergedAt **2026-12-18T09:03:07Z**，merge **`cea104c82e9ea65fbc3dc28a799260314600cb8b`**（当前 main）；
    合并后 Echo CI `50262383142`、tests `50262383257` success；其最终 head `525098b` 的 22 项检查全部通过。不要再写 PR #11 待审阅。
- **P2-07 分页修复 PR #12 已合并**：mergedAt 2026-12-18T09:19:10Z，merge `ad850691`；合并后 main CI success。四个“我的内容”视图已读取全部页
  （`api/pagination.ts::fetchAllPages`，7 项前端回归）；当前分支不再以旧“PR #12 待审阅”为准。
- **Issue / Milestone**：阶段 4 Issue [#8](https://github.com/buttertoast929/author-personal-paper/issues/8)；
  Milestone #4 `Echo Mechanism v0.4.0`；旧 Issue #6/Milestone #3 保留。
- **当前版本/数据**：`v0.4.0`；迁移 `0004_archive_import`，19 张业务表；OpenAPI 35 paths / 43 ops。
- **交付**：[测试与修复报告](测试与修复报告.md)（逐项证据、修复内容、验证命令、实际结果、未解决项）；
  接管更新已写入报告顶部。上次全量测试：后端 **84**（本次全新 Python3.11 venv 实跑）、前端 **46**（13 files）、预处理 **5**（此前结果）。

## 2. 本轮（独立质量审计）做了什么

- 按用户 20 项检查实际执行测试/构建/脚本验证，并独立阅读前后端/脚本/CI/文档。未添加新产品功能，未删失败测试、未放宽权限。
- **已修复 3 个 P1**：
  1. 原声编辑页对默认私有/公开原声必 422（`member_identifiers: []` 发包与后端非 selected 校验冲突）→
     前端只在 selected 时发送；后端空名单宽容/清旧名单、非空仍仅 selected；回声同规则。组件+API 回归新增。
  2. 空库并发注册可产生多个 admin → `register_user` 使用 SQLite `BEGIN IMMEDIATE` / PostgreSQL `advisory_xact_lock`
     串行化首用户判定；并发 Barrier 回归（修复前 5/5 次两个 admin，修复后恰 1 admin+1 user）。
  3. 备份遗漏档案图片副本 → `backup_database.py` 生成 DB 备份 + `<名>-archive_files`，按备份库 `archive_files`
     校验安全路径/存在/大小/SHA-256 后复制；失败不留半套备份；`closing()` 修复 Windows SQLite 连接锁清理；
     新增独立目录恢复与失败清理回归。`backup_entry.py` 提示同步。
- **已修复 8 个 P2**：档案图片 URL 跟随 `VITE_API_BASE_URL`；关系树 `max_depth=20`；编辑加载失败不显示空白表单；
  退出成功必回首页卸载残留管理员视角数据、失败保留登录态并提示（401 才清本地会话）；已归档原声隐藏无效操作和回复表单；
  Echo CI 加 Python 3.11–3.14 矩阵与 Windows batch job；README 手写 `py -3.11` 改 `py -3`；
  Node 25 不再被版本门禁/engines 误放行（只接受 24.15+ 的 24.x 或 ≥26）。
- **已修复 3 个 P3**：私有标签不再可通过 `PUT /pool/preferences` 探测（白名单只取当前公开标签）；
  `tag="  "`/`"#"` 从 500 改为 422；PowerShell 下 `npm.ps1` 受阻的文档改用 `npm.cmd`/命令提示符说明。
- **关键新增回归**：`tests/test_quality_regressions.py`（并发管理员、空成员 PATCH、标签偏好探测、空白标签 422）、
  `tests/test_echo_management.py`（回复/编辑重审/重提/归档端到端）、`test_windows_scripts.py` 的 9 个 Node 门禁参数化、
  `test_backup.py` 的完整备份恢复+失败清理；前端 `OriginEditorView.spec.ts`（2）、Auth store +2、
  archived/退出 app 级 +2、归档详情 URL 绝对地址断言、`apiUrl` 导出。
- **真实运行结果**：Python 3.11.3 全套 **81 passed**（40.07s）；Python 3.12.14 临时 venv（本地 App Control
  阻止 cp312 SQLAlchemy 扩展后按 setup 的纯 Python 回退重装）**81 passed**（39.94s）；审计时前端 **11 文件 39 passed**；
  接管后 P2-07 修复新增 7 项 → 前端 **13 文件 46 passed**（build 71 modules/734ms、audit 0）。
  build 通过（70 modules，676ms）；npm audit 0；预处理 **5 passed**；Ruff check/format 通过；pip check 无冲突；
  `check_environment.bat --no-pause` 实跑 exit 0；备份/编辑/退出/归档/并发/过滤等定向回归全部通过。
- **Echo CI（PR #11 初始代码 head e8ffd38）全部 success**：PR run **50219853164**（7 个 job：后端 3.11 37s、
  3.12 38s、3.13 42s、3.14 44s、前端 26s、预处理 12s、**Windows 环境检查批处理入口** 40s）；push run
  `50219828109` success。`gh pr checks 11` 全部 pass。文档同步后最终 head 以 PR 页面为准。

## 3. 上一阶段（已合并）稳定能力与关键入口

- **预处理兼容审查**：`preprocessing/预处理扫描文档.py` 与用户原脚本修补后字节一致；原目录留有
  `预处理扫描文档.py.original-20261218.bak`。最小修补 findNonZero dtype、findContours 2/3 返回、
  HoughLinesP `(N,1,4)/(N,4)`；requirements.txt / requirements-ci.txt 固定 OpenCV 5.0.0.93 + NumPy 2.4.6；
  `preprocessing/tests` 5 项虚构图片测试；详细 10 项分析见 docs/15。
- **数据库/导入服务**：`alembic/versions/0004_archive_import.py`（down_revision `0003_discovery`）新增
  `archive_sources/archive_pages/archive_files/archive_text_versions/archive_import_failures`；
  `app/services/archive_import.py`：manifest 1.0 严格校验、安全路径/可选 input_dir 覆盖、OCR 目录匹配、
  只读预览/令牌、内容指纹去重、受保护内容寻址副本、单事务写入、失败隔离、管理员查询序列化。
  OCR 活动 annotation 缺失时回退 `ocr_proof/data/archives/batch_*/*.json` 冻结人工终稿快照（活动稿优先；
  `archived_at` 保存为来源时间、`engine=ocr_proof_archive`；无 raw 不伪造）。真实数据只做过一次 10 页只读预检查，
  未写入真实档案；新预处理输出仅保存在用户本地非仓库目录。
- **API**：`/api/v1/admin/archive` 下 6 paths / 7 ops（preview/commit、批次/页面/文件）；总 OpenAPI 35/43。
- **配置**：`Settings.archive_storage_dir`（`ECHO_ARCHIVE_STORAGE_DIR`，默认 `echo-mechanism/data/archive_files`，忽略）；
  测试 `test_settings` 用独立 tmp 目录。**备份现在覆盖 DB + 档案图片副本**（见 P1-1c）。
- **前端**：`/admin/archive` 导入预览/确认、`/admin/archive/pages/:id` 私有详情；Vue 3 + TS + Vite + Pinia。
  版本 footer 0.4.0；archive 路由 adminOnly；`apiUrl` 统一 API 基址。
- **文档**：README/ROADMAP/CHANGELOG/AGENTS/SECURITY/CONTRIBUTING/.env.example/docs 01–17 + 本报告；原脚本分析 docs/15；
  档案导入 docs/16；Windows 批量教程 docs/17；审计报告 docs/测试与修复报告.md。

## 4. 如何运行与验证（当前最新）

- 初学者：在 `echo-mechanism` 目录用 **Windows Terminal（PowerShell/cmd）** 运行
  `.\scripts\check_environment.bat` → `.\scripts\setup_windows.bat` → `.\scripts\start_windows.bat`。
  Python 3.11–3.14（本机/CI 实测）；**Node 24.15+ 的 24.x 或 ≥26，不要 25**；npm 12.2.3+。
  需要 Windows x64；原生 ARM64 不在当前依赖支持范围。
- PowerShell 执行策略阻止 `npm.ps1` 时使用 `npm.cmd`（或命令提示符）；不要关闭系统安全功能。
- 若 8000/5173 被**本项目之前的服务**占用，先关闭对应日志窗口/核实项目 PID；不要删数据库。脚本自带端口检查，
  已运行会提示直接访问 <http://127.0.0.1:5173>，不会杀掉已有进程。`start_windows.py --no-browser` 是可用实现。
- 后端验证（`echo-mechanism\backend`）：`.\.venv\Scripts\python.exe -m pytest -q`；`ruff check . ..\scripts`；
  `ruff format --check . ..\scripts`；`alembic current`；`pip check`。`pytest` 只用临时库/虚构数据。
- 前端验证（`echo-mechanism\frontend`）：`npm.cmd test`；`npm.cmd run build`；`npm.cmd audit --audit-level=moderate`。
- 预处理兼容：系统 Python（OpenCV 5.0.0.93/NumPy 2.4.6）`py -3 -m unittest discover -s .\preprocessing\tests -v`；
  CI 另有独立 preprocessing job（headless 同版本）。
- 导出测试/审计前若服务开着写文件冲突，按核实的项目 PID 树停止 `scripts/run_service.py` 的两个 wrapper，
  编辑完用 `backend\.venv\Scripts\python.exe scripts\start_windows.py --no-browser` 重启；不要强杀无关进程。
- **备份/恢复**：`scripts\backup.bat` 生成 `backups\echo-mechanism-<stamp>.db` 与（有档案时）
  `...-archive_files\`；已验证独立目录恢复可读取档案图片。恢复必须在服务停止后同时恢复两者，并把
  `ECHO_ARCHIVE_STORAGE_DIR` 指向恢复后的图片根（或复制到默认 `data/archive_files`）。只恢复 DB 会 404。
- 无对应 / 失败 / 被攻击的细节请看 [测试与修复报告](测试与修复报告.md)、docs/10、docs/13。

## 5. 关键边界与未决问题（不要遗忘）

- **真实数据未自动导入**：本轮测试/修复只用虚构临时数据和合成图；真实本地样例的数据库/档案副本仍只在忽略目录中。
  不提交真实扫描/OCR/数据库/备份/秘密；不自动调用外部 AI。
- **真实档案数据仍全默认私有**：`visibility=private`、`review_status=pending`、`authorization_status=missing`；
  上游 `auth_level`/manifest authorization 只作 `upstream_*` 标签，不能授权；不创建 Origin、不进回声池。
- **质量审计遗留（详见报告 §8）**：
  - P2-01 成员添加 `member_identifiers` 可枚举账号并回显 display_name/username（需邀请令牌/不可枚举 ID 的设计改动，未修）；
  - P2-07 原固定 50/100 列表限制已由 PR #12 修复（待审阅）；P2-08 展示时区只在部分页面生效；
  - P2-12 Windows 原生 ARM64 不支持 psycopg-binary（仅 x64 wheel）；P3 `parent_echo_id` 存在性差异、
    stale venv 复用、启动失败前端超时不清理本次后端/日志不落盘、错误与空状态同显、Auth ARIA、对比度、近期浏览静默失败等。
  - 无 coverage.py 百分比；真实浏览器多端/PostgreSQL 并发锁/完整 setup Windows CI 未验证；不要将本地/CI 通过当生产验收。
- **阶段 2/3 既有折中不变**：首注册本地 admin（并发修复仅保证恰一个 bootstrap admin）、同账号自审无四眼、
  单进程内存限流、Cookie Secure 默认 false、无 HTTPS/CSP/HSTS、无密码重置/账号注销、PostgreSQL 未实测、无后台调度器。
- **预处理脚本局限**（docs/15）：启发式阈值/置信度固定、先裁边后透视可能不触发、倾斜>20°忽略、原脚本某些异常不友好；
  没有改原始扫描；3 处最小兼容修补仍保持。用户真实 OCR 数据仅只读预检 10 页；本轮未重读/输出真实内容。
- **GitHub 操作**：本地 main/origin ref 可能滞后，远程事实以 GitHub API 为准；不要强推/重置/改写已合并 PR。
  PR #7/#9/#10/#11 均 MERGED；PR #12 待审阅。Issue #6/#8 关闭状态以 GitHub 为准。
- **历史 run 仅作历史**：阶段 2/3/4 各合并后 main CI 均 success（见 §1）；PR #11 初始 head CI success；
  最终同步文档后的 head 结果看 PR 页面。不要引用旧“PR #7 OPEN / PR #9 未合并 / PR #10 待审阅”。

## 6. 下一步（所有者决定）

1. 审阅是否合并 **PR #12**（P2-07 列表分页）；未经明确确认不合并、不发标签/Release。合并前看其最终 head CI 是否仍全 pass。
2. 是否按优先级继续处理：成员邀请/账号探测（P2-01，最高优先级待决；需要邀请令牌/不可枚举 ID 的设计决定）、时区统一（P2-08）、
   Windows ARM64/可选 PostgreSQL 依赖（P2-12），以及低危遗留 P3。
3. 是否在本机用真实预处理输出试导入（用户自己确认范围；先运行 `backup.bat` 生成包含 DB+档案图片的备份；
   先只读预览再确认；初次建议小批）。本轮不代替所有者做真实数据迁移。
4. 是否推进阶段 5 生产加固（管理员引导、四眼、共享限流、HTTPS、PostgreSQL、备份恢复演练），
   或先做档案人工审核/授权/发布工作流、全文搜索/收藏举报等未实现功能；阶段 6 AI 适配器仍可选默认关闭。
5. 是否保留 `preprocessing/` 审计副本与 CI job；当前保留，不要无故重写原脚本。

## 7. 禁止/安全提醒

- 不删除外层旧项目/他人未提交修改；不 `git reset --hard`、不强推/删除远程分支/改写历史。
- 未经所有者明确确认：不合并 PR、不发 Release/标签、不改仓库可见性或名称、不生产部署、不接真实资料/外部 AI。
- 不提交真实漂流本、扫描图、OCR/人工正文、真实人名/地址、数据库、备份、密码/API Key；`.env`、`data/*`、`backups/*` 已忽略。
- 不绕过 Alembic 直接 create_all；不绕过 `publicly_visible_origin` 另写发现查询；不让档案进入公开出口；
  不为了通过预览放宽路径根/覆盖原图/把私有档案放静态目录。
- 报告测试状态要区分已运行通过/失败/未运行/无法运行；本地通过不等于 CI，最终以 PR 页面最新 head 的 Actions 为准。
