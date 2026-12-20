# R4-OCR-1A 补充 · 模型数据结构与旧墨河适配

日期：2026-12-20。本文件规定 `mohe_handwriting_zh_v1` 的 Pydantic 结果、数据库追加字段、旧墨河 blocks 映射及导出。与前一阶段 [R4-OCR-识别结果数据规范](R4-OCR-识别结果数据规范.md) 一起阅读；本补充把 schema 版本推进到 `0011_ocr_structured_result`。

## 1. Pydantic 数据模型（正式校验）

位置：`backend/app/services/ocr/mohe_handwriting.py`。

```python
class MoheSegment(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    idx: int  # ≥1；模型验证器要求每项严格按位置 1..N
    kind: Literal["body", "title", "note", "comment", "message", "image"]
    text: str  # 原文，可包含多行/空行；不得丢换行或重排

class MoheHandwritingResult(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    page_id: str
    page_type: Literal["text", "mixed", "image", "blank"]
    segments: list[MoheSegment]
    author_guess: str | None
    date_guess: str | None
    date_raw: str | None
    date_precision: Literal["day", "month", "year", "unknown"]
    confidence: Literal["high", "medium", "low", "unknown"]  # 仅模型自评
    uncertain_chars: int  # ≥0，自报估计
    issues: list[str]
```

所有字段**必填**（可空字段显式 null），额外字段拒绝；JSON 只允许纯对象（无 Markdown fence/前后解释）。`strict=True` 使 `"0"` 不能冒充整数 0。严格的逐层错误分类见 [墨河手写转录规范](R4-OCR-墨河手写转录规范.md)。

`validate_mohe_model_output` 还检查：

- JSON 有效且顶层对象；
- 缺失/额外字段（`model_missing_fields`/`model_unexpected_fields`）；
- 返回 `page_id` 必须完全等于当前请求编号，否则 `model_page_id_mismatch`，整条 run 失败，不自动关联别的页；
- 段序：每项 idx 必须等于 1-based 位置（否则 `model_segment_order_invalid`）；
- `finish_reason`/`done_reason` 为 length 等 → `model_output_truncated`（截断不接受）；
- Pydantic 结构/类型/枚举失败 → `model_schema_invalid`。

## 2. `structured_result` 的存储与 API

新迁移 `backend/alembic/versions/0011_ocr_structured_result.py`（down_revision=`0010_archive_ocr_runs`）在 `archive_ocr_runs` 增加可空 JSON 字段 `structured_result`。`CURRENT_SCHEMA_REVISION="0011_ocr_structured_result"`。

- 成功且通过严格校验的 VLM run：`structured_result = MoheHandwritingResult.model_dump(mode="json")`；`raw_text` = `transcription_text(result)`（各 segment.text 用 `\n\n` 连接，段内原文/换行完整保留）；`blocks` = 旧兼容行级映射；`uncertain_marks` = 从 raw_text 提取的 `⟦…⟧`/`▢` 提示；`confidence`（数值列）= **null**（模型自评只在 `structured_result.confidence` 字符串）。`prompt_version="mohe_handwriting_zh_v1"`。
- 失败/截断/非法 JSON/错误 page_id：`status=failed`、`error_type=...`、`raw_text=""`、`blocks=null`、`structured_result=null`、`confidence=null`；`raw_response` 保留受保护的完整诊断响应（Ollama 原始 HTTP JSON 或 Qwen/GLM 包装后的 provider/model/finish_reason/response），供管理员排查，不当作成功正文。
- `raw_response` 是否包含非成功模型输出：是，作为受保护诊断；不写普通日志/不自动进入人工校对编辑器/不公开。`archive_ocr_runs` 其它字段（provider/model/prompt/来源图片 UUID+SHA/时间/version_no）继续沿用。
- API `GET .../ocr/runs`、工作台 `ocr_runs`、`page.ocr_current` 均返回 `structured_result`；受保护管理员可见。前端仅把 `structured_result.confidence` 标为“主观自评，不是真实 OCR 准确率百分比”，不换算为百分数/数值准确率。
- 不新增表/磁盘目录；R2 SQLite 在线备份自动包含新 JSON 列；旧 run 该列为 null（兼容），旧人工 Revision 关联列 `source_ocr_run_id` 不变。

