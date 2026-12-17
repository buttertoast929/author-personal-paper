# 示例输出

本目录的 `demo_output/` 由以下命令生成：

```bash
python -m author_persona analyze --corpus corpus/demo --out examples/demo_output --pdf
```

对应默认参数：`seed=42`、`segment-size=220`、`bootstrap=400`、`permutations=999`、`ngram-top-n=8`、`ngram-min-count=3`。

主要入口：

- [paper.md](demo_output/paper.md) — Markdown 论文
- [paper.html](demo_output/paper.html) — 自包含 HTML（可直接离线打开或打印）
- [paper.pdf](demo_output/paper.pdf) — 由本机 Microsoft Edge 无头模式打印的 A4 版本（具体分页随浏览器版本变化）
- [data/results.json](demo_output/data/results.json) — 完整结构化结果
- [figures/fig2_radar.svg](demo_output/figures/fig2_radar.svg) — 五维画像雷达图

标题、作者行、来源说明来自 [corpus/demo/manifest.json](../corpus/demo/manifest.json)；语料来源与权利说明见 [corpus/demo/SOURCES.md](../corpus/demo/SOURCES.md)。

示例中的作者画像只是对演示语料的相对描述，不构成对鲁迅、朱自清或郁达夫真实人格的结论。若修改了算法、词典或默认参数，请按贡献指南重新生成这些文件。
