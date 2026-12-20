# R4-OCR-1C · 提示词/Schema 实验记录

日期：2026-12-20。模型固定为本地 Ollama v0.40.25 / `qwen3-vl:4b-instruct-q4_K_M`；`temperature=0`，`num_ctx=8192`，`num_predict=4096`，`stream=false`，原生 `/api/chat`，图片 Base64。全部提示词只写被gitignore的测试目录 `data/ocr1c-zones/prompts/`，**未改生产提示词或业务代码**。同图/同模型的完整19个条件见 [分区识别对照报告](R4-OCR-1C分区识别对照报告.md)。

## 1. 固定基线与公用结构

- **P0 生产基线提示**：直接调用合并代码的 `render_mohe_prompt("MOHE-HANDWRITING-001")`，渲染后2460字符；来源 `mohe_handwriting_zh_v1`（20条墨河规范+完整输出Shape+page_id注入）。**未修改**。生产Schema为 `MoheHandwritingResult` 严格 Pydantic（字段 page_id、page_type、segments、author_guess、date_guess、date_raw、date_precision、confidence、uncertain_chars、issues；kind可为 body/title/note/comment/message/image）。
- A整页基线、B0/C0/D0/E0、D3的裁剪对照都使用 **P0原提示+生产Schema**；B1/C1/D4/E1使用P0后追加指定区域提示，Schema不变。
- 对 D 的扩展Schema仅用于实验：`StrikeExperimentResult` 继承生产结果模型，额外要求布尔 `has_strike`；未写入应用代码。C3/C4/D6/D7/D8 后又尝试任务最小 Schema（只含允许字段），以判断输出结构能否强制正确字段；同样只在实验脚本里。
- 页面ID均为 `"MOHE-HANDWRITING-001"`。区域裁剪坐标是操作者显式标注（非模型生成），见报告和 ignored `manual_regions.json`。任务参考由原标准派生；原标准不改。

## 2. 第一轮：按所有者给出的区域约束给 P0 追加提示

在 `base_production_rendered.txt` 原样后追加，完整提示保存为 `*_region_full.txt`。追加文字如下（逐条，未改词）。

### 2.1 主体正文（B1）

```text
只转录当前裁剪区域中实际可见的正文。
不要处理裁剪范围外的内容。
不要把无法看到的内容补到输出中。
保留原始段落和换行。
```

### 2.2 批注（C1）

```text
当前图片只包含一个批注或旁注区域。
只转录该区域内的文字。
输出 kind=annotation 或 comment。
不得把批注当作主体正文。
如果不可识别，使用规定的▢或⟦候选⟧。
不要因为区域很小而返回空正文，除非确实无法辨认。
```

### 2.3 划改（D1/D2）

```text
检查当前区域是否存在被线条划掉的文字。
能辨认的划改内容必须使用：
~~被划掉的文字~~

不能辨认的划改内容使用：
~~▢~~

不要把已经划掉且仍可见的文字当作正常正文。
如果没有划改，明确返回 has_strike=false。
```

第一次用此提示的两种Schema：D1=生产Schema（无has_strike字段，用于文本对照），D2=扩展has_strike的生产Schema。紧裁输入为185×80。后续增加到整行的D4/D5仍用原词不变。

### 2.4 图画（E1）

```text
当前图片只用于描述实际可见的图画或贴纸。
只返回简短、客观的描述。
格式：
[图：一个房子]

不要描述门、窗、地基等不必要细节，
除非这些细节是页面整理要求的一部分。
不得推测图画含义、人物身份或情绪。
输出 kind=image。
```

该提示中的 `[图：一个房子]` 是所有者指定格式示例；实际目标与示例恰好相同。E1用原生产Schema即可，不需要改变Schema。

## 3. 第二轮：针对第一轮失败的原因做澄清与上下文对照

第一轮观察：

