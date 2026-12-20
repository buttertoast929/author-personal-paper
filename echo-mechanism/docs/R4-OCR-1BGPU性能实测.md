# R4-OCR-1B · GPU 性能实测

日期：2026-12-20。实测对象：本机 NVIDIA GeForce RTX 5060 Laptop GPU（nvidia-smi 总量 **8151 MiB** 专用显存）、Ollama v0.40.25、`qwen3-vl:4b-instruct-q4_K_M`，配置 `num_ctx=8192`、`num_predict=4096`、`temperature=0`。全部为真实本机推理；不是 Stub/Mock。

## 1. 采集方法

- `nvidia-smi --query-gpu=name,driver_version,memory.total,memory.free,memory.used,utilization.gpu,temperature.gpu --format=csv,noheader,nounits`。
- 每次真实请求用并发 Python 线程每 **0.2 秒**采样一次；记录采样数量/首末值/峰值。**这是采样峰值，不是硬件计数器连续积分，真实瞬时峰值可能略高于采样值。**
- 系统内存用 Windows `GlobalMemoryStatusEx` 同步采样；总物理内存约31.4GB。
- 在每次请求前、请求后/后空闲态读取 `ollama ps` 与 `/api/ps`；确认模型实际运行设备。
- 请求墙钟时间从数据库 run `started_at/finished_at`（UTC）计算；Ollama 的 `total_duration/load_duration/prompt_eval_duration/eval_duration` 从真实响应读取（纳秒）；token 数为真实响应 `prompt_eval_count/eval_count`。
- 所有测试期间没有其他主动高负载任务；桌面、旧 R3 服务、Edge headless 等共享机器基线均计入总 GPU 使用，故“总已用显存”不是纯模型显存。模型实际约 4.4 GB（`ollama ps`）见 `size_vram`。

## 2. 实际测量表

| 阶段 | 墙钟耗时 | Ollama total_duration | load_duration | prompt tokens / prompt_eval | eval tokens / eval_duration | GPU已用起始→峰值→结束（MiB） | 空闲显存最低（MiB） | GPU利用率 max / mean | 系统内存使用峰值（MB） |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 首次程序/模型加载 + 文本请求（“请只回复两个字：你好”） | **44.078 s** | 44.077 s | **30.071 s** | 15 / 9.393 s | 2 / 4.610 s | 1569→**6597**→6597 | 1303 | 25% / 6.94% | 18423.8 |
| **首次图片 OCR · A页（先 `ollama stop` 再浏览器点击，重启加载权重）** | **37.305 s**（A v1） | 37.289 s | 3.336 s | 2613 / 29.360 s | 303 / 4.564 s | 1592→**6803**→6782 | 1097 | **99%** / 17.96% | 18697.2 |
| 后续同页重新识别 · A v2（已加载） | **4.596 s** | 4.573 s | 0.012 s | 2613 / 0.083 s | 303 / 4.450 s | 6793→**6808**→6758 | 1092 | 97% / 48.65% | 18578.3 |
| 复杂排版 B页 · 第一次（已加载） | **6.985 s** | 6.982 s | 0.010 s | 3013 / 1.447 s | 360 / 5.304 s | 6726→**6811**→6788 | 1089 | 100% / 53.98% | 18946.8 |
| 模拟手写字体 C页 · 第一次（已加载） | **4.797 s** | 4.775 s | 0.010 s | 2843 / 1.289 s | 225 / 3.319 s | 6756→**6828**→6801 | **1072** | 100% / 48.62% | 19275.8 |

采样样本数：首次文本166个；A v1 168个；A v2 37个；B 50个；C 37个（每个约0.2秒间隔；采样线程受 nvidia-smi 调度影响实际间隔略大于0.2s）。

**整体采样显存峰值：`6828 MiB`（C页热识别期间；三次浏览器 OCR 中最高）**；实验期间所有 GPU 活跃占用最高观察值。最低空闲显存 `1072 MiB`。A v1 冷识别时的峰值 6803 MiB，空闲最低1097 MiB。空闲基线（模型未加载，文本测试前）已用1569 MiB、空闲6331 MiB；`ollama stop` 后已用1575 MiB、空闲6325 MiB（桌面/浏览器基线会波动）。

## 3. 模型实际运行位置与 GPU 验证

文本测试后的 `/api/ps`：

```json
{
  "name": "qwen3-vl:4b-instruct-q4_K_M",
  "size": 4351915458,
  "size_vram": 4351915458,
  "context_length": 8192,
  "runner": "llamacpp"
}
```

`ollama ps` 在 A v1 后实际输出：

```text
NAME                           ID              SIZE      PROCESSOR    CONTEXT    RUNNER    UNTIL
qwen3-vl:4b-instruct-q4_K_M    84f7ed8042fa    4.4 GB    100% GPU     8192       llamacpp  ...
```

结论：**模型全部层在 GPU 运行（100% GPU；size_vram==size，均为4,351,915,458 bytes ≈4.05 GiB / 4.35 GB）；没有 CPU-only 或部分 CPU offload 迹象。** GPU 内存从空闲~1.57 GiB升到~6.6-6.8 GiB，与模型 ~4.4 GB运行时占用+桌面基线一致。独显总8151 MiB，不能把共享25.9GB算作显存。

## 4. 冷/热耗时解释

- 第一次 **模型进程加载**（文本请求）`load_duration=30.071s`，总墙钟44.078s；包含首次加载 Ollama 运行库/驱动内核/模型与视觉投影器、处理文本请求。这不是 OCR 准确率指标。
- 通过 `ollama stop` 明确卸载后，第一次真实图片 OCR（A v1）总墙钟 **37.305s**，其中 Ollama `load_duration=3.336s`，主要时间（`prompt_eval_duration=29.360s`）在首次图片前向处理/视觉编码；因为驱动/模型文件刚刚加载过，重载仅3.3s，**不能把30.071s与3.336s混为同一个“首次”指标**。这里分开报告。
- 模型已加载后的完整真实 OCR 墙钟：A v2 **4.596s**、B **6.985s**、C **4.797s**（均值5.459s，总16.378s）；这些是 8121 浏览器/ Echo 单页 HTTP 全链路实际时间，含少量网络/解析/DB写入；Ollama 内部 total_duration 见上表，约快0.01–0.02s。Web 工作台显示/预填响应完成约在各自请求结束后不久。
- B 比 A/C 慢与其页更复杂、输出/输入视觉token更多（prompt3013/eval360）一致；单样品不能外推普遍速度或 SLA，也不代表真实手写速度。

## 5. 资源压力与调整

- 没有出现 OOM、超时或模型回退到 CPU；不需要降低上下文或下载 2B 回退。未修改 `num_ctx=8192` / `num_predict=4096` / temperature0。
- 峰值后仍有约1.05 GiB空闲独显（最低观察1072 MiB）；同时运行 Edge headless/旧进程/桌面存在，不保证在打开大型游戏、视频编辑或并发多模型时仍充足。建议一次只跑一个本地视觉识别任务；避免同时加载其他大模型。
- 模型实际运行时内存占用约4.4GB（含上下文）；`ollama ps`的4.4GB不是磁盘模型3.3GB，模型/显卡内存不要混写。系统内存使用峰值最高约19275.8 MB（总31.4GB），无内存压力失败。
- **未测试**：并发请求、长上下文极限、更多页吞吐、连续运行热稳定/降频、其他硬件/驱动；上述数据是本次三页/一小段采样，不是性能承诺。
