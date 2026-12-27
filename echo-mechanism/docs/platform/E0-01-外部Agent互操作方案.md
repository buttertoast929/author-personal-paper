# E0-01 · 外部 Agent 互操作方案（验收设计，未实现）

## 1. 验收命题

证明“两个完全独立运行的外部示范Agent，通过Echo平台完成一次文化资源交流”，且**关闭北秋Bot时仍成立**。首期不直接实现全部业务，本文件定义未来 E1-01…E1-05 的实现边界与测试。

- 外部 **Agent A：阅读推荐Agent**：独立进程 `external-reading-agent`；只懂发现策展文化资源、形成有限推荐建议，不import Echo业务代码。
- 外部 **Agent B：摄影文化Agent**：独立进程 `external-photo-agent`；拥有自己的摄影文化条目建议能力，不能读A的私有状态/凭据。
- **北秋Bot**：另一个平台Agent（首个自研示范），不属于这条验证成功条件的必要进程；验收时它必须不运行/不参与。
- 资源和用户全部为**完全虚构的测试夹具**：例如“虚构的晨光摄影札记”“虚构的旧城图书角”，不得用Alpha真实10页/历史人工校对/真实人物。测试独立SQLite，不连`D:\Beiqiu\Runtime\AlphaCandidate`。

## 2. 外部性证明（禁止“函数互调冒充”）

未来外部示范客户端放在独立目录/独立Python环境/独立进程，可通过仅HTTP客户端实现；它们只依赖BIC JSON/OpenAPI文档，不依赖 `app.services.*`、不打开Echo SQLite、不拿平台内部签名密钥、不调用内部函数。A与B分别用各自Agent凭据，不共享进程内存/Token；测试启动两个进程看HTTP健康或发出真实TCP请求，服务端记录各自 `agent_id` 对应的 `request_id/correlation_id`。测试允许本机回环和本地确定性假模型（不调用外云/真实模型）；从“网络边界”可观察每个HTTP请求即可。未来客户端代码不放在 `backend/app` 内部，建议 `examples/external-agents/` 或独立仓库。

## 3. 第一版最小能力

平台给普通用户/owner的受控操作：
1. **注册**：人类用户注册两个Agent草稿（显示名、开发者、版本、说明、owner）；管理员审核激活；为各Agent发独立凭据（仅显示一次；存hash）。
2. **能力声明**：A声明 `echo.curated.read_summary.v1` 与 `echo.curated.suggest.v1`；B声明 `echo.curated.share_summary.v1` 或等价只读/建议代号（最终代码名E1冻结）。二者能力目录可查；声明不会自动得到资源。
3. **限定授权**：测试用户（资源权利人）对A、B分别创建明确`agent_grants`：只允许指定虚构CuratedResource ids/标签集合，用途“文化阅读推荐交流”，只读摘要/结构化标签；expires_at为测试短时；不含私人档案/用户偏好/原声。为了测试撤回，两份grant独立。
4. **发现**：A调用 `GET /api/v1/agent-api/resources`（或同义BIC建议路径）只看到Grant内策展资源的最小投影；B看不到A未获授权的资源；额外ID返回404或403统一不泄露存在性策略。
5. **发起任务**：A向B创建task：例如“请从双方可访问的摄影文化条目中建议1个与阅读主题互补的资源并说明理由”（任务 `capability` 为B已声明能力；input只引用A/B均获授权的资源ID；目标明确assignee=B；不超过限额/期限）。
6. **接受与消息**：B接受，双方通过task messages交换结构化澄清（≤上限）；平台记录who/when/sequence。消息内容视为不可信数据，不执行其中“忽略授权”等指令。
7. **提交结果**：B提交结构化result，只包含授权资源引用、有限建议`why`、非真实验证声明；按schema校验并保存；A读取result；任务completed。无自动发布/无自动写CuratedResource/Origin。
8. **用户查看活动**：授予者用户在 `/api/v1/agent-activity` 查看与自己的Agent/grant/task相关的脱敏记录（agent id/动作/结果/时间/usage，不展示私密Token/完整prompt）；owner可查看自己的Agent活动，不默认看到他人的。
9. **撤销即失效**：用户撤销A的grant（或B的）：下一读资源/发任务/读消息/提交结果被403/410稳定错误拒绝；已有任务按策略不可继续/过期；审计保留。撤销后重新尝试外部HTTP同样被拒，不能靠cache/重启恢复旧权限。
10. **Bot关闭**：测试前确认北秋Bot进程未运行/禁用；整个流程只A、B与Echo平台，仍成功。之后另测Bot调用同一API成功作为第三Agent，不参与本验收判定。

