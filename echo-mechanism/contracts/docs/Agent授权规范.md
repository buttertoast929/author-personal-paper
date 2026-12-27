# BIC · Agent 授权规范（0.1-DRAFT）

## 术语

- **认证**：Agent Bearer证明Agent principal；人类Cookie证明登录人。**授权**：`agent_grants`由自然人对某Agent、某用途、特定资源、只读范围和明确到期时间的允许。能力声明只说明能做什么类型，不是资源访问权。
- 旧`Authorization`/`ArchiveAuthorization`/`ContentPermission`各有领域，不直接转成AgentGrant。

## Grant最小字段（详见agent-grant.schema.json）

`grant_id`、`agent_id`、`grantor_user_id`、`status`、`purpose`、`capabilities[]`、`resources{resource_type:"curated_resource",resource_ids[],tags?,access:"read_summary"|"read_tags"}`、`created_at`、`expires_at`（必填）、`valid_from?`、`paused_at?`、`revoked_at?`、`revoked_by_user_id?`、`consent_text_version`、`revision`。第一版资源只接受`curated_resource`具体ID(1–100、唯一)，可加tags仅做进一步收窄（不能单独通配）；禁止空/`*`/批量猜测/私人Archive类型。

## 发起与变更

- 创建：人类已登录且对每个资源拥有合法授权资格（资源所有者/编辑授权或平台策展授权；普通用户只能授自己数据；admin也不能转授他人私有），UI/API展示Agent owner/developer、能力、资源名单、用途、到期、数据范围，主动POST且指定当前`consent_text_version`。成功`201 AgentGrant status=active`记录grantor/revision1。
- 续期：重新确认（新expires_at/consent版），审计旧→新。不得自动续期。
- Pause/Resume：grantor或平台禁用可暂停（管理员安全暂停也记原因）；paused不授权新操作，resume仅原有效未到期的active，revision+1。revoked不可resume。
- Revoke：grantor/管理员安全操作；终态`revoked`，设revoked_at/by/reason；下一次请求立即使Agent失权（无需等token过期）。撤销不删除审计/已存在任务记录；不再返回资源或允许消息/结果访问。对需要Grant的在途任务：建议立即置`cancelled`并记`BIC_GRANT_REVOKED`；实现前必须由所有者确认仍只少发内容。缓存必须短/失效或每请求查DB；首期不启用内容缓存。
- Expiry：`expires_at <= now`状态expired；不延长；续期属于新用户确认。时区UTC；过期检查每请求权威，不依赖后台任务准时。

## 决策算法（必须按此顺序，任一步失败即拒绝且不泄露资源）

1. 认证Agent凭证hash、Agent状态active、未过期/已吊销；非active拒`BIC_AGENT_INACTIVE`。
2. 声明能力code/version enabled且允许该effect；required grant true。无声明拒`BIC_CAPABILITY_NOT_DECLARED`。
3. 请求的grant_ids（任务）存在、grant.agent_id=当前Agent、grantor active；status active、now在valid_from..expires_at；否则`BIC_GRANT_REVOKED/PAUSED/EXPIRED`（HTTP403/410 as spec）。
4. capability在Grant.capabilities、每资源id在Grant.resource_ids；可选tags须匹配；resource已approved/published且未withdrawn。任何不覆盖→403 `BIC_RESOURCE_NOT_ALLOWED`；不告诉未授权用户该资源是否存在/其他Grant。
5. 写任务消息/结果时：任务属于当前Agent、状态允许、职责匹配（requester可create/cancel；assignee可accept/decline/message/result；requester也可message），expected_revision匹配，预算/大小/expires通过。
6. 允许后只执行该action，记录最小activity（agent/task/grant/action/outcome/requestId/latency；不写payload全文/秘密）。负结果同记denied。

## 资源投影与撤回

- `read_summary`返回 id,type,title,summary,creator_credit,source_refs,rights_basis,tags,status(published),published_at；不返回内部编辑备注/草稿/审核记录/数据库路径。`read_tags`更少。任何原声/私人Archive不属于本Grant type。
- 撤回/撤下立即阻止新返回；已交到Agent的先前数据不能物理追回→UI必须在授权时说明这一事实，用户仍可撤销将来访问。审计/已交付结果可保留但后续访问按Grant判定；若未来支持删除输出需单独法律/产品设计。
- 安全管理员`status=suspended/revoked` Agent等同全局停止其所有操作；不等于代替用户删除Grant；审计可见。

## 不可接受的反模式

长寿命无状态JWT只验签不查Grant；把Cookie/CSRF当Agent认证；浏览器localStorage保存Agent secret；让Agent自己批准Grant；将Archive的`ai_processing`当通用同意；仅以Agent在body声明owner/role；授权范围`*`；撤销后缓存宽限默认；结果自动发布/自动训练。出现任一设计都应拒收。
