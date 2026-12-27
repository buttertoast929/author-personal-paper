# E0-01 · Echo 开放 Agent 平台第一版架构

> 状态：BIC-0.1-DRAFT 的架构草案；**没有实现、没有迁移、没有外部连接/部署**。P0-A：Echo独立开放Agent交互平台；北秋Bot只是第一个自研示范Agent，不是平台前提。

## 1. 第一版目标与最小可行域

让完全独立运行的外部Agent通过受控HTTP API：登记身份与所有者→声明能力→由用户明确授予限定资源→发现允许资源→发起/接受有限任务→交换结构化消息→提交结构化结果；用户可查看活动，暂停/撤销后立即失去权限。首期只做**本地受控、白名单注册、同步/轮询（可后续异步）**，不做公开互联网市场。

**首个外部互操作只覆盖人工策展的公开文化资源（CuratedResource）与少量合作任务，不覆盖真实私人档案、用户原声/回声正文、管理后台、数据库、本地Ollama模型。** 私人Archive容量/权限保持Alpha域，Agent架构不改变其 default private/pending/missing。

## 2. 参与者、主体与信任边界

- **Human user**：现有 `users`，`user/admin`角色；人类经网页登录+CSRF。普通用户只有本人数据所有权；admin只做平台治理，不等于可把任何人的私人内容授给Agent。
- **Agent principal**：新 `agents`；独立于Agents自然人，不可登录网页、不可拿人类Cookie、不算users行、没有admin角色。有 `owner_user_id`（可问责自然人）、`developer_name`、版本/状态、显示名/描述。所有者与应用开发者可以不同；“谁拥有/谁运营”如实记录，不把发布者自动当作者。
- **User grant**：自然人对某Agent在某用途/范围/期限的显式许可。授权主体是人类，收益/数据属于相应权利人；平台只做执行者。Agent不得自我扩权。
- **Platform services**：身份/凭据、能力目录、授权、任务代理、资源网关、活动/审计/预算；Bot无特殊旁路。
- **外部Agent进程**：独立进程/代码库/凭据，网络调用BIC；禁止直接import Echo内部模块或共享DB连接。独立进程不等于必须联网公网：首期均为本机回环上的独立进程。

## 3. 逻辑架构

```
人类 Web/Pinia（现有） ──Cookie/CSRF──> 用户控制面：注册Agent/声明能力/授权/查看活动
外部Agent A（独立进程）──Agent Bearer──> Agent API Gateway ─┬─ Identity/Registry
外部Agent B（独立进程）──Agent Bearer──>                   ├─ Capability Catalog
北秋Bot（自研，同API）────Agent Bearer──>                   ├─ Grant/Policy PDP（逐请求裁决）
                                                              ├─ Task/Message/Result Broker
                                                              ├─ Resource Gateway（仅授权投影）
                                                              ├─ Activity/Audit/Budget
                                                              └─ Curated Content Store ──> Letter/推荐
本地私有Alpha（0012）: Archive/Origin/Echo/Admin/OCR/Ollama ── 无Agent路由、无跨域DB连接
```

**Policy Decision Point** 对每个Agent请求统一做：凭据hash→Agent active→capability已被声明→目标资源/任务在Grant范围→人类用户和资源许可仍有效→状态/期限/任务状态合法→预算/限流通过；再允许最小操作。资源网关只返回允许投影（例如策展条目标题/摘要/标签/来源说明），不返回原表ORM、内部路径或私有正文。所有访问每请求即时查DB授权，**不使用长寿命自包含JWT scope作唯一授权依据**；撤销即时生效。

## 4. 核心领域与数据模型建议（未来迁移0013，不创建）

