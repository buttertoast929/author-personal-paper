# R4-OCR-1A · 隐私与费用说明

日期：2026-12-20。原则：**本地 OCR 与外部 AI 处理严格区分；默认只本地、不向外部发送图片；外部调用默认关闭且需要逐次确认。**

> **补充任务更新**：新增 Ollama 本地视觉模型（仅回环地址、未安装/未下载模型，真实调用未验证）；新的结构化提示词为 `mohe_handwriting_zh_v1`，Qwen 默认 `qwen3-vl-plus`；外部默认关闭/无 Key/未计费的边界不变。详见 [模型选择与部署](R4-OCR-模型选择与部署.md) 与 [识别质量评估](R4-OCR-识别质量评估.md)。

## 1. 本地 OCR（默认路径）

- Provider `local` 在 Echo 后端进程之外启动**固定入口** `backend/app/services/ocr/local_worker.py`，使用独立 `backend/.ocr-venv` 的 Python，读取所选受保护图片（整页/原图/分区），CPU 推理，返回 stdout JSON。**不发送网络请求**，不把图片/文字交给 Qwen/GLM 或其他第三方。
- 源码无任何外发；模型随 wheel 提供，venv 内实际为 `PP-OCRv6_det_small`、`PP-OCRv6_rec_small`、`ch_ppocr_mobile_v2.0_cls_mobile`。本地 worker 只接受 `--image` 单路径；Echo 的 API 不允许网页提交任意程序路径/命令，固定 worker 由代码确定。该 worker 不写除 stdout/stderr 外的文件。
- 权限：人工校对/OCR API 仍仅管理员；图片访问沿用受保护 `archive_files` 存储和 `archive_file_path` 路径越界检查，档案默认私有。管理员是内部数字化处理的操作者；本轮没有新增独立权限位，也不因为 `public_display=true` 而允许外部发送。若所有者要求本地 OCR 还必须逐页检查 `digital_save` 授权，应作为后续独立权限规则评审，不要把它误说成当前已有的逐页闸门。
- 本地运行不产生模型 API 费用；只有机器算力/能耗成本。但它不等同于手写效果已验收：本机真实验证是虚构印刷体；手写需另取样评测。

## 2. 外部 Qwen / GLM（默认关闭，本轮未实际调用）

### 2.1 默认状态

- `ECHO_OCR_ENABLE_EXTERNAL` 默认 `false`；Qwen/GLM 的 API Key 默认未配置，本机也未设置。Provider 状态里 `is_external=true`、`costs_may_apply=true`、`requires_confirmation=true`、`requires_external_basis=true`；默认 `available=false`，原因是“外部 OCR 默认关闭”。
- 未指定 provider 时只选 `local`，**不会自动回退外部**。外部必须由管理员显式选择并逐次操作。
- 本轮没有任何真实付费 API 请求；自动化测试中任何外部网络调用都被 monkeypatch 成断言失败；外部 Provider 仅验证配置/请求构造与拒绝路径，未把模拟响应冒充真实 Qwen/GLM 质量结果。

### 2.2 四道闸门（全部满足才可发送）

1. **配置闸门**：管理员在后端环境设置 `ECHO_OCR_ENABLE_EXTERNAL=true`、对应 `ECHO_OCR_QWEN_API_KEY`/`ECHO_OCR_GLM_API_KEY`、端点/模型。配置只在服务器受控环境，前端不可读 Key。
2. **明确用户确认**：识别请求 `external_confirmed=true`，且 UI 要求管理员填写本次 `external_processing_basis`（非空、最多1000字，随 run 保存作审计）；未确认→403、未给依据→422，不发送图片。
3. **档案授权闸门**：发送前调用 `ensure_external_processing_authorized`，只看最新版且仍有效的既有档案授权（`granted` 或 `partially_granted`；到期会被 `refresh_expired_authorizations` 转为 expired），必须 `external_ai=true`：
   - 本页关联了内容条目时：**所有引用本页的条目**都要有最新有效 `external_ai` 授权；整页识别检查所有引用本页的条目；分区识别检查引用本页且 `region_file_id` 为空（整页来源）或等于该分区的条目。**一位作者授权不够；缺任一条 → 403，不发送图片、不写 run。**
   - 本页没有内容条目时：要求最新有效的**页级 `external_ai` 授权**。
   - 公开展示 `public_display`、内部查看、下载、生成原声等权限都不等于 `external_ai`；上游 `auth_level`/manifest 授权标签也不构成本系统授权。拒绝细节不包含图片/正文。
