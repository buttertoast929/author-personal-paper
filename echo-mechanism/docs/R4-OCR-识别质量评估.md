# R4-OCR-1A 补充 · 识别质量评估

日期：2026-12-20。**当前未安装真实本地视觉模型，未对任何真实模型/真实手写做准确率测试；本文件记录评估方法与当前“未测”状态，不提供虚假 CER/准确率。**

## 1. 已提供独立评估工具（不调用模型）

- 纯计算模块：`backend/app/services/ocr/evaluation.py`（标准字级编辑距离、换行/空行/标记统计、失败与电测值汇总）。
- CLI：`scripts/eval_ocr.py`。在 `echo-mechanism` 根运行（示例为本机 Python；实际可用后端 venv 的 python）：

```powershell
python scripts\eval_ocr.py --references "<虚构参考JSON目录>" --hypotheses "<Echo run JSON目录>" --telemetry "<电测JSON>" --json-out "<评估报告.json>"
```

- 参考目录：每页 `<page_id>.json` 含 `{"segments":[{"idx":1,"kind":"body","text":"..."},...]}` 或 `{"text":"..."}`。
- 假设目录：每页同名 JSON，可为 Echo `archive_ocr_runs` 输出（`structured_result`/`raw_text`/`status`）或标准 segments/text；缺文件/`status=failed|timeout` 计入 `failures`，**不会当成 CER=0**。
- `--telemetry`：可选择 JSON，映射 page_id → `{"peak_vram_mb": 数字|null, "manual_correction_seconds": 数字|null}`；没有实际电测就留空/不传，报告里为 null，禁止估算填成实测。
- CLI 只读本地 JSON 写报告；不会自动识别或自动下载模型。

## 2. 指标定义（工具实际计算）

1. **字符错误率 CER** = `(substitutions + deletions + insertions) / reference_chars`，按参考原文逐字符标准 Levenshtein；按原字符计（含标点、空行/换行；换行先统一为 `\n`，不先删空白）。`reference_chars=0` 且假设空时 CER=0；参考空而假设非空时 CER=null、insertions=多出字符数。微平均 `aggregate_cer` 用总编辑数/总参考字符，不是把各页 CER 简单平均。
2. **替换字符数**：`substitutions`（一字错认）；**遗漏字符数**：`deletions`（漏字/漏标点/漏换行）；**多出字符数**：`insertions`（多写/多标点/多换行）；`edit_distance = S+D+I`。
3. **段落与换行保留**：`newlines_reference/hypothesis`、`newline_delta`、`newline_count_preserved`、`blank_lines_reference/hypothesis`、`paragraph_separators_reference/hypothesis`（空行分隔数量）；逐页列在 `per_page`，汇总 `newline_preserved_pages`。这是格式指标，不能替代内容 CER。
4. **缺字标记数量**：假设文本实际 `▢` 字符数 `unreadable_placeholders_hypothesis`（另列参考/对照）；**存疑标记数量**：实际 `⟦…⟧` 标记数 `uncertain_markers_hypothesis`；另统计 `~~…~~` 数。工具不使用模型 `uncertain_chars/confidence` 作为这些事实值。
5. **每页识别时间**：若假设 JSON 是 Echo run 且有 `started_at/finished_at`，计算差值汇总为 `duration_seconds_total_measured`/`duration_seconds_mean_measured`；应同时记录 provider/local 首次冷启动是否包含模型加载，评估报告注明测量边界。
6. **峰值显存**：独立用 `nvidia-smi` 在推理期间采样（含加载/推理峰值），把实测值填 `peak_vram_mb`；工具只汇总 `peak_vram_mb_max_measured` 与逐页值。当前**未测**（Ollama/模型未安装）。
7. **识别失败数量**：`failures` 包括缺失假设/`failed`/`timeout`/无效参考；逐页 `status` 分类，不把失败页的缺失误认为 CER 完美。
8. **人工校对所需时间**：建议双人/同一人事先约定起止（看到预填文本→保存人工校对完成）并记录 `manual_correction_seconds`；工具汇总有值项。当前**未测**，不得填假数。
9. **模型自报 confidence**：只保存为原始模型自评（`high/medium/low/unknown`），**不能代替实际准确率**，不在报告中换算百分数或据此声称 CER 低。

