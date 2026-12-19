# Echo Mechanism · 当前版本状态（R1.1）

最后更新：2026-12-19（Asia/Shanghai）

- **当前已验证远程 main**：`5743440289320d911a789087bcfb9fde303abb19`（PR #23，Alpha 集成验收文档已合并；其代码树与 Alpha 业务候选 `e4ec2536d25c610ab2e76c5d50d72d93c4801e0b` 一致）。
- **Alpha 业务候选**：`e4ec2536d25c610ab2e76c5d50d72d93c4801e0b`（PR #22 合并；G3-M4 完整代码）。
- **R1.1 验收收尾**：分支 `fix/alpha-acceptance-followup`，从最新 origin/main `5743440` 的独立 worktree 开发；**尚未合并**。修复 Alpha-L01（授权状态误导，含实际档案闸门提示）、L02（当前状态文档滞后）、L03（测试收集冲突并加统一测试入口），并修复浏览器正向验收发现的 R11-B01（档案生成原声无法在编辑页保存可见范围，属阻断 UI 编辑的原实现错误）；补完整浏览器正向验收/边界记录；不新增业务功能。
- **数据库**：迁移 `0009_archive_origin_links`；29 张业务表；真实本地库仍 `0004_archive_import` 未升级/未触碰。不要对真实数据执行迁移/写入。
- **测试基线（R1.1 修复后，待合并前）**：后端 `pytest` **106 passed**；前端 **21 files / 75 passed**；预处理 unittest **5 passed**；前端生产构建 **93 modules 通过**；统一入口 `scripts/run_tests.py` 四套件全部 PASS（见 docs/Alpha-R1.1验收收尾报告.md）。
- **当前限制**：仍是 Alpha 本地/受控环境，不是生产版本。未实现附件上传/下载、通知、解除关联/删除工作流；未逐一强制 allow_echo/recommendation/download/external_ai；完整浏览器正向流程的 R1.1 实际记录见验收文档。正式处理真实资料前须完成授权、隐私、生产安全与数据迁移/备份恢复评审。
- **入口**：交接见 [docs/HANDOFF.md](docs/HANDOFF.md)；R1.1 报告见 docs/Alpha-R1.1验收收尾报告.md；遗留见 docs/Alpha-遗留问题清单.md；历史 R1 报告保留原始日期与结论，不随本轮改写。