4. **范围闸门**：发送的是本次选中的受保护图片（整页或分区），不自动发整批、不自动发其他页；实际请求中只有该图片 Base64 和提示词/模型名，不包含其他页正文或用户身份。

访问有效期/撤回授权时，后端每次外部调用都会刷新并读最新授权；变更授权后立即影响后续请求。

### 2.3 外部传输与第三方

- 补充任务后的结构化 VLM 请求为图片 Base64 data URL + `mohe_handwriting_zh_v1` 提示词；Qwen 默认 `qwen3-vl-plus`（带 JSON Schema response_format）、GLM 默认 `glm-4.6v`，模型/地址仅由管理员后端环境配置；详见 [模型选择与部署](R4-OCR-模型选择与部署.md) 的官方链接；使用前应由所有者确认最新官方条款/数据地域/隐私政策。
- 端点/模型仅后端环境配置可覆盖，不信任客户端传来的 URL/命令。图片离开本机后受第三方服务条款约束；本轮没有签署/验证第三方数据处理协议。若资料包含未授权作者/其他人内容，即使部分作者同意也不得整页外发，授权闸门会要求所有引用条目外部 AI 权限；无法建立条目/授权覆盖时不要用外部 Provider。
- 外部 Provider 返回的 `raw_response`（含模型原始响应）与 `raw_text` 一样是受保护数据，存本机 SQLite 并随 R2 数据库备份加密/保管范围走；不写入普通日志，不在公开摘要/原声/条目自动展示。

## 3. API Key 与受保护数据

- Key 只存在后端受控环境/配置（`.env` 被 gitignore；`.env.example` 无真实值）；Settings 字段 `repr=False`，Provider 状态 DTO 不含 Key；报错只写 HTTP 状态，不写请求头/响应正文；HTTP 网络错误不输出 Key。
- **不返回前端**（API/模板均只输出状态/模型名/reason）；**不写入数据库识别正文/schema**；**不提交 GitHub**；**不写入普通日志或备份报告**。
- `raw_text`、`raw_response`、`blocks`、`uncertain_marks`、`external_processing_basis` 属受保护档案数据，只有已认证管理员能通过受保护 API 查看；不是公开字段，不进入池/公开摘要。
- 备份：OCR 正文存在新增表 `archive_ocr_runs`，R2 SQLite 备份自动包含；备份文件和档案图片目录按现有敏感级别保管，不提交 Git。环境变量/Key 不属于数据库备份内容。
- 本轮没有自动删除/保留期限控制；所有识别版本（含失败记录）默认保留供审计。所有者如需保留期限/删除策略，应另行明确设计（不得静默删除首次原文）。
- 自动日志只写 Provider key/通用错误，不写 OCR 正文、提示词内容、图片 Base64、`raw_response` 或 Key。仍需检查第三方/stderr 日志的部署访问控制。

## 4. 费用

- **本地 RapidOCR**：无模型 API 费用；有 CPU/磁盘/安装成本。真实本地运行约 2.1 秒/张（1280×520 虚构印刷图，本机 CPU）；不是性能 SLA。
- **Qwen/GLM**：可能按 token/图片计费；Provider 状态 `costs_may_apply=true`，UI 外部选中时明确“可能产生费用”。本轮**未调用真实 API、未产生模型费用、未验证具体价格或预算上限**。使用前请按官方价格页/控制台确认，不要以本文档默认模型作为永久价格承诺。
- 费用闸门靠管理员确认，不是财务硬限制：没有实时余额查询/精确费用估算/硬性预算切断。超时或网络断开时外部服务可能已处理并计费（客户端超时≠第三方未扣费）。
- 不会自动重试外部调用；超时/失败历史保留，重试必须管理员再次明确点击/确认，避免循环扣费。没有自动双模型全书识别/复杂路由。

## 5. 本轮验证边界

- 自动化测试只使用完全虚构图片/文本/Mock 或本地 CPU 模型；未上传真实私人图片到外部、未调用付费 API。
- 外部 Provider 已测试：默认关闭、无确认拒绝、无授权拒绝、未知 Provider/任意命令字符串拒绝；**没有测试真实 Qwen/GLM 成功响应或质量**，因为没有 Key/授权且不应付费调用。将来若配置真实 Key，应先另行获得所有者明确授权并在虚构样本上验收。
- 真实本地验证只用完全虚构印刷体图，不是真实10页，也不代表中文手写准确率。
