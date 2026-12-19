# Alpha R1.1 · 待决策业务规则（只记录，不改变语义）

日期：2026-12-19；基线 main `5743440` + R1.1 修复分支。以下仅为现有代码/测试/浏览器实测的**当前行为**；是否调整由项目所有者/产品定位决定。本轮未修改这些产品语义，也未新增功能。

| 待决策问题 | 当前实际行为（R1.1 观察） | 证据/说明 | 需要产品决策的点 |
| --- | --- | --- | --- |
| 重新授权后是否自动恢复公开 | **条件满足时自动恢复**：撤回后再登记新的有效 entry 授权，只要仍为 approved 条目、最新版本状态 granted/partially_granted 且 `public_display=true`，且原声自身审核通过、授权有效、public、已到计划时间、active，下一次公开物化/读取会自动重新记录公开时间并恢复匿名可见。若新授权未包含 public_display，则不会恢复。 | 现有 `test_revoking_or_expiring_archive_authorization_hides_linked_public_origin` 最后重新 regrant 后断言 `publicly_visible_origin` 为 True 且 anonymous GET 200；`archive_origin_public_gate` 与 `materialize_publications` 代码；R1 曾实测撤回隐藏。 | 是否允许“权利人重新许可即自动恢复”，还是要求管理员再次确认/通知/复核；现状是自动。 |
| 授权范围缩小后关联原声如何处理 | 只以条目**最新授权版本（append-only）**判断档案闸门；新版本若仍有有效 `public_display=true`，缩小其他勾选项（如 allow_echo/推荐/下载）不会隐藏公开原声；若新版本去掉 public_display 或撤回/过期，闸门未满足，关联原声及其回声树停止公开展示（管理员仍可见）。其他 scope 目前没有逐一在消费者出口强制执行。 | `archive_origin_public_gate` 只读 latest entry authorization 且 `_permissions_out(...).public_display`；现有授权版本模型/历史列表保留旧版本。Alpha-L06。 | 缩小非公开 scope 是否应立即影响回声/推荐/下载等消费出口；是否要重新确认/通知；当前系统只硬卡公开可见范围，其他位仅登记。 |
| 条目修改后旧原声快照如何展示 | 原声正文/标题/来源/校对版本/授权依据快照**不被覆盖**（生成时点快照，仍显示原值；来源类型固定为档案条目生成）；条目更新会把条目 `review_status` 重置为 pending（关键内容变更），因此档案公开闸门立即未满足，已公开关联原声被隐藏（不静默替换成新内容）；管理员仍可查看旧原声/快照，需重新审核档案条目，且原声自身审核/授权不因此自动改为批准。 | R1 live API 曾改条目后断言 origin body/长度及 snapshot sources/授权版本不变，条目回 pending；`archive_origins.archive_origin_public_gate` 与 `archive_entries.update_entry`；R1.1 浏览器只读查看旧快照。 | 修改后是否希望自动生成新原声/提示版本关系/允许一键同步；是否要求旧原声自动下架并通知读者；现为“保留旧快照 + 档案闸门阻断公开，需重审”。 |
| 跨页来源中的一页撤回授权后如何处理 | **没有来源页级传播**：授权目标可登记 page 或 entry，但 M4 关联原声的档案闸门只查该条目最新 **entry** 授权，不查各 source page 的授权；因此单独撤回/变更某一页的 page 授权不会单独隐藏已关联跨页原声；撤回该 entry 的授权会整体隐藏所有页面来源对应原声与回声。 | `ArchiveTargetType = page | entry`（enums.py）；`archive_origin_public_gate` 只用 `_latest_entry_authorization(entry.id)`；跨页主条目两条来源按 entry 整体授权，UI 没有按来源页撤权入口。R1.1 授权页按 entry 撤回后整体404。 | 是否需要支持按页/分区粒度撤权，以及跨页条目部分撤权时如何处理（整条隐藏、部分展示、拆分原声等）。当前官方支持粒度是 entry 整体；page 授权登记不等于已对原声逐页生效。 |
| 时间胶囊到期但授权已经撤回时是否仍然受限 | **仍然受限**。公开需要同时满足原声自身条件 AND 档案统一闸门；时间到期不会绕过已撤回/过期/无 public_display 的最新档案授权。属于档案关联原声的时间胶囊回声在该原声不可公开时，其树/详情对普通用户仍不可见；管理员仍可审计。 | `publicly_visible_origin` 依次要求 active/public/approved/granted/publish_at到点 + archive gate；`archive_origin_public_gate` 始终检查最新 entry 授权；`materialize_publications` 会清除不再满足条件者的 published_at/回声公开时间。R1.1 实时创建未来胶囊为待审核并随后撤回档案授权，参与者404；未额外等待到未来时间复核，规则由统一闸门保证（将来可补一枚到期后专用测试）。 | 到期时授权已撤回是否应保持隐藏，还是应给权利人撤回更高优先（现状保留撤回=不公开）；是否需要向作者说明/通知或允许重新授权后按原计划时间立即恢复。 |

## 当前不擅自改变的相关边界

- 附件上传/下载、通知、解除关联、删除工作流仍未实现；`allow_recommendation`、`allow_download`、`external_ai`、`allow_echo` 只登记，当前未在全部消费出口强制。与本文件规则相关但不因 R1.1 改动而自动变成已支持。
- 公开闸门状态文案已在 `ArchiveOriginPreviewView` 明确提示；真正公开仍以服务端统一闸门为准，不以任何前端标签代替后端判断。
