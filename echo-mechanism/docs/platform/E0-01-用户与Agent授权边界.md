# E0-01 · 用户与 Agent 授权边界

> 本文件是权限设计基线，不是已实现API。原则：**身份独立、授权显式、范围最小、期限有限、可暂停/撤销、每请求即时检查、拒绝可审计、管理员无数据所有权。**

## 1. 身份不是权限

| 主体 | 证明方式 | 能做 | 明确不能 |
| --- | --- | --- | --- |
| 普通用户 `users.role=user` | 现有Cookie session+CSRF，Argon2id密码 | 查看/管理自己的内容；注册自己的Agent草稿；给自己合法拥有的资源创建/暂停/撤销Agent Grant；查看与本人有关的任务活动反馈；接受/撤回内容授权 | 不能给自己不拥有的资源授权；不能读他人私有档案；不能调用admin接口；不能伪造管理员 |
| 管理员 `users.role=admin` | 同上 | 审核原声/回声/档案及CuratedResource；激活/暂停违规Agent；必要运营治理；审计查看受最小必要限制 | 不是资源版权人；不能自动把他人私有内容授给Agent；不能看/导出Agent密钥；不能绕过既有授权门 |
| Agent | 独立 `agents` + credential hash（Bearer，只给Agent API） | 仅active；仅已声明能力；仅由有效用户Grant覆盖的资源/任务；提交结构化信息/建议 | 不能当用户登录、占用cookie session、拥有admin、改grant/授权、读DB/Ollama、直接进入用户pages/origins、把建议自动发布 |
| Agent owner/developer | 自然人所有者（users）与 `developer_name` | Owner治理自己Agent登记/能力/凭据请求/暂停；查看自己Agent活动 | 开发者标签不是所有权证明；Owner不能用自己Agent看别人的资源；开发者不能拿平台密钥 |
| 北秋Bot | 与第三方相同Agent凭证 | 只能调用被授予的策展资源/偏好/来信任务 | 无“bot=true”特殊旁路；不默认读取历史人工校对全文；不因自研就是内部超级用户 |

Agent注册不是自助匿名：第一阶段需人类Owner以现有认证创建 draft、管理员审核后active。首用户管理员规则仅适用于Alpha初始化，不会授予任何Agent访问权。

## 2. Grant 对象与规则

建议字段：`grant_id(UUID)`、`agent_id`、`grantor_user_id`、`status(active|paused|revoked|expired)`、`purpose`、`capabilities[]`、`resources`（受审resource type + exact IDs或受限标签/集合）、`access`（首期只 `read_summary`/`read_tags`）、`created_at`、`valid_from`、`expires_at`、`revoked_at/by`、`paused_at`、`consent_text_version`、`revision`。OpenAPI/JSON Schema见`contracts/schemas/agent-grant.schema.json`。

必须同时满足才可读/用某资源：Agent active且凭据有效未过期 → capability声明且enabled → grant属于该Agent且由合法人类grantor拥有该资源/有权许可 → 当前时间在有效期内且未暂停/撤销 → 请求的resources/access/capability都被覆盖 → 任务状态/上下文允许。缺失或任一失败：拒绝。**身份凭证通过只说明“是谁”，不是“能读什么”。**

- **显式同意**：人类UI/API必须清楚显示Agent名称、所有者/开发者、请求资源（具体IDs/集合，不允许隐藏`*`）、可读字段类别、用途、有效期、是否用于外部模型/长期记忆（首期均为否）；用户主动提交后记录`consent_text_version`. 不得用预勾选、默认开启、普通注册条款或管理员口头同意代替。
- **默认拒绝/最小范围**：默认无资源Grant；默认无记忆；默认不联系其他Agent；默认不允许创建外部任务；access只读摘要/标签，不含完整正文。管理员不能把他人私有Archive变成Grant资源。私有档案域首期在Agent API中**无类型、无路由**。CuratedResource必须已approved/published且权利基础可核验才能成为Grant对象；已撤下资源即使Grant尚存也不返回。
- **期限**：`expires_at`在创建时必填或按平台硬上限自动设；到期即时失效`BIC_GRANT_EXPIRED`，不因Agent缓存/旧任务重试延展；续期是用户再次明确操作并生成新revision/记录同意。
- **暂停/撤销**：`paused`可resume（用户再次操作）并记录；`revoked`终态不可恢复，重新授权是新grant/new id。暂停/撤销在下一次请求前生效（无缓存宽限）；后台任务在每次读资源/写消息/提交result前重新检查；不允许撤销后静默继续。撤销不删既有活动审计/已保存结果；已发给Agent的之前合法数据无法“收回物理副本”，须在UI说明并记录，平台只保证停止后续访问；这与删除授权记录不同。
- **审计**：授权创建/续期/暂停/恢复/撤销、凭据发放/轮换/吊销、Policy allow/deny都写append-only activity，含request_id/actor/grant revision，不记录密钥/private正文。普通用户可看自己Grant全部历史；Agent owner不可看其他用户Grant的身份细节，只见自己Agent被授权范围的最小metadata。
- **资源所有权冲突**：仅`grantor_user_id`是内容所有者/合法管理者才能授权；不能授权公共原声里别人的回应；管理员登记档案授权仍需原有法律/所有者确认，不因登记自动形成AgentGrant。

