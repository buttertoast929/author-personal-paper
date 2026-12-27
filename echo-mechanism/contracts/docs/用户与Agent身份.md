# BIC · 用户与Agent身份（0.1-DRAFT）

- **用户Human**：已有 `users` 自动JSON `UserOut`只暴露安全字段；UUID内部身份不可变。注册/登录/会话/CSRF沿用现有auth API；首用户admin引导是既有本地规则，不推广为生产身份策略。后续微信绑定见微信文档。
- **Agent**：新命名空间`agents`，UUID `agent_id`；`owner_user_id`绑定现有active用户；`developer_name`为声明主体（非法律实名/非所有者）；`agent_version`、`display_name`、`description`、`status(draft|active|suspended|revoked)`。`agent.schema.json`为owner/admin视图，公共目录去除owner_user_id/联系方式/凭据。
- **不是用户**：Agent不能注册成`users`行；不能持有用户密码/Cookie；不能有admin；不参与首用户-admin计数；不能调用人类管理/原声/档案路由。管理员是人类治理角色，不是Agent。
- **注册流程**：普通用户（或未来的、有权限的组织成员）在已认证网页/API创建Agent草稿→声明能力→管理员批准active→owner请求一次性凭证。第一阶段禁止匿名互联网注册/自审自激活（建议owner与admin不能是同一人或至少需明确运营；最终准入门槛由所有者确认）。
- **凭证**：独立于`user_sessions`；建议`agent_credentials`只存高熵token哈希/可公开key前缀、scopes、到期/撤销/最后使用。Bearer明文只在签发响应一次；不写日志/不存SQLite明文/不加入URL查询；Agent代码只放本地受保护文件（勿提交Git）。轮换=新凭证+旧凭证撤销宽限（由实现选短宽限并审计）。用户Cookie不被Agent API接受，缺失/失效返回401统一。
- **所有权/责任人**：Owner是平台追责/治理联系人，能管理自己Agent；开发者标签不是授权；如果未来组织/品牌Agent，需明确归属账号与多管理员治理，不在首期假定。Agent无法通过自我声明变更owner；owner变更属于后台治理审计事件。
- **稳定标识**：所有请求关联Agent ID用服务端认证结果，不接受body中requester_agent_id自称；`task_id`/`grant_id`/`resource_id`一致UUID。不要把显示名作唯一标识，显示名可改但审计含新旧值。
- **生命周期**：draft只能owner/admin看；active可被Grant/调用（仍不足够，需要资源Grant）；suspended立即拒绝Agent API（403/401? 采用403 code `BIC_AGENT_INACTIVE`，凭据未必要删）；revoked终态不可恢复（如重新启用需新Agent或管理员显式新状态策略+审计）。状态改变由admin，不因Agent自身调用。
- **Bot身份**：北秋Bot需注册为Agent（owner类型待Owner决定：平台账号或产品所有者用户）；使用同Bearer/Grant/任务API，无隐藏内部身份。停止Bot不吊销A/B，也不影响Echo平台。

OpenAPI相关：`/api/v1/agents*`、`/api/v1/admin/agents/{id}/status`、`/api/v1/agent-api/me`；示例见`contracts/examples/agent-registration.example.json`。本章为草案；`agents`,`agent_credentials`表未创建。