评估器的算术单测 `tests/test_ocr_evaluation.py` 只证明公式/汇总正确（例如 `kitten`→`sitting` 2 替换 1 插入、CER=3/6），**不是任何模型的识别精度**。

## 3. 必需的真实/虚构样本矩阵（待所有者提供）

要得到可引用的人工写识别结论，应准备**完全虚构、无真实私人内容**的样本，并为每页提供逐字 ground truth（含标点/换行/便签/图案说明约定）：

| 类型 | 目标/重点 | 当前样本/结果 |
| --- | --- | --- |
| 正常手写 | 普通楷/行书字，短段多段 | 未提供 → 未测 |
| 连笔字 | 连笔、简写、相似字（如了/3、的/必/纳） | 未提供 → 未测 |
| 密集长文 | 多行多段、长页，易截断/漏段 | 未提供 → 未测 |
| 繁体字 | 繁体/异体/特殊用字保留 | 未提供 → 未测 |
| 中英文混合 | 英文、字母数字、符号、emoji、括号 | 未提供 → 未测 |
| 日文与韩文 | 原文保留、不翻译/规范化 | 未提供 → 未测 |
| 涂改内容 | `~~已辨认~~`、`~~▢~~` | 未提供 → 未测 |
| 便签、批注、留言 | `[便签]/[批注]/[留言]`、kind 与段落分离 | 未提供 → 未测 |
| 图画/贴纸/印章 | 客观简短描述 `[图：…]`、不臆造含义 | 未提供 → 未测 |
| 部分模糊/低质 | `▢`、`⟦候选⟧`、缺字标记统计 | 未提供 → 未测 |

**字体渲染的“假手写”禁止宣称为真实手写验证。** 上一阶段真正跑过的 RapidOCR 仅用电脑印刷字体生成的虚构中文印刷图（68 字符全部匹配、空行丢失）；它既不是手写，也不是 Qwen3-VL/本地视觉模型的结果，不能混入本表宣称通过。若本轮所有者为评估提供的仅是字体渲染/合成图，报告必须单列为“合成印刷/渲染测试”，不算手写验收。

## 4. 当前实际结果表（诚实留空）

| 项目 | 真实本地 VLM（Ollama Qwen3-VL-4B-Instruct Q4_K_M） | 千问 qwen3-vl-plus | GLM glm-4.6v |
| --- | --- | --- | --- |
| 软件/模型安装 | **未安装** | 不适用（远端） | 不适用 |
| 真实识别调用 | **未执行** | **未执行（无 Key/无授权，不产生费用）** | **未执行** |
| 真实手写 CER/S/D/I | 未测 | 未测 | 未测 |
| 换行/段落保留 | 未测 | 未测 | 未测 |
| 缺字/存疑标记数量 | 未测（仅结构单测用虚构标记） | 未测 | 未测 |
| 每页时间/峰值显存 | 未测（Ollama/模型未装） | 未测 | 未测 |
| 失败数量 | 未测 | 未测 | 未测 |
| 人工校对时间 | 未测 | 未测 | 未测 |
| 可引用结论 | 接口/请求/严格校验/Mock stub 通过；真实模型和真实手写未验证 | 适配器/请求格式单测；未真实调用 | 适配器/严格校验；未真实调用 |

**不要把 Mock、本地 stub、Qwen API 请求构造单测、RapidOCR 印刷图结果合计成“本地视觉模型真实手写识别成功”。**

## 5. 待收到测试样本/真实模型后的执行步骤

1. 所有者确认安装 Ollama + 拉取模型（见模型选择部署文档；本轮未下载）；或确认已配置 Qwen/GLM、授权与费用后另行运行。
2. 用上述矩阵准备虚构样本图片与 ground truth JSON；先小样（每类 1–3 页）评估，再考虑更全。每页独立调用，记录 provider/model/prompt_version、run id、状态/错误。
3. 运行独立 `scripts/eval_ocr.py`；另用 nvidia-smi/telemetry 记录每页峰值显存、计时和人工校对时间；报告真实失败页，不剔除失败页美化 CER。
4. 对输出质量做人工核对；特别检查：漏段/重复、空行、标点、便签/批注/留言、繁简/外语、涂改标记、图画描述、作者/日期候选没有被当审核事实、模型 JSON 截断是否被拒收。
5. 将真实结果写入新的评估记录（如 `R4-OCR-识别质量评估记录-日期.md`）并只引用实际运行数据；在无这些数据前维持本报告“未测”。