`OcrProviderOutput`/`ArchiveOcrRunOut` 还新增 `structured_result: dict[str,Any] | null`；旧 RapidOCR `local` 保留 line-level raw_text/blocks 行为，不造结构化结果。

## 3. 旧墨河格式兼容：问题与正确映射

### 3.1 旧程序的真实假设（已审查）

- 墨河 `import_pages.py` 的 `build_page(page_id,image_name,rows,size,meta,source="import")` 对每个 row 构造一个 block：`id=b{i+1}`，用 `strip_bboxes` 生成整页等分横带并设 `bbox_approx=True`；`merged_text="\n".join(row.merged)`。
- `normalize_json` 优先识别 `blocks` 等列表，构造行级 `rows`；若输入 `merged_text` 是 string 则最后覆盖成原 `merged_text`。
- 旧 `pipeline.load_record` 明确用 `nonempty_lines(final_text)[i]` 去对应 `blocks[i]`（`merged` 也来自 `b.get("text")`）。**若把包含多行/空行的 VLM segment 直接当一个 block，旧逻辑 `nonempty_lines` 的行数会多于 block 数，后面的行/区块关联错位。**
- 旧 `merge_two` 用空行过滤后的行序列 + `merge_line` 字符级对齐；`merge_line` 把不同字写 `⟦左/右⟧`/删 `⟦左/⟧`/插 `⟦/右⟧`。本补充的 `normalization.merge_line`/`merge_two_texts` 已按此原始语义移植并测试（未来双模型用；本轮不自动运行双模型）。

### 3.2 新适配器（`to_mohe_page_json_from_structured`）

输入为已通过 Pydantic 的 `MoheHandwritingResult`，输出具有旧字段的 page JSON：

```json
{
  "page_id": "<当前页编号>",
  "image": "<选中图片显示名>",
  "source": "echo-ocr:<provider>:<model>",
  "blocks": [
    {
      "id": "s1-l1",
      "text": "首行原文（非空行）",
      "segment_idx": 1,
      "segment_kind": "body",
      "segment_line_index": 1,
      "segment_line_count": 4
    }
  ],
  "merged_text": "第一段首行……\n\n……完整原文……",
  "segments": [{"idx": 1, "kind": "body", "text": "首行原文（非空行）\n\n……完整原文……"}],
  "segment_mapping": "segment-line-v1",
  "meta": {
    "echo_ocr_run_id": "<uuid>",
    "provider": "ollama", "model": "qwen3-vl:4b-instruct-q4_K_M",
    "model_version": null, "prompt_version": "mohe_handwriting_zh_v1",
    "model_page_type": "mixed",
    "coordinate_status": "model_returned_no_coordinates",
    "model_candidates": {
      "author_guess": null, "date_guess": null, "date_raw": null,
      "date_precision": "unknown", "confidence_self_report": "unknown",
      "uncertain_chars": 0, "issues": []
    }
  }
}
```

（上面只是结构示例，不是真实私人正文或真实识别结果。）

映射规则：