- B1与B0输出逐字相同，说明正文提示没改变结果；不需继续盲目改写。
- C1读到正确的“这是批注”，但用了 `【】`、中间换行和末尾`.`，且 kind=body；C0原提示读成“鱼是拖住”。
- D1/D2紧裁全是无关3字，D2的has_strike=false。
- E1已经精确命中；不再变。

### 3.1 C2：批注结构澄清（仍用生产Schema）

在C1提示后追加，仍不提供具体批注内容：

```text
补充输出要求（仅澄清结构与格式，不增加内容提示）：
本次仍使用生产 MoheHandwritingResult 的 JSON Schema；该 Schema 的 kind 枚举包含 comment、不含 annotation，请输出 kind="comment"，绝对不要写 kind="body"。
text 必须以半角方括号加“批注”的形式“[批注]”开头，随后接逐字转录的文字；不要用【】替代 [批注]，不要拆成标题，也不要省略这个前缀。
```

输出 `[批注] [直是] [批注]`，kind 成功变成 `comment`，但文字更差/重复。说明提示对“输出形状”有效，对内容稳定性有害。

### 3.2 划改整行上下文（D3/D4/D5）

紧裁的边界只剩局部字和线段，不能说明是删除线还是普通笔画。新人工框改为同一划改句整行 `[260,350,1110,420)`。

- D3 =原生产提示+P0/生产Schema。
- D4 =所有者划改提示（同2.3全文）/生产Schema。
- D5 =所有者划改提示/扩展has_strike Schema。

D3/D4/D5的输出逐字相同：`我把这段话写在一页普通的纸上。`；D5仍是 `has_strike=false, issues=["无划改文字"]`。因此整行上下文让文字可读，但提示和只有布尔字段的Schema仍无法让模型把删除线当真。

## 4. 第三轮：最小任务Schema + 聚焦提示

为判断“输出结构是否限制模型”新增两个实验最小模型，只用于测试：

```text
AnnotationMinimal: {page_id: str, kind: "annotation"|"comment", text: str}
StrikeMinimal:     {page_id: str, has_strike: bool, text: str}
```

严格 extra=forbid；没有page_type/segments/额外元数据。

### 4.1 C3：批注聚焦提示（最小Schema）

```text
你是墨河计划中文手写转录员。当前图片只包含一个批注或旁注区域。
只转录该区域内的文字，不补写，不解释。如果不可识别，使用▢或⟦候选⟧；不要因为区域很小而返回空正文，除非确实无法辨认。
只输出一个合法、完整的 JSON 对象，字段恰为 page_id、kind、text：
- page_id 必须是 "MOHE-HANDWRITING-001"。
- kind 必须是 "annotation" 或 "comment" 二者之一，绝对不能是 "body"、"title"、"note"、"message" 或 "image"。
- text 必须以半角方括号前缀 "[批注] " 开头，后面接逐字转录的批注文字；用半角方括号和中文标点，不要用【】代替 [批注]，不要改写、不要拆行。
不要输出 Markdown、代码围栏或任何说明。
```

输出 `{"kind":"annotation","text":"[批注] 一直是推经"}`（顶层kind正确，正文错5替换）。即去掉复杂生产Schema与元数据、集中提示后，结构完全合规但小字内容更不可靠。

### 4.2 D6/D7：划改聚焦提示 + 最小Schema

使用人工标注已知“该区域含划改”这一事实（不是图像像素外的答案词；没有告诉模型划改的是哪个词）。D6整行，D7紧裁词；同一提示：

```text
你是墨河计划中文手写转录员。当前图片是一行手写中文的裁剪；按测试样本的显式人工标注，这个裁剪区域含有一处被线条划掉的词。请仔细检查整行。
规则：能辨认的划改内容必须使用 ~~被划掉的文字~~ 的格式；不能辨认的划改内容使用 ~~▢~~。不要把已经划掉且仍可见的文字当作正常正文；不要漏掉或改写未被划掉的文字，保留原有标点与阅读顺序。
只输出一个合法、完整的 JSON 对象，字段恰为 page_id、has_strike、text：
- page_id 必须是 "MOHE-HANDWRITING-001"。
- has_strike 是布尔值；本裁剪区域有人工标注的划改时 must be true。
- text 是这一行实际可见文字的逐字转录；被划掉的词用双波浪线 ~~ 包裹，其他正常文字照原样写；不要解释。
不要输出 Markdown、代码围栏或任何说明。
```

