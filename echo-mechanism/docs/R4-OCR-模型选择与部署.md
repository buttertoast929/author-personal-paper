# R4-OCR-1A 补充 · 本地视觉模型选择与部署

日期：2026-12-20。**本轮只完成接口/代码/本地配置检查与候选方案，未安装 Ollama/LM Studio、未下载模型；真实本地视觉模型尚未运行、真实识别尚未验证、真实手写识别尚未验证。**

## 1. 方案比较（Windows 11 + RTX 5060 Laptop 8GB 专用显存）

| 维度 | Ollama（推荐） | LM Studio | 直接在 Echo 后端 venv / 通用框架（vLLM、Transformers 等） |
| --- | --- | --- | --- |
| 本机现状 | PATH、常见目录未发现；未安装 | PATH/常见目录未发现；未安装 | Echo 后端无 torch/transformers 视觉栈；无现成本地视觉模型 |
| Windows 支持 | 官方原生 Windows 应用，支持 NVIDIA/AMD GPU；Windows 10 22H2+；NVIDIA 驱动≥551.61 | 支持 Windows x64/ARM；x64 需 AVX2；建议≥16GB RAM、≥4GB 专用显存 | 可行但依赖更重；vLLM 的 Windows 支持有限，Transformers 要自己管理权重/投影/量化 |
| 本地服务接口 | 默认 `http://localhost:11434`；`/api/chat`；另有 `/v1/chat/completions` 兼容视觉输入 | `lms server start` 后本地 `http://localhost:1234/v1`（OpenAI 兼容）；支持 `/v1/chat/completions` JSON Schema 结构化输出 | 需自行实现/维护服务或进程内加载；容易把依赖/模型与 Echo 后端耦合 |
| 图片输入 | Qwen3-VL Ollama 官方模型页标记 vision；官方结构化输出含 Vision 示例（messages.images） | LM Studio 文档展示本地视觉模型/OpenAI 兼容 API；模型来自社区/目录，具体 tag/量化/许可随发布者 | 需自备处理器/权重，环环要验证 |
| 结构化输出 | 官方文档 `format` 接收 JSON Schema（本机/服务端本地推理；不能把 cloud 输出当 structured guarantees）；Echo 仍本地 Pydantic 强校验 | 官方 `/v1/chat/completions` 支持 `response_format.json_schema`；文档提醒小模型结构化能力可能有差异 | 取决于自行选模型/解码约束实现 |
| 模型/版本确定性 | 官方库 tag 可固定：`qwen3-vl:4b-instruct-q4_K_M`，registry 明示参数/量化/大小/许可 | 应用内搜索或 Hugging Face GGUF 来源多，具体量化文件名/大小/许可证需逐项核对；本机未装，无法固定一个已验证标识 | 原版 Qwen3-VL-4B-Instruct Safetensors 体积更大（原版约数十 GB 级 BF16，非 8GB 显存首选）；量化需要额外工具 |
| 部署/维护 | 安装后可后台运行；`ollama pull` 固定 tag；服务/模型可独立升级或停止；Echo 只改配置 | GUI 友好；同样独立服务，但自动化拉模型/锁定 tag 需要 lms 命令/账号流程更多 | 与 Echo 依赖/发布绑定，升级影响大，不符合“独立可替换服务层”方向 |
| 费用/许可 | Ollama 软件本身安装使用无模型 API 费用；模型页许可 Apache-2.0；硬件电力成本 | 软件/模型目录上的个别模型可能有各自许可与使用条款，要逐个确认；Qwen3-VL 原模型 Apache-2.0 | 无云 API 费用但维护/依赖成本高；许可依模型 |

**选择 Ollama 的理由**：已有 Echo Provider 抽象和 Windows 本机用户环境都适合一个隔离的 localhost 服务；Ollama 官方模型库对 Qwen3-VL 给出明确 tag、参数、量化、文件大小、许可及最低版本；其结构化输出与视觉输入有官方文档，便于受控配置。LM Studio 是合理备选，但不是本轮首装：本机未装、具体模型来源/量化名不是单一固定 tag，需要额外核验。

参考官方页面（2026-12-20 查阅）：

