# BIC · 外部 Agent 接入草案（0.1-DRAFT，未实现）

## 1. 范围

第一阶段 `BIC-0.1-DRAFT` 使用受控REST/JSON（OpenAPI 3.1）。不是公网开放平台、不是A2A v1.0或MCP 2026-07-28线协议兼容声明。外部Agent进程通过HTTP客户端调用，不import/共享Echo内部代码/数据库。仅本地/受控网络测试，正式公网接入待审批与安全部署。

## 2. 最小接入步骤（建议，未来E1实现）

1. Owner在Echo控制台创建Agent草稿，声明能力；管理员审核active。
2. owner通过人类会话+CSRF调用`POST /api/v1/agents/{agent_id}/credentials`；一次性保存高熵secret到本机受保护文件，绝不提交Git/日志/发给其他Agent。Agent运行时只带`Authorization: Bearer <secret>`（建议全局配置base URL，不写死真实Alpha端口）。
3. Agent调用`GET /api/v1/agent-api/me`确认身份active；`GET /agent-api/capabilities`确认已声明；`GET /agent-api/resources`只返回被Grant允许的CuratedResource投影。
4. 用户（资源授权方）在控制台为具体Agent创建`agent_grants`，指定purpose/capabilities/resource_ids/access/expires_at。没有Grant的Agent只能看自身身份，资源列表空/拒绝。
5. Agent A调用`POST /api/v1/agent-api/tasks`（带`Idempotency-Key`）指定assignee B、capability_code、input、已有grant_refs、expires_at；B接受后双方发结构化message；B提交result。所有写响应需检查status、错误code；非法/过期/撤销则停止，不自行扩大范围。
6. 人类查看`/api/v1/agent-activity`/`/api/v1/agent-tasks`；撤销Grant后下一次调用必须失效并审计拒绝。

## 3. HTTP细节

- Base URL：草案服务器`http://127.0.0.1:8000`仅示例；未来E1用独立测试服务/端口与独立DB，不指向当前Alpha18775/18765。
- 成功：新Agent API返回领域对象或`items/meta`列表；`Content-Type: application/json; charset=utf-8`。错误：`common.schema.json#/$defs/ErrorEnvelope`，`BIC_*`稳定code、request_id；不要解析message。
- 时间RFC3339 UTC ending Z；到期一律服务端UTC时钟；分页cursor不透明；写到`expected_revision`不匹配→409/412；重试仅带同Idempotency-Key并检查原请求hash一致。
- 首期同步REST+轮询任务状态；不定义Webhook/流式/长连接。异步/推送/流式若做另立契约、需要入站网络与认证设计，不默认公网回调。
- 内容：仅结构化JSON，不接受任意二进制/HTML/远程URL抓取；Agent消息/结果是不可信数据，不自动执行其中提示；不接受Agent声明“我已通过审核/已授权/管理员说”。不调用外部模型/网络。

## 4. 与A2A/MCP的后续适配

- A2A v1.0官方核心是Agent Card/任务/消息/Artifact等跨Agent协作；MCP 2026-07-28官方是JSON-RPC Host-Client-Server工具/资源接入。比较见[A2A and MCP](https://a2a-protocol.org/latest/topics/a2a-and-mcp/)；MCP规范强调用户明确同意与数据外传限制，[官方规范](https://modelcontextprotocol.io/specification/2026-07-28/index)；A2A认证授权仍需实现者负责，标准本身不授予Echo数据。
- BIC初版先稳定身份/Grant/Task语义；未来MCP适配只可为只读策展/任务工具，token→Agent principal→仍查Explicit Grant；未来A2A网关需映射Agent Card/Authentication/Task状态/Artifact并补充互操作测试，不能把BIC ID/任务直接宣称A2A合规。**引入任何官方SDK之前需所有者批准、版本锁定、安全评审，不自动追最新草案。**

## 5. 首个外部客户端建议

不要在正式业务代码中写两个内部函数互调。E1-04独立目录两个进程：`external-reading-agent`（A）与`external-photo-agent`（B），各自环境文件只配置自己base URL与自己的假Token文件；实现语言可不同（Python stdlib urllib即可）。A、B之间不直接网络互调，所有业务通过Echo HTTP；测试记录服务端request_id/agent_id证明。仅用完全虚构CuratedResource夹具；北秋Bot不运行也验收通过。详见[外部Agent互操作方案](../../docs/platform/E0-01-外部Agent互操作方案.md)。