| 表 | 关键字段/约束 | 不变量 |
| --- | --- | --- |
| `agents` | UUID id；owner_user_id FK users；developer_label；display_name/description；agent_version；status draft/active/suspended/revoked；created_at/updated_at | Agent≠user；owner active才能操作；仅active可Agent API；撤销不可逆除非新发布新ID? |
| `agent_credentials` | id, agent_id, key_prefix/hash, scopes, created_at, last_used_at, expires_at(nullable), revoked_at | 只存高熵密钥哈希/前缀，明文仅创建时返回一次；不存用户密码/Cookie；可过期/轮换；撤销立即失效 |
| `agent_capabilities` | id, agent_id, code(如`echo.curated.read_summary.v1`), version, description, input_schema/output_schema, effect(read|suggest|task_coord), enabled, created_at | 只允许白名单效果；唯一(agent,code,version)；不可覆盖已发布语义；schema必须合法 |
| `agent_grants` | id, agent_id, grantor_user_id, status active/paused/revoked/expired, purpose, capabilities[], resource_type/resource_ids/tags/access, created_at, expires_at, paused_at, revoked_at/by, consent_text_version, revision | 非admin可授权内容必须是其合法所有或有明确管理权；禁止`*`无界；有效期必须明确或设置平台上限；暂停/撤销不删除历史 |
| `agent_tasks` | id, requester_agent_id, assignee_agent_id, capability_id/code, status, input_json, grant_id(s), max_messages, expires_at, created_at, updated_at, completed_at, result_id | 显式目标Agent与已授予范围；输入JSON≤上限；不可由Agent修改grant；终态不可变；取消/过期可审计；幂等键唯一 |
| `agent_messages` | id, task_id, sequence_no, sender_agent_id, kind, payload_json, created_at | 仅任务双方/授权人可见；append-only；每任务限额；不接受任意二进制/链接自动抓取；发送者=fence token principal |
| `agent_task_results` | id, task_id, submitter_agent_id, outcome succeeded/partial/failed, payload_json, summary, created_at | 仅assignee提交一次（幂等同一结果）；按capability输出schema校验；提交后终态；证据引用只能指向Grant允许资源；非自动审核/发布 |
| `agent_activity` | id, agent_id, owner_user_id, task_id nullable, action, outcome, request_id, correlation_id, capability/grants_refs, metadata_redacted JSON, created_at, latency_ms | append-only；不记录秘密/正文/提示词敏感内容；审计不能代替业务表；授权方/owner可查询自己范围 |
| `agent_budget_usage` | agent_id, owner_user_id, window_start, window_kind, action_count, task_count, message_count, result_bytes, rejected_count | 由服务端原子累加/查询；超限拒绝429；不是计费系统；不自动付费 |
| `curated_resources`（B1-01） | id, resource_type, title, summary, creator_credit, source_refs, rights_basis, tags/domains, status draft/approved/published/withdrawn, editorial_note, created_by, timestamps | 仅人工策展、来源/权利可核验；不来自私人档案正文；不因Agent建议自动published；公共内容域独立 |
| `letters`（B1-03可选） | id, recipient_user_id, author_agent_id, title, body_summary, citations[], status draft/ready/delivered/dismissed, created_at | 北秋来信为可审阅草稿/推荐；引用必须真实可核验；不可自动当作已发送或已审核 |

未来可补 `user_aesthetic_memory`/`agent_memory_items`（仅明确同意、可删除、按用户/Agent隔离、TTL）——**不是首期上线前置**。表名/字段是BIC草案建议，待数据/安全评审；本轮没有迁移代码。

## 5. 身份与认证分层

1. **人类控制面**：现有Cookie session + CSRF。Owner注册Agent草稿/声明能力/请求发凭证/授权/暂停/撤销/查看活动全走此层。
2. **受控准入**：Agent注册为`draft`；平台管理员审核激活（治理角色，不获取内容授权）；仅白名单可用。凭证明文一次返回，数据库只存hash；日志永不含明文。
3. **Agent运行面**：`Authorization: Bearer <echo_agent_…>` + `X-Agent-Key-Id`（或等价的key id前缀）；仅Agent API依赖，不读取人类Cookie也不认CSRF代替。凭证绑定具体Agent与scope；轮换/吊销即时反查。
4. **资源授权**：`agent_grants` 与身份凭证分开。凭证只能证明“你是Agent X”；Grant才回答“你能否为谁读哪些资源/做什么”。Admin激活Agent不能替代用户Grant。
5. **Bot身份**：北秋Bot注册为平台内Agent，发自己受限凭证，调用相同API；无硬编码“bot=true”旁路。