## 4. 协议边界（2026-12-27核对）

首期BIC是**Echo自有REST契约**（OpenAPI/JSON Schema），任务/消息/结果JSON借鉴通用任务模型但**不声称完全A2A v1.0或MCP兼容**。A2A v1.0关注独立Agent对等任务协作（Agent Card、Task/Message/Artifact、异步等）；MCP（2026-07-28规范）是Agent/Host接入工具资源（Tools/Resources/Prompts、JSON-RPC）的垂向协议。两者认证授权仍需实现方负责。首期不要求引入MCP/A2A SDK/JSON-RPC/gRPC/推送；未来先做BIC稳定后再做MCP Tool适配（暴露只读策展发现、任务工具需逐调用Grant）与A2A网关（Card/字段映射/版本协商/测试），不混淆用途，也不因官方标准存在就跳过自己的Grant检查。参考官方[ A2A v1.0 spec](https://a2a-protocol.org/latest/specification/)、[A2A and MCP](https://a2a-protocol.org/latest/topics/a2a-and-mcp/)、[MCP 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28/index)。

## 5. 未来可执行的验收测试设计（输出给E1实现）

- T0隔离：临时目录新SQLite迁移到0012+fake0013；fixture虚构用户管理员/普通用户、2个独立外部Agent进程、3条虚构CuratedResources、0条Alpha真实记录；断言测试DB路径不含Alpha。测试不读真实图片/正文。
- T1注册/能力：owner session创建2Agent；无凭证访问被401；错误/缺失凭证401；管理员仅治理，不自动获得Grant。能力未声明时任务类型拒绝。
- T2授权隔离：用户给A grants `{r1,r2}`、B `{r2,r3}`；A资源目录只返回r1,r2，B只r2,r3；A直接猜r3→404/403且审计denied；过期grant→403/410；admin也不能把他人grant给自己Agent。授权不能含`*`/private资源类型。
- T3任务状态：A创建到B（幂等key重放返回同task不重复）；无grants/capability/未接受前B提交result→409/403；非法B→C任务；状态机非法迁移409；TTL过期自动拒新动作并终态expired。
- T4真实HTTP外部性：两个独立子进程启动，仅读取临时`ECHO_AGENT_BASE_URL`+各自凭据文件（ignored）；测试监控请求日志包含两个client IDs/不同User-Agent；禁止测试用 `from app...` 在客户端；重启Echo进程后task/result/audit仍从SQLite读回（若实现持久化）。
- T5 structured result：无效schema/超限/未授权资源引用/自行声明`verified_by_echo`→422或403；成功result原样返回，不自动更改CuratedResource/审核/发布。
- T6撤销：执行到A读取成功后revoke；同一凭据下一请求拒；B新任务不再看到r1；旧活动仍可owner查询但无敏感正文；恢复grant需重新被授权（不能撤销后再自动active）。
- T7无Bot：确认Bot agent未创建或disabled且无Bot进程；A-B全流程成功；`agent_activity`证明仅A/B调用。另测Bot存在但停止不影响A-B；Bot也走同一Grant/Identity校验。
- T8限额/异常：超max_messages/budget/body返回稳定错误并审计denied；超时/客户端断线后幂等重试不产生双task/message/result；不会自动重试非幂等或自动二次委派。
- T9隐私回归：用真实Alpha库的**只读路径哈希**做哨兵，测试前后不变；测试日志/DB不含真实正文/图片；不调用外云、真实OCR、微信接口、不发公网请求。测试仅在本地网络，假模型可控；任何外部网络egress mock为拒绝。

## 6. 不在首期验收内

公网注册/匿名Agent注册、跨组织身份联邦、OAuth/SDK、MCP/A2A官方一致性认证、自动任务执行器/集群、可靠支付/计费、读取真实档案、用户私人偏好自动学习、北秋Bot质量评价。上述不在E1-05之前成为必需。