## 3. 四类数据域的行动表（首期）

| 数据 | Human owner | Admin | Agent普通 | 北秋Bot |
| --- | --- | --- | --- | --- |
| 私人Archive正文/图片/OCR/人工校对/历史时间 | 管理员本地Alpha视图；真实所有者/作者权利不因迁移改变 | 现有admin权限只本地；无AgentGrant | **禁止任何接口** | 同外部Agent：禁止 |
| 用户原声/回声/时间胶囊/匿名边界 | 按现有access.py作者/公开/selected | 现有admin | 首期不开放；未来仅公开投影+单独授权与审计 | 不默认读取全部；必要未来需用户显式Grant |
| CuratedResource（人工策展公共文化内容） | 权利人/编辑可授权其访达 | 编辑审核/发布 | 仅grant范围内摘要/标签/建议；不能自动改资源正文/来源/权利状态 | 同外部Agent，靠Grant/平台策展公共目录 |
| 用户审美偏好/长期记忆 | 用户本人查看/撤回 | 不默认可读 | 默认无；需独立明确授权、限定用途/时效 | 仅经确认的偏好/记忆；不自动从真实档案训练 |
| Agent任务/消息/结果 | grantor用户及双方agent owner在权限范围看元数据/状态 | 仅治理最小必要或违规调查 | 仅任务双方与对应Agent | 同Agent |
| Agent凭据/用户密码/token | 本人创建时只展示一次；后不可再读明文 | 不读取明文 | 仅自身凭据持有者 | 自身 |

## 4. 任务与建议的权限/安全

- Agent创建任务必须指定已有active目标Agent与已声明的目标能力；requester只能提交其grant允许范围内的资源引用/内容，assignee提交结果时平台再次检查它的Grant和输入schema。任务不是用户授权替代品；没有Grant不能因为“任务里说用户同意”就访问。
- 新任务默认不发邮件/Webhook/公网；首期仅polling。Agent的message/result内容是**不可信输入**：平台不执行其中指令、不跟随URL抓取、不访问本地文件/其他租户；长度/结构/schema限制；不自动升级为系统提示。跨Agent传播必须显式new task+Grant，不自动无限转发。
- 返回最小必要：CuratedResource投影可包含 id/type/title/summary/creator/source_refs/rights_basis/tags/published_at；不返回内部编辑备注、审核内部、其他用户Grant。原始私人archive永远不会经过Agent适配层；未来若开放任何个人资源，需单独威胁评审、逐项同意和不可逆审计，不沿用本首期的“不提供”。
- 结果不是审核通过、不是公开内容、不是推荐生效；只能供授权用户查看或采纳。北秋来信/人工推荐必须带来源证据与“为什么”并收集反馈；不能伪造引文/管理员审核/用户已读。
- 记忆：默认无长期存储；若将来保存用户偏好/反馈用于个性化，必须单独opt-in、明确展示写入条目、可查看/撤回/删除、按用户与Agent隔离、TTL；不得从私人档案/历史人工文本默认生成记忆，不自动跨Agent共享。

## 5. 威胁与控制

| 风险 | 控制/验收 |
| --- | --- |
| 猜资源ID/遍历ID | API按权限返回404/403策略一致；禁止批量枚举超出Grant；审计denied；不暴露存在性/总计数给未授权方 |
| 凭据泄漏 | CSPRNG高熵、只存hash/前缀、仅一次返回、日志脱敏、可撤销/轮换/过期；不写日志/异常/审计；不随Agent代码提交 |
| 管理员越权或Owner越权 | 管理员不自动代表用户授权；Owner只有其资源的授权权限；不可修改他人grant；测试admin不可读别用户的私有资源 |
| 撤销后缓存继续 | 每请求DB权限检查，无长寿命scope token决定权限；任务动作前重验Grant |
| 诱导/提示注入 | Agent内容视为数据；服务端不执行文本指令；不自动调用工具/外网/数据库；人工审阅最终输出 |
| 预算/延迟攻击 | 限额、幂等、期限、并发上限、body上限；失败限流；不自动重试；限流本地首期非生产级需未来共享store |
| 隐私泄露到模型/日志 | 首期无外部模型参与Agent任务；不传真实Alpha内容；日志只IDs/counts/错误码；人眼验收真实资料由所有者本地 |

## 6. 所有者必须确认的权限决定（本轮不代替决定）

1. Agent注册是否必须admin审批（建议首期是）；凭据有效期/轮换周期建议值。
2. 首期CuratedResource是否仅人工策展公开内容，还是允许未来用户私人原声/偏好；**本轮建议严格仅CuratedResource，不含私人Archive或用户Origin**。
3. Grant默认/最大期限、可续期方式、撤销后对进行中任务的策略（立即取消/只拒绝新读取）——本文件建议立即阻断所有需Grant动作并将任务置cancelled。
4. Bot是否作为独立Agent由Owner账号拥有/还是平台产品Agent；无论哪种都无特权，需明确owner及数据账户。
5. 是否允许未来长期记忆/画像个性化及谁可授权、是否跨Agent共享；首期默认全部关闭。
6. 对外公开服务/微信账户/法律文本/数据删除导出政策；本轮未决。
