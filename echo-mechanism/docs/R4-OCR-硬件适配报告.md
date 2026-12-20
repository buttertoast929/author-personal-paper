# R4-OCR-1A 补充 · 硬件适配报告

核查日期：2026-12-20（Asia/Shanghai）
范围：只读检查本机硬件、驱动、磁盘与已有本地模型运行环境；**没有安装驱动/系统级 CUDA，没有安装 Ollama/LM Studio，没有下载模型，没有调用任何真实视觉模型或付费 API。**

## 1. 实测结果

| 项目 | 只读实测 |
| --- | --- |
| 操作系统 | Windows 11 家庭中文版，10.0.26300（Windows 10 兼容版本串 `10.0.26300`） |
| CPU | Intel Core Ultra 9 290HX Plus，24 个逻辑处理器 |
| 内存 | 约 31.4 GB 总物理内存，检查时空闲约 15.6 GB（用户口径 32 GB DDR5 6400 MT/s） |
| 独显 | NVIDIA GeForce RTX 5060 Laptop GPU |
| 独立显存（nvidia-smi） | **8151 MiB 总量 / 7192 MiB 空闲 / 708 MiB 已用**（约 8 GB 级别，不是共享 25.9 GB） |
| NVIDIA 驱动 | nvidia-smi 报告 `616.56`；WMI 驱动版本 `32.0.16.1656`，未修改 |
| 其他 GPU | Intel Graphics；另有虚拟显示适配器；未用于本次推理规划 |
| NVCC/系统级 CUDA 工具 | PATH 未找到 `nvcc`；**本方案不要求安装/更新 CUDA Toolkit**，Ollama 自带其运行依赖 |
| 磁盘 | C 盘约 **160.5 GB 空闲**（已用约 239.5 GB）；D 盘约 450.9 GB 空闲 |
| 原 Echo 环境 | 后端子目录的 `.venv` 已存在，Python 3.11.3；不改动它。R4-OCR-1A 的独立 RapidOCR `.ocr-venv` 在开发 worktree 内，不提交 Git |
| Ollama | PATH 未找到 `ollama`；常见安装目录/模型目录未发现 Ollama；未发现 `%USERPROFILE%\.ollama` |
| LM Studio/lms | PATH 未找到 `lms`/`lmstudio`；常见安装/模型目录未发现 LM Studio；未发现 `.lmstudio` 等模型目录 |
| 已有本地视觉模型 | 在已检查的 PATH、Ollama 与 LM Studio 常见目录中 **未发现** `.gguf`/`.safetensors` 等本地视觉模型；没有已可用的本地视觉模型服务 |
| 已安装 OCR 工具 | 先前只读检查未发现 Tesseract/PaddleOCR/EasyOCR 等；上一阶段仅在本开发 worktree 的 RapidOCR 独立环境做过印刷体真实识别；**不等于本机已有 Qwen3-VL 视觉模型** |

上述检查只读取系统枚举与常见目录，不扫描用户私人资料内容；没有修改驱动、显存设置、PATH、虚拟环境或已运行 R3 演示服务。nvidia-smi 的“已用”会随桌面/浏览器/其他应用波动，这里只记录检查片刻的快照，不是稳定可用下限。

## 2. 显存口径与运行空间

- 用户的提醒正确：任务管理器/Windows 可能显示“GPU 内存”约 25.9 GB（独显 8 GB + 共享系统内存），**不能把 25.9 GB 当独立显存使用**。本地模型想稳定加速应尽量全部放入约 8 GB 的专用显存。
- 检查时空闲独立显存约 **7.0 GiB**；Windows 桌面、浏览器、图像处理和其他应用仍需运行空间。建议给桌面/应用保留约 1–2 GB 余量；实际以加载时 `nvidia-smi` 为准。
- 推荐模型为 **Qwen3-VL-4B-Instruct 的 Q4_K_M 兼容量化**：Ollama registry 显示模型部分约 2.5 GB（4.02B，Q4_K_M）+ 视觉 projector 约 839 MB（415M，BF16），合计文件约 **3.3 GB**。这只是权重/模型存储大小，不等于运行峰值显存；推理时还有 KV/上下文、图像视觉 token、计算缓冲、Ollama 运行时开销。
- **保守规划（未实测的估算，不是官方硬性承诺）**：4B Q4_K_M 在 8 GB 独显上有希望以 8K `num_ctx` 级别上下文完整装入；建议初始给模型预留约 4–6 GB 显存并保留至少 1 GB 应用余量。如果出现 offload 到共享内存/速度显著下降/显存不足，应降低上下文/输出长度，回退 2B（约 1.9 GB），或等待进一步优化；不建议一开始把 8B Q4_K_M（仅权重+projector 就约 6.2 GB，剩余余量过小）作为此 8 GB 独显的首选。
- **尚未实测显存峰值**：Ollama 和模型尚未安装/下载，无法给出本机实际峰值；真实测试时用 `nvidia-smi`/Ollama 日志记录并写入评估工具，不预填数字。NPU（Intel AI Boost）目前没有被本方案用作 Ollama GPU 后端；不假设其可加速该 GGUF 模型。

## 3. 磁盘与安装占用

