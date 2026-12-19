# Echo Mechanism · 当前版本状态（R1.1 + Alpha 虚构体验环境）

最后更新：2026-12-20（Asia/Shanghai）

- **当前已验证远程 main**：`03391670a9eb27cae60805d2598092245b2e54e7`（PR #24 R1.1 收尾已合并）；此前 PR #23 验收文档与 PR #22 业务候选 `e4ec2536d25c610ab2e76c5d50d72d93c4801e0b` 均已合并。当前新的待审阅分支 `feat/alpha-demo-experience` 只做 Alpha 虚构体验环境。
- **Alpha 业务候选**：`e4ec2536d25c610ab2e76c5d50d72d93c4801e0b`（PR #22 合并；G3-M4 完整代码）。
- **R1.1 验收收尾（已合并 PR #24）**：原分支 `fix/alpha-acceptance-followup` 已由所有者合并到 main `0339167`；原独立 worktree `../alpha-r1.1-fix` 保留历史。修复 Alpha-L01（授权状态误导，含实际档案闸门提示）、L02（当前状态文档滞后）、L03（测试收集冲突并加统一测试入口），并修复浏览器正向验收发现的 R11-B01（档案生成原声无法在编辑页保存可见范围，属阻断 UI 编辑的原实现错误）；补完整浏览器正向验收/边界记录；不新增业务功能。
- **Alpha 虚构体验环境《未寄出的四季》（feat/alpha-demo-experience，待审阅）**：独立体验用演示工具，不是正式产品功能。`echo-mechanism` 根目录 `Demo-1..7*.bat`：创建/启动模式A(5181)/启动模式B(5182)/停止/重置/账号/路径；源码在 `demo/`，本地运行数据在 `demo/runtime`（gitignore）。模式A零业务；模式B通过正式API完成24页/32分区/27条目/25原声/40回声/5时间胶囊/12虚构参与者+1管理员；24处模拟OCR错误；全虚构，无真实资料/付费AI；另有临时保持唤醒进程。教程：[docs/Alpha-虚构漂流本体验教程.md](docs/Alpha-虚构漂流本体验教程.md)，报告：[docs/Alpha-虚构体验环境验收报告.md](docs/Alpha-虚构体验环境验收报告.md)。
- **数据库**：迁移 `0009_archive_origin_links`；29 张业务表；正式本地库仍 `0004_archive_import` 未升级/未触碰；演示库独立 `demo/runtime/{a,b}/data/echo-mechanism.db`。不要对真实数据执行迁移/写入。
- **测试基线（R1.1 已合并，Demo 改动后复查）**：后端 `pytest` **106 passed**；前端 **21 files / 75 passed**；预处理 unittest **5 passed**；前端生产构建 **93 modules 通过**；统一入口 `scripts/run_tests.py` 四套件全部 PASS（见 docs/Alpha-R1.1验收收尾报告.md）。
- **当前限制**：仍是 Alpha 本地/受控环境，不是生产版本。未实现附件上传/下载、通知、解除关联/删除工作流；未逐一强制 allow_echo/recommendation/download/external_ai；完整浏览器正向流程的 R1.1 实际记录见验收文档。正式处理真实资料前须完成授权、隐私、生产安全与数据迁移/备份恢复评审。
- **入口**：交接见 [docs/HANDOFF.md](docs/HANDOFF.md)；体验教程见 docs/Alpha-虚构漂流本体验教程.md；R1.1 报告见 docs/Alpha-R1.1验收收尾报告.md；遗留见 docs/Alpha-遗留问题清单.md；历史 R1 报告保留原始日期与结论，不随本轮改写。
