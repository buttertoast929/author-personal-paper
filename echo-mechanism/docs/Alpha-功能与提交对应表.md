# Alpha · 功能、提交与 PR 对应表

验收日期：2026-12-19；候选远程 main **`e4ec2536d25c610ab2e76c5d50d72d93c4801e0b`**。

> 仓库文档/PR 标题中**没有发现“G1/ G2”标识**；本表按照用户给出的语义（稳定性修复 → 邀请 → H1 → G3-M1–M4）对应到实际 PR/提交，不把推断说成仓库正式命名。所有 PR 状态均通过 GitHub `gh pr list --state all` 只读核对为 `MERGED`，当前无 OPEN PR。

## 1. G3 档案闭环（本轮验收重点）

| 里程碑 | PR（合并提交） | GitHub PR head | 本地等价提交 | 实际实现文件/入口（当前 main 树已包含） |
| --- | --- | --- | --- | --- |
| **G3-M1 OCR 人工校对与版本历史** | [#19](https://github.com/buttertoast929/author-personal-paper/pull/19) merged `ceedb2429dbc8376cfa93ac0a59bfe41176bb7eb` | `58784942b76590d9ec8ae545cebd6528f078d456` | `903cf2a786b1ecfbc8b0e3c1ec5d2f36a7bf1ded` | `backend/app/services/archive_proofreading.py`、`schemas/archive_proofreading.py`、`api/archive.py`、迁移 `0006_archive_proofread_revisions.py`、`frontend/src/views/ArchiveProofreadView.vue` + spec、docs/20–23 |
| **G3-M2 漂流本、内容条目、多页多分区** | [#20](https://github.com/buttertoast929/author-personal-paper/pull/20) merged `b55a7cfcc23292d120f7b248d4d171008f9aef29` | `123379a91725d0cf6eb0068174493042cf667f37` | `6c34e03a55a25c4c59d0103d584fe1e3379653f1` | `backend/app/services/archive_entries.py`、`schemas/archive_entries.py`、`api/archive_entries.py`、迁移 `0007_archive_entries.py`、`ArchiveLibraryView.vue`/`ArchiveCollectionDetailView.vue`/`ArchivePageBrowserView.vue`/`ArchiveEntryListView.vue`/`ArchiveEntryEditorView.vue` + spec、docs/24–26 |
| **G3-M3 独立档案审核与 8 项授权登记** | [#21](https://github.com/buttertoast929/author-personal-paper/pull/21) merged `fa279d99534b563428d20cfa392ca1ddcc54a253` | `e67289d1628e3aa6e5b9d038a9264cbc052442d8` | `ebb2d5057fc8523334b35b703d15f05d494e28d0` | `backend/app/services/archive_governance.py`、`schemas/archive_governance.py`、`api/archive_governance.py`、迁移 `0008_archive_governance.py`、`ArchiveReviewView.vue`/`ArchiveAuthorizationView.vue` + spec、docs/27–29 |
| **G3-M4 原声生成/关联已有原声/公开撤回传播** | [#22](https://github.com/buttertoast929/author-personal-paper/pull/22) merged `e4ec2536d25c610ab2e76c5d50d72d93c4801e0b` | `5c42cd5b84699904d67e67949f5755045efafc3d` | `118a6fb3a74a834b8433b572ca93ee564c6a0fe3` | `backend/app/services/archive_origins.py`、`schemas/archive_origins.py`、`api/archive_origins.py`、`services/access.py`、`services/archive_governance.py`、迁移 `0009_archive_origin_links.py`、`ArchiveOriginPreviewView.vue` + spec、docs/30–32 |

验证：四个 M1–M4 合并后的实现都在远程 main `e4ec253...` 的树中（该树 SHA `131be350...` 与本地 `118a6fb` 树一致）；M1–M4 的迁移 0006–0009 依次相连，最终 head 为 `0009_archive_origin_links`；全部模块代码/前端路由存在，无仅存本地的 M1–M4 业务代码。

## 2. 稳定性修复与早期阶段（G1 语义 + 基线）

| 内容 | PR / 合并提交 | GitHub PR head | 备注 |
| --- | --- | --- | --- |
| 阶段0–1 初始最小系统 | #2 merged `b0d8f7d90d8b27c0b699f01a4197a03e74ef414c` | `e798c7e57ec1bd85fc6930d621f92a7f4d792bb1` | 早期基线 |
| Windows 批处理 ASCII/编码修复 | #3 merged `f77bc1454af8fa566c35a94b7acec4d2627bcb5a` | `52296d15c1566a51e247e9fd7380744d0186f16f` | G1 稳定性语义相关 |
| 阶段2 核心业务闭环 | #5 merged `93ca29d9ddfbb25605234fe8ad01cad2b0c828a8` | `f9bf3b715b45f5fe6d0a47542970e8040e41ab2d` | 原声/回声/授权/审核等基础 |
| 阶段3 回声池与内容发现 | #7 merged `62ee2fe1240d4066ffd0b065474eabcdcf0134df` | `27491e8f474a3d90660084f1f17ab7ee9cdf6b61` | 推荐/随机/筛选/时间胶囊相关 |
| 阶段4 独立档案导入 | #9 merged `a8da7fccc92c1161bdcc3d1db3e93bd18fd84ca5` | `bfd9d3ea1c2535d5f281c9606d8f75deaa2c50d4` | 原始档案/OCR raw/受保护图片基线 |
| 导入 ocr_proof 快照补丁 | #10 merged `0cabff4336fe7a2dbfe5cd7005575e2daef3600c` | `7e7034b8dd4a3e2514276d94929371d727d13939` | 归档校对快照 |
| 独立质量审计修复 | #11 merged `cea104c82e9ea65fbc3dc28a799260314600cb8b` | `525098b10bcd5b519496f23ff4aea5b829b6da72` | G1 稳定性修复 |
| 我的内容列表分页修复 | #12 merged `ad8506916d288a5a719e7a424024a4baeb375fe7` | `9afd18d8ba3e2a4f4c93c4c24b871b5c323fc7d6` | G1 稳定性修复 |
| 独立验收文档（当时暂停功能） | #13 merged `6ee7bebdd408392b48da0fb7dba2704a667b8474` | `149ec2842e6d4dc5fad33fb819e28f86c23cb8f2` | 非功能代码；本地 origin/main 旧引用停在此处 |
| Windows 全新安装 UTF-8 可复现性修复 | #14 merged `765a413073b30a775b73f83a5815c961af9a214c` | `3766b76f0071f69628402bb9dc036601d3cee296` | G1 稳定性修复；docs/19 复验 |

## 3. 邀请机制（G2 语义）与 H1 产品体验

| 内容 | PR / 合并提交 | GitHub PR head | 实现/文档 |
| --- | --- | --- | --- |
| 一次性高熵成员邀请、移除邮箱/用户名账号探测 | #15 merged `0ca9aaeab27b08d39d302bcaa91435aec4ca909b` | `576528b79e952f17d40b44f5548052396c6ed453` | `InvitationsViews`/邀请 API/邀请迁移 0005 等，docs/07/12/13/18 |
| H1-A 导航/首页产品体验 | #16 merged `000bd87acbf419027ada7abdad16a1920e902358` | `23ce39f5ae6ceacc5f8a7a6cf7964cecf1b19f96` | `HomeView`/`AppNavigation`/相关说明 |
| H1-B 回声池阅读体验 | #17 merged `1f92fd63f42d01d131270690005a900bca1a1b88` | `6e44706333b243eef473769e3fca25a623858c53` | `EchoPoolView`/发现页/说明 |
| H1-C 时间胶囊、原声书写、管理后台优化 | #18 merged `5268e16cc2b240ac77a3b0f7199d93307ea3ba1a` | `829fc72cd7c736146443f711e7cb7bcd6fd734b8` | `CapsulesView`/`OriginEditorView`/`AdminView`/说明 |

## 4. 本地/远程/候选对应

- 远程 main：`e4ec253...`；候选归档下载该提交并解压在独立中文/空格目录；候选树与本地 `118a6fb` 树一致（`131be350...`）。
- 本地分支 `feature/archive-origin-m4`、`feature/archive-review-authorization-m3`、`feature/archive-entry-m2`、`feature/archive-ocr-proofreading-m1` 等是各阶段提交历史（本地等价提交见 G3 表）；GitHub PR heads 是 API 推送生成的不同 SHA、树相同，均 `MERGED`，不是未合并分支。
- 当前未提交的用户文件（顶层 `.gitignore`、研究/问卷文件等）不属于候选提交，也不应加入验收提交；G3-M4 功能无本地未提交修改。
- 迁移：`alembic heads` 仅 `0009_archive_origin_links`；按 `down_revision` 链为 0001→0002→0003→0004→0005→0006→0007→0008→0009，无 missing/fork。