- Ollama Windows 安装/系统要求/模型目录：[Ollama docs · Windows](https://github.com/ollama/ollama/blob/main/docs/windows.mdx)（当前官方 docs 亦为 docs.ollama.com/windows）
- Ollama 结构化输出（含 Vision 示例）：[Structured Outputs](https://github.com/ollama/ollama/blob/main/docs/capabilities/structured-outputs.mdx)
- Ollama 视觉兼容及 Images 字段：[API OpenAI compatibility](https://github.com/ollama/ollama/blob/main/docs/api/openai-compatibility.mdx)；本实现采用原生 `/api/chat`，`messages[].images` Base64 + `format`
- Qwen3-VL Ollama 模型库（4B 候选）：[qwen3-vl:4b](https://registry.ollama.com/library/qwen3-vl:4b)、[qwen3-vl:4b-instruct-q4_K_M](https://registry.ollama.com/library/qwen3-vl:4b-instruct-q4_K_M)、[2b](https://registry.ollama.com/library/qwen3-vl:2b)、[8b](https://registry.ollama.com/library/qwen3-vl:8b)
- Qwen 原模型仓库：Qwen3-VL-4B-Instruct 的 Hugging Face model card 许可 `apache-2.0`，4B 为 Instruct/Thinking 可选；官方 GitHub：[QwenLM/Qwen3-VL](https://github.com/QwenLM/Qwen3-VL)
- LM Studio：[System Requirements](https://lmstudio.ai/docs/app/system-requirements)、[Download an LLM](https://lmstudio.ai/docs/app/basics/download-model)、[Structured Output](https://lmstudio.ai/docs/developer/openai-compat/structured-output)

## 2. 候选模型实际比较（官方 Ollama 库数字，非猜测）

| 官方 tag（Ollama） | 架构/参数量 | 量化 | 参数模型 + projector 等大小 | 对本机含义 |
| --- | --- | --- | --- | --- |
| `qwen3-vl:2b` | qwen3vl / 2.13B | Q4_K_M | **约 1.9 GB** 总文件 | 最省显存的回退；能力可能更弱，未实测 |
| `qwen3-vl:4b` | qwen3vl / 4.02B + clip 415M | Q4_K_M | 模型 2.5 GB + projector 839 MB = **约 3.3 GB** | 用户首选的 4B 级别，**推荐** |
| `qwen3-vl:4b-instruct-q4_K_M` | 同上（明确 instruct+q4_K_M tag） | Q4_K_M | **约 3.3 GB** | **具体推荐 tag**；比通用 `:4b` 名称更明确是 Instruct 量化 |
| `qwen3-vl:8b` / `:8b-instruct-q4_K_M` | qwen3vl / 8.19B + clip 576M | Q4_K_M | 模型 5.0 GB + projector 1.2 GB = **约 6.2 GB** | 位于 8GB 独显边缘：权重+projector 后仅剩约 1–2 GB（Windows 桌面/应用/上下文），**不作为首选**，未经实测不能承诺 |

来源：上述 Ollama registry 页面（查阅 2026-12-20）；页面标注 4B 需要 **Ollama 0.12.7 或更新**；模型许可页为 **Apache License 2.0**；vision 标签明确；Qwen3-VL 支持多语言 OCR/复杂场景（厂商说明，**不是本机手写准确率证据**）。Ollama 页面描述“思考/Instruct”能力，本选择使用明确的 `instruct` 量化 tag，不用云端/Thinking 变体。

不能把“Qwen3-VL-4B 在原模型 BF16 下的 GPU 需求”直接当 Ollama Q4_K_M 的实测占用；也不能把 Windows 共享显存当专用显存。推荐量化模型文件 3.3GB，但**本机运行时显存峰值尚未测量**（未下载/未安装）。

## 3. 需要所有者确认的下载建议（现在尚未执行）

推荐软件：**Ollama for Windows**（官方下载页；要求 Windows 10 22H2+，本机满足；NVIDIA 驱动 551.61+，本机 nvidia-smi 616.56 满足；不需要系统 CUDA Toolkit）。

推荐模型/准确 tag：**`qwen3-vl:4b-instruct-q4_K_M`**（不是猜测的云端模型，也不是 `glm`/`qwen3.5-ocr` 通用 OCR 模型）。

获批后的操作（本轮不执行）：

1. 从 Ollama 官方发行渠道安装 Windows 版（安装不需管理员；官方文档提示安装至少需约 4GB 空间，不改系统 PATH 由安装器按官方流程管理；本机未安装）。
2. 打开终端运行（或使用官方客户端拉取同名 tag）：

```powershell
ollama pull qwen3-vl:4b-instruct-q4_K_M
ollama ls
```

3. 模型文件约 **3.3 GB**；Ollama 安装/运行环境至少按官方文档预留约 4 GB；建议保守预留 **8–10 GB 磁盘**（安装+模型+临时/增长）。预计无模型 API 费用、无账号云端付费；本地推理仍有电力/硬件占用。模型许可 Apache-2.0。
4. 配置（后端 `.env`，只有管理员/服务器环境；前端不可传）：

```dotenv
ECHO_OCR_OLLAMA_ENABLED=true
ECHO_OCR_OLLAMA_BASE_URL=http://127.0.0.1:11434
ECHO_OCR_OLLAMA_MODEL=qwen3-vl:4b-instruct-q4_K_M
ECHO_OCR_OLLAMA_TIMEOUT_SECONDS=300
ECHO_OCR_OLLAMA_NUM_CTX=8192
ECHO_OCR_OLLAMA_NUM_PREDICT=4096
```

5. 重启新代码后端，在管理员人工校对工作台“识别引擎”中应出现“本地视觉模型（Ollama / Qwen3-VL）”。在本实现中，服务未安装/未启动或未找到该模型时，状态会明确显示不可用，不会伪造成功。Echo 只连接 `localhost/127.0.0.1/::1` 的 Ollama，拒绝其它地址；不自动下载模型。

**预计显存需求**：模型文件/投影器 3.3GB；加 KV/上下文、图像 token 和运行时开销后建议按约 4–6 GB 专用显存起步规划，8GB 独显剩余需留给桌面/浏览器（这是规划估算，不是实测保证）。先使用 8K `num_ctx`/4096 `num_predict` 是保守初值；过长文本被截断会被校验为失败而不是当成原文。

## 4. 云端适配策略（本轮没有真实调用/没有 Key）

### 4.1 Qwen：优先通用视觉模型 + JSON Schema，不把“专用 OCR”当任指令模型

核对官方资料后：

- **专用 `qwen-vl-ocr-2026-09-28`（邀测）**：官方文档要求每次请求完整传入三套**固定 Prompt**之一，工具/提示词不可任意替换；输出为结构化内容/坐标 JSON 或 Markdown。**不支持/不保证按我们的自定义 20 条手写规范 + 任意 JSON 键输出**，因此不作为默认适配。
- **专用 Qwen-OCR 系列（如 `qwen3.5-ocr`/`qwen-vl-ocr`）**：官方 OCR 文档有内置任务/默认文字提取提示词，部分模型支持 text 输入，但内置任务与固定输出模式对任意结构化指令并非统一保证；不能因为名字带 OCR 就假设可任意定制。可作为用户显式配置的备选，需以当时官方文档和实际样本验证。
- **通用视觉模型 `qwen3-vl-plus`**：阿里云“[图像与视频理解](https://help.aliyun.com/zh/model-studio/vision)”列出通用图像输入/文字识别/自定义提问；“[结构化输出](https://help.aliyun.com/zh/model-studio/qwen-structured-output.md)”明确 JSON Schema 的图像输入支持 `qwen3-vl-plus`（Chat Completions，非思考模式），并用 `response_format={"type":"json_schema","json_schema":{...,"strict":true}}` 约束结构。因此本补充把 Qwen 默认模型改为 **`qwen3-vl-plus`**，通过环境变量可覆盖；请求才附带该 Schema。
- Qwen 的 URL、Key、模型名都通过 `ECHO_OCR_QWEN_BASE_URL/API_KEY/MODEL` 受控配置，默认外部总开关仍 `false`；本轮无 Key、未调用付费 API、未验证真实响应。

官方资料：

- [阿里云百炼：图像与视频理解](https://help.aliyun.com/zh/model-studio/vision.md)
- [阿里云百炼：结构化输出](https://help.aliyun.com/zh/model-studio/qwen-structured-output.md)
- [阿里云百炼：文字提取（Qwen-OCR）](https://help.aliyun.com/zh/model-studio/qwen-vl-ocr.md)
- [阿里云百炼：文档解析（qwen-vl-ocr-2026-09-28）](https://help.aliyun.com/zh/model-studio/qwen-vl-ocr-2026-09-28.md)

### 4.2 GLM 云端复核

- 保持独立 Provider `glm`，默认 `glm-4.6v`，官方对话补全端点 `https://open.bigmodel.cn/api/paas/v4/chat/completions`（Chat Completions 图片 `image_url` URL/Base64 + text）。文档：[GLM-4.6V](https://docs.bigmodel.cn/cn/guide/models/vlm/glm-4.6v.md)。专用 `glm-ocr`（`/layout_parsing`）是另一接口/输出模式，本轮不用作通用严格 JSON 提示词模型。
- 使用同一 `mohe_handwriting_zh_v1` 规范 + Pydantic 严格校验；外部默认关闭，需配置、档案 external_ai 授权覆盖、管理员逐次确认和授权依据。它是未来交叉复核的候选，**不是已上线自动复核/自动裁决**；双模型自动运行、比较、仲裁仍是后续（D）阶段。

## 5. 统一模式对照（实现状态）

| 模式 | 实现/Provider | 本轮状态 |
| --- | --- | --- |
| A1. 本地传统 OCR | `local`（RapidOCR，上一阶段已真实验证印刷体） | 代码保留、旧测试通过；本次未重复真实验证（新 worktree 无 `.ocr-venv`，独立 venv 在旧 worktree 属本机未提交资产） |
| A2. 本地视觉模型 | `ollama`（Qwen3-VL-4B-Instruct Q4_K_M 推荐） | 接口、请求、严格校验、状态探测已实现并单元/Mock stub 测试；**真实模型未安装、真实本地 VLM 识别未验证** |
| B. 千问云端精细识别 | `qwen`（默认 `qwen3-vl-plus` + JSON Schema） | 请求构造/严格校验单测；默认关闭、无 Key、**未真实调用/未计费/未验证响应** |
| C. GLM 云端复核 | `glm`（默认 `glm-4.6v`） | 同上；默认关闭、无 Key、未真实调用；不是自动复核编排 |
| D. 双模型交叉识别 | `merge_two_texts`（逐字符合并）预留；本轮不自动调用两个模型 | **未实现自动全书双模型**；仅合并函数/人工未来流程扩展点 |

**已实现接口 ≠ 模拟验证通过 ≠ 真实模型安装 ≠ 真实模型识别通过 ≠ 真实手写验证通过。** 本次真实结论边界见 [识别质量评估](R4-OCR-识别质量评估.md) 与 [硬件适配报告](R4-OCR-硬件适配报告.md)。