结果：

- D6整行：`{"has_strike":true,"text":"我把这段话写在一页~~很~~很旧的纸上。"}`；输出了规定的~~格式与true，但**错误标记“很”**、漏掉应划的“普通”；严格行CER14.29%。这是最接近的一次，但仍不正确。
- D7紧裁词：`{"has_strike":true,"text":"页着落"}`；字段true但文本无任何~~或▢，内部不一致、仍读错。

## 5. 第四轮：仅隔离输出结构（保留原所有者区域提示）

比较同一提示词只换Schema，避免把Schema效果误归因于提示：

- **C4**：用与C1相同的所有者批注提示，仅换 `AnnotationMinimal` → `{"kind":"comment","text":"【直是推经】"}`；kind正确但文字错，换Schema并不能保持C1的“这是批注”。
- **D8**：用与D4/D5相同的所有者划改提示，仅换 `StrikeMinimal` → `{"has_strike":true,"text":"我把这段话写在一页普通的纸上。"}`；布尔变true但正文没~~且仍把普通当正常字，形成字段与文本不一致。

## 6. 汇总：提示词/Schema贡献与失败

| 任务族 | 同图/同生产Schema只加区域提示的变化 | 再加/换输出结构的变化 | 归因结论 |
| --- | --- | --- | --- |
| 正文 B | B1=B0，150字符完全相同；正文内容仍错 | 未尝试改变正文Schema，因无信号说明Schema是瓶颈 | 剪辑去除背景污染是主要可见变化；**所给正文提示对内容没有效果**。无法说明显改善 |
| 批注 C | C0→C1：从`【鱼是拖住】.`→`【这是\n批注】.`，文字改善但kind仍body、格式错 | C2生产Schema只改提示→comment但字差；C3最小Schema→annotation但字差；C4原提示+最小Schema→comment但字差 | 提示可改善部分字形/可给comment，Schema可强制annotation；**三者无法同时稳定**；没有完整成功 |
| 划改 D | D0→D1/D2紧裁仍误读；D3→D4同字，提示未起效；D3/D4/5整行都读成普通正文 | 扩展Schema让布尔可输出但D2/D5 false；最小Schema让D6/D7/D8 true，只有D6有~~却标记错词 | 上下文/裁剪对读字有影响，结构只让字段出现；**删除线理解没有解决**，不存在可靠成功 |
| 图画 E | E0→E1：只加提示（原Schema不变）从55字长描述→精确`[图：一个房子]`，kind仍image，page_type从text→image | 无需新Schema | **可分离的明确提示词收益**；裁剪使kind=image成为可能，提示解决简短与分类 |

**无证据表明非法JSON是瓶颈**：19/19成功解析且严格校验通过。这里的失败均是模型内容/字段语义不一致；后续不能只做“加更多字段/把字段强制出来”，要有跨字段一致性检查和人工校对。

## 7. 记录整洁性/边界

- 原始提示/Schema文件（ignored）：`data/ocr1c-zones/prompts/base_production_rendered.txt`、`body_region_full.txt`、`annotation_region_full.txt`、`strike_region_full.txt`、`image_region_full.txt`、`annotation_region_explicit_v2_full.txt`、`annotation_minimal_focused.txt`、`strike_minimal_focused.txt`；各任务JSON保存各自 `prompt_file`、`prompt_sha256`、`schema_sha256`。
- 以上提示均只用于这张完全虚构测试图，不用于真实档案；没有编写新生产提示版本，没有改正式Pydantic模型/迁移，没有自动写入正式原声/正文。下一阶段是否值得接入与条件见 [R4-OCR-1C下一步方案](R4-OCR-1C下一步方案.md)。