- 模型下载：推荐 tag 官方 registry 标称总大小 **3.3 GB**（2.5 GB 模型 + 839 MB projector，另有 license/params 模板小文件）；实际磁盘占用按 Ollama 内容寻址可能有分层/临时空间。
- Ollama Windows 官方文档：安装不需管理员，默认装在用户目录；**二进制安装至少需 4 GB 空间**，模型另算。因此推荐方案至少预留约 **8–10 GB 空闲空间**（4 GB 安装基线 + 3.3 GB 模型 + 临时/增长余量）。
- 当前 C 盘约 160.5 GB 空闲，空间足够；可通过官方支持的 `OLLAMA_MODELS` 将模型目录指到其它合适磁盘，但**本轮没有改任何环境变量或模型目录**。
- 模型不含在 Echo Git 仓库/普通备份中；它是可重新下载的运行资产，不应提交 GitHub。Echo OCR 结果仍是本机数据库受保护内容。

## 4. 兼容性判断（有依据/待验证分开）

| 问题 | 结论与依据 |
| --- | --- |
| Windows 11 + NVIDIA 能否用 Ollama？ | Ollama 官方 Windows 文档说明原生 Windows 应用支持 NVIDIA GPU；要求 Windows 10 22H2+、NVIDIA 驱动 **551.61+**。本机 Windows 11/10.0.26300、驱动616.56，**达到官方文档条件**。 |
| Qwen3-VL 模型需要什么 Ollama 版本？ | Qwen3-VL Ollama 库页面明确写 **Ollama 0.12.7+**；实际安装时必须选不低于该版本的官方发行版（本次未安装，未验证本机）。 |
| 是否真的支持图片？ | 是。Ollama 官方 Qwen3-VL 模型库标记 `vision` 并列出 `qwen3-vl:2b/4b/8b...`；官方结构化输出文档给出“Vision with structured outputs”示例，`messages[].images` + `format=<JSON Schema>`。 |
| 是否支持兼容量化？ | Ollama 官方库提供 `qwen3-vl:4b` 默认 Q4_K_M（3.3GB）以及 `qwen3-vl:4b-instruct-q4_K_M` 等明确 tag；模型为 GGUF/llama.cpp 运行栈。这里“兼容”仅指 Ollama 官方可用模型，不是对每位用户硬件性能作保证。 |
| 有无额外视觉组件？ | Ollama tag 已包含约 415M/839MB 的 CLIP 视觉 projector（页面的 projector 项）；用户无需再单独下载/安装 projector，运行 Ollama 时由服务加载。 |
| 结构化输出是否支持？ | Ollama 官方文档支持 `format` 为 JSON Schema（vision 示例同用）；Echo 会把 Pydantic schema 发给 Ollama，但仍对返回做本地严格校验，不依赖模型“自觉”。官方说明 cloud 不保证 structured outputs；我们只用本机 localhost API。 |
| RTX 5060 Laptop 在该模型上是否已验证运行？ | **未验证。** 目前无 Ollama/模型，未下载；官方条件通过和权重体积适配只是可部署依据，真实推理速度、显存峰值、黑屏/OOM 兼容性须安装后实测。 |
| 是否破坏 Echo 既有依赖？ | 不装进 Echo 后端 `.venv`；Ollama 是独立本机服务，通过 localhost HTTP 调用。Echo 不新增 torch/transformers 等深度学习依赖。 |

## 5. 基于本机硬件的选择

**推荐首选：Ollama（独立本地服务）+ `qwen3-vl:4b-instruct-q4_K_M`（Qwen3-VL-4B-Instruct 的 Q4_K_M 量化，3.3 GB）。**

理由：8 GB 专用显存下 4B Q4_K_M 比 8B（6.2GB 权重）有更充足上下文/桌面余量；比 2B 更具视觉/语言能力潜力但成本更高，先以 4B 位首选；Ollama 原生 Windows CUDA、CLI/REST 在 localhost、官方模型库有明确 tag/许可/结构化输出文档，且与 Echo Python 环境隔离。若实际 OOM/速度不合适，回退向 `qwen3-vl:2b`（1.9GB）并在评估报告记录实测。

以上是**部署建议与接口适配决策**；不代表模型已安装或已在本机跑过，也不代表中文手写质量已被验证。实际安装/下载需要所有者确认（详见模型选择与部署文档）。

## 6. 只读命令记录（复核用；均可再次只读运行）

```powershell
nvidia-smi --query-gpu=name,driver_version,memory.total,memory.free,memory.used --format=csv,noheader
Get-CimInstance Win32_OperatingSystem | Select-Object Caption,Version,TotalVisibleMemorySize
Get-CimInstance Win32_Processor | Select-Object Name,NumberOfLogicalProcessors
Get-CimInstance Win32_VideoController | Select-Object Name,DriverVersion
Get-PSDrive -PSProvider FileSystem | Select-Object Name,@{n='FreeGB';e={[math]::Round($_.Free/1GB,1)}}
Get-Command ollama,lms,lmstudio,nvidia-smi,nvcc -ErrorAction SilentlyContinue
Test-Path "$env:USERPROFILE\.ollama"
Test-Path "$env:USERPROFILE\.lmstudio"
```

没有以 `ollama pull`、`ollama run`、`lms` 或任何模型下载工具执行安装/下载。
