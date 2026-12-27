# BIC CHANGELOG

## 0.1.0-draft — 2026-12-27（E0-01，提案，未实现）

- 首建 `BIC-0.1-DRAFT`：Agent身份/能力/用户Grant/任务/结构化消息/结果/活动、CuratedResource、北秋来信。
- OpenAPI 3.1草案：现有兼容锚点5操作 + 建议30操作；Human Cookie+CSRF与Agent Bearer分离；统一错误信封 `BIC_*`、cursor分页、UTC `Z`时间、Idempotency-Key、ETag/expected_revision建议。
- 9份 JSON Schema（含common与额外的Agent结果结构）与4个完全虚构示例。
- 明确：新API/表/迁移0013均**未实现**；不声称MCP/A2A兼容；不锁微信OpenID/UnionID；不改变Alpha真实数据库或现有业务API。
- 未决：注册准入门槛/凭证TTL、Grant默认期限与撤销在途处理、Bot ownership、长期记忆同意、公网/微信生产部署与法律政策。等待小程序W0-01输出核对微信章节。

## 兼容性承诺

- `0.1.0-draft`：无兼容性承诺，仅供评审。
- 未来 `1.0.0`：兼容策略在发布前由所有者确认；破坏性变更需要新major或新路径，遵循废弃公告期。不得用草案文件覆盖已发布契约。