1. **完整 `segments` 原样保留**：idx、kind、text（多行、空行、原文标点/标记/emoji/繁体等）在 top-level `segments` 和 Echo `structured_result` 中不删减、不重排。`merged_text` 为完整转录，保留段内换行及段间 `\n\n`；不以 `splitlines()` 丢空行。
2. **旧兼容 `blocks` 为行级映射**：遍历每个 segment 的 `text.split("\n")`，只对 `line.strip()` 非空的行建 block；按原顺序保存原文该行（不 strip 原文）；额外字段固定保留 `segment_idx`、`segment_kind`、`segment_line_index`（1-based 包含空行的行位）、`segment_line_count`（含空行总行数）。block `id` 如 `s1-l1` 不冒充旧 b 编号。
3. **对齐保证**：`[b["text"] for b in blocks] == [line for line in merged_text.split("\n") if line.strip()]`，因此旧 `pipeline.load_record` 的 `nonempty_lines(merged_text)[i] ↔ blocks[i]` 仍然正确；空行在原 `segments` 和 `merged_text` 中保留，不被丢弃，但旧行级 blocks 自然没有“空 block”。旧程序如仍走其 `normalize_json`，它会创建自己的 `bbox_approx=True` 近似横带；**我们的导出 block 本身不包含 bbox/bbox_approx/points/conf**，不把近似坐标伪装真实检测坐标。
4. **模型候选分离**：`author_guess/date_guess/date_raw/date_precision/confidence_self_report/uncertain_chars/issues` 只在 `meta.model_candidates`（及 `structured_result`）中；不写 `meta.author/date`，不修改 `ArchivePage` 的 `author/date/authorization/review/visibility` 等已审核档案元数据，不自动创建作者/日期/审核结论。`confidence_self_report` 是模型自评字符串，不是真实准确率；Echo 数值 `confidence=null`。
5. **来源可追溯**：`source=echo-ocr:<provider>:<model>`，`meta.echo_ocr_run_id`，provider/model/model_version/prompt_version，与 `archive_ocr_runs` 的输入 UUID+SHA、version_no 可关联；不包含真实私人路径，模型也不能决定导出路径/文件名。
6. 旧墨河 `import_pages.normalize_json` 可读取 `blocks`、`merged_text`、`page_id`、`image`、`source`、`meta`；额外 `segments`/`segment_mapping` 对旧工具不造成结构破坏（旧 normalize_json 取 blocks 优先；旧 app 不认识的字段保留在原 JSON 中）。**本轮未实际把真实数据回写墨河目录**，导出是只读 API/JSON 数据。

### 3.3 与前一阶段 `to_mohe_page_json` 区别

- 旧的 `to_mohe_page_json`（RapidOCR/本地传统 OCR）保持原样：它本身 blocks 是本地检测行（真实 points/bbox/score，已存在时），使用原字段；新的结构化 exporter 仅在 `archive_ocr_runs.structured_result` 非空时由 service 分派。
- 新 VLM blocks 不复制/伪造 RapidOCR 的坐标/分数；`confidence` 字段为 null，自评在候选 metadata。两者通过 provider/model/structured_result 区分，不混淆。

## 4. 双模型合并数据模型预留

当前未启用 D 自动双模型；现有 `merge_line`/`merge_two_texts` 已按旧墨河字符级逻辑移植（相同字保留、不同 `⟦左/右⟧`、缺一侧 `⟦/右⟧`/`⟦左/⟧`，删/插整行用 `⟦行⟧`；旧逻辑不把空行纳入行对齐）。未来若启用 D，应新增独立 run/批次保存 A/B 原始模型结果和 merged 结果、模型/提示词/输入标识；不能覆盖 A/B raw 或把合并结果冒充某一模型原文。当前 API/UI 只执行管理员选的单 Provider。

## 5. 迁移/验证

- `0011_ocr_structured_result` 仅增加 JSON 可空列；升级/降级会自动回退；备份还原包含新列/结构化数据（原备份测试继续通过）。
- 新增测试覆盖：严格 Pydantic（缺字段/多字段/错 page_id/段序/类型/截断）；`segments` 多行/空行→blocks 与旧 `nonempty_lines` 一一对应；导出候选分离与无 bbox；Ollama 请求 schema、loopback 限制；Qwen 请求 `response_format`+严格响应；API 存 `structured_result` 与错误 page_id 失败保留旧 current；评估器 CER 算术。