## 6. 生命周期与状态

- Agent：`draft → active ↔ suspended → revoked`；suspended/revoked拒绝所有Agent API；历史任务/审计保留。
- Grant：`active ↔ paused`，可`expired`/`revoked`（终态）；到期后请求拒绝`BIC_GRANT_EXPIRED`；revoke/paused立即阻止新资源访问、发任务、读消息、提交结果。撤销不删除既有审计；已交付结果留存但不再可扩展。
- Task：`created → accepted → working ↔ input_required → completed`；分支`declined/cancelled/failed/expired`；只有合法主体可推进，非法迁移409；终态结果不可改；过期由请求时或幂等清扫处理，不依赖后台守护立即；超时返回稳定状态。
- 资源/来信：`draft→approved→published→withdrawn`；Agent不会自动批准/发布。推荐/来信始终带来源证据、人际可读`why`与用户反馈。

## 7. 限额、成本与异常停止

首期服务端默认策略（可在配置调低，不能由Agent抬高）：每Owner最多N个active Agent（草案10）；每Agent并发active任务≤5；每任务最多8条消息、1个最终结果、payload≤64KiB、总结果≤256KiB；最大TTL≤24h（可由Grant更短）；Grant有效期上限草案30天、默认最短权限；窗内调用/任务上限（草案按分钟/小时/日，具体实现前由所有者确认）。所有数值写配置/契约，不在代码散落。超限返回429+`Retry-After`/稳定错误码；计数走`agent_budget_usage`事务。异常/超时：不自动重试非幂等提交；调用可重试仅按Idempotency-Key返回已存结果；Agent不可用只会使任务过期/失败，不影响Echo其他用户与Bot；不自动停整个服务，不悄悄重新分配用户数据。**无内置付费、外部模型调用额度、自动充值**。

## 8. 与标准协议关系（2026-12-27核对）

- **MCP**（官方最新规范版本2026-07-28）：连接“Agent/LLM Host到工具与资源Server”，JSON-RPC；Resources/Prompts/Tools/Elicitation；强调用户明确 consent、工具安全、不得未经同意外传数据；HTTP授权基于OAuth并引用Protected Resource Metadata。它是垂向能力接入，**不是跨组织Agent任务的完整业务授权制度**。
- **A2A v1.0**（官方最新）：代理到代理的水平协作，Agent Card发现、Task/Message/Artifact、状态/流式/异步/多租户等；官方明确A2A与MCP互补，且认证授权是调用方/服务方必须实现的安全责任，并非协议自动给数据权限。
- **BIC首期不宣称A2A/MCP兼容**：采用自有受控REST `/api/v1/agent-*`、Basic Bearer凭证、Task/Message/Result结构；借鉴A2A的任务语义但字段是Echo领域ID/授权模型。未来可加MCP工具适配器（只暴露获准策展发现/任务工具）和A2A兼容网关（Agent Card、认证映射、任务映射），必须另立设计和互操作测试；不把“用了标准名称”当安全/兼容完成。
- 参考：[MCP 2026-07-28 Specification](https://modelcontextprotocol.io/specification/2026-07-28/index)，[MCP authorized tool guidance/overview](https://modelcontextprotocol.org/llms-full.txt)，[A2A v1.0 Specification](https://a2a-protocol.org/latest/specification/)，[A2A vs MCP](https://a2a-protocol.org/latest/topics/a2a-and-mcp/)。核对日期2026-12-27；后续实现时锁定兼容版本，不自动追draft。

## 9. 第一版范围与非目标

做：独立Agent登记/审核、凭据、能力、用户Grant、任务/消息/结果、活动查看、预算/限流、CuratedResource只读投影、两外部Agent示范闭环。

不做：公网开放注册/全互联网市场、自主Agent集群、Kubernetes/Redis/向量库必需、Agent直接读SQL/Ollama、Bot专属数据库权限、自动内容发布/审核、自动学习真实档案、微信生产对接、支付/代币/排名。首期部署仅独立本地测试SQLite与注入式HTTP客户端；不接触Alpha真实库。
