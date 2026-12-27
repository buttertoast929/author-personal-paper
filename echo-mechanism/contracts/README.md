# Beiqiu Interface Contract（BIC）· 0.1-DRAFT

BIC是北秋产品体系（Echo平台、微信客户端、外部Agent）之间的**机器可读接口契约草案**，权威版本位于Echo仓库的 `echo-mechanism/contracts/`；小程序与Bot工作区只读消费，不各自私改契约。本目录是 **提案，不是已发布标准**，也没有改任何现有接口/业务代码/数据库。

## 状态与边界

- `BIC-0.1-DRAFT`：E0-01文档阶段产出；所有 `x-bic-status: proposed` 的HTTP操作、schema字段、表均为建议，**尚未实现、未迁移、未部署**。
- `Existing API` 仅是现有已实现API的兼容锚点；完整现有API以运行时 `/openapi.json` 与 [接口文档](../docs/06-接口文档.md) 为准。本草案不修改、不废弃旧API。
- 微信相关身份/接口在BIC-0.1仅草案：等待小程序工作区 W0-01/W1-01 输出后双向核对；不锁定OpenID映射/公众号联动。
- 所有示例为完全虚构；没有真实档案、真实用户邮箱、Token/密码。

## 目录

- `openapi/echo-api-v1-draft.yaml`：OpenAPI 3.1，自包含、可离线解析；当前35个操作，其中现有锚点5、建议新操作30；带 `x-bic-status`、Cookie+CSRF vs Agent Bearer、统一错误。
- `schemas/`：9份 Draft 2020-12 JSON Schema（common + Agent身份、能力、授权、任务、消息、结果、策展资源、来信）；相对 `$ref` 以各自 `$id` 为基准。
- `examples/`：完全虚构示例；`agent-task/result/letter` 已验证符合对应Schema，registration是请求示意不是有效期响应。
- `docs/`：接口设计原则、用户与Agent身份、Agent授权规范、外部Agent接入草案、微信客户端接入草案。

## 当前怎么验证

本机临时依赖（不在仓库）：PyYAML、jsonschema、openapi-spec-validator。验证脚本/日志保留在 `D:\Beiqiu\Evaluation\E0-01-*` 本地；Git只含契约与脱敏说明：

```
python -m pip install pyyaml jsonschema openapi-spec-validator
python contracts/scripts/validate_contracts.py  # 本轮新增的只读契约检查脚本；不导入业务服务、不连接数据库
```

验证内容：YAML可解析→OpenAPI3.1元校验→所有本地 $ref 可解析；8份JSON文件为Draft202012合法schema且其跨文件 `$id` registry可解析；示例JSON parse/Schema校验。**这不等同于提议API已实现/OAuth安全已验收。**

## 版本/兼容/废弃摘录

- 现有 `/api/v1` 路由/请求/响应不改；新建议统一在 `/api/v1/agent-*`、`/api/v1/agents`、`/api/v1/admin/agents` 命名空间，避免与现有冲突。
- 添加可选字段/新枚举值须评审是否向后兼容；删除、改含义、必填变严格→新主版本或新路径/协商版本。BIC-0.1 draft可被取代，不承诺兼容冻结。
- 已发布版本废弃须公告、Deprecation/Sunset header、至少180天迁移期（未来政策建议）、双写/适配测试；不得静默关闭旧API。草案阶段无废弃项。
- 新Agent API成功直接返回领域对象/list envelope；失败统一错误信封 `BIC_<CODE>`。现有API保留FastAPI原有 `detail` 形状，不强制套新信封。
