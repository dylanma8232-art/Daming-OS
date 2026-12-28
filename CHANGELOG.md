# Changelog

## [2.5.0] - 2026-12-28

### Muse 宿主兼容性（#135、#136）

- 个人版与 Code 技能收窄到明确请求，取消回复前查询和自动收尾，写入先展示并确认。当前指示和 Muse 原生记忆优先。验收后成功、失败都回报，逻辑错误走隔离复验。
- 使用 venv 安装，install-skill 绑定绝对命令与库路径，运行 doctor 并报告 PATH。普通个人命令拒绝未初始化的库。迁移前备份，指向原库重装包和技能，移除旧启动规则，自改技能需手动合并。
- 新增 catalog、手册候选及当前偏好正文搜索。无模型单册十问模拟直接命中 0/10，候选 8/10，候选不执行。偏好超限拒绝，写后校验，召回超限提示重读。旧数据已截掉的内容需从原件重导。
- 同键默认合并别名，可显式替换。forget 回报范围，清对应偏好 Wiki，可选清专属热文件和单条会话日志。手册、其他日志和原生记忆等仍需单独处理。
- CLI 下载、预热、自更新要求 --confirm，新增只读模式。doctor 报近七天调用、未运行维护和体积。个人新偏好跳过哈希向量，旧向量库不变。
- 验证：全量测试 178 通过。候选版装入一个正在干活的 Muse 真测首测两题通过——全新会话普通多步任务未触发大明、无审批打断；明确点名查询正确命中、只读未写入并说明原生记忆优先。长期打断率仍在观察，不能据此宣称 #135 在所有环境消失。

## [2.4.0] - 2026-12-13

### R7 失败复盘与手册修订

- 个人版 finish 可上报原因、旧输出和预期值，隔离出现逻辑错误的手册。临时故障仍可使用普通反馈。
- repair 暂存候选步骤，verify 比较原反例与对照样例。通过后保留旧版和别名，拒绝过期回执。未通过时不参与推荐。
- 暂停期间 MCP 的 `get_skill` 拒绝读取。已隔离的同名手册不能直接覆盖。
- 本地回归和装箱模拟通过。Muse 真机完成租时、签到两组修订和跨会话复用，在独立临时目录拦截错误候选及旧回执。
- 备份工作区并升级安装包，重新安装个人技能后新开对话。详见[接入说明](MUSE.md)和[测试条件及边界](MUSE_R7.md)。

## [2.3.0] - 2026-12-13

### R6 个人版流程学习

- 新增 `muse finish`，首次核验成功后创建手册，复用后以同一版本的回执记录成败。同名手册保留，重复回执不重复计数。旧版 learn、result 仍可用。
- recall 增加手册数量、总命中数和可用的反馈引用。修复中文项目名与任务之间空格引起的漏查，保留英文词界和相近编号的区分。
- 更新个人技能和[升级说明](MUSE.md)。[真机验收](MUSE_R6.md)覆盖两本手册和三次复用反馈。
- 中英文首页恢复长期记忆和自我成长的介绍，并用具体任务说明。

## [2.2.0] - 2026-12-13

### Muse 迭代记录

- R1 接入个人技能与 Muse Code，覆盖跨进程读取、偏好纠正、遗忘及已验证的步骤复用。
- R2 改善新会话召回、中文换序与英文词界匹配，避免旧记录在遗忘后重新出现。
- [R3](MUSE_R3.md) 加入别名、记忆过滤、手册反馈与 SQLite 增量索引，以 180 天模拟数据回放。
- [R4](MUSE_R4.md) 增加可选多语言语义召回、按项目和属性筛选、同会话指代与主动调用模拟，回放 365 天场景。
- [R5](MUSE_R5.md) 支持预热和跨进程复用。通过个人版启动约定减少普通查询预告，并在 Muse 云端实测。
- 同步中英文 README，补充模型管理、临时覆盖、主动调用和宿主限制。

### Added

- Muse 增加可选的本机语义预热、复用、状态检查与停用命令，提供[独立进程基准和真机验收](MUSE_R5.md)。

- Muse 个人助手增加记忆技能、偏好纠正、候选主题复查、经验验收与遗忘。Muse Code 增加项目技能、提问前召回和同会话短指代。
- 新增可选的本地多语言语义模型，按当前偏好主题和属性筛选候选。默认安装保持零第三方核心依赖。
- 增加 [365 天回放和主动调用模拟](MUSE_R4.md)、[接入步骤](MUSE.md) 及可复跑的对照场景。

### Fixed & Changed

- 优先使用已有的个人 custom-skills 目录，更新原版技能并保留本地修改。补充首次回复前的静默查询约定和“不参考历史”的跳过规则。

- 偏好按作用域和版本更新，过滤临时请求与重复通知。手册按版本记录反馈，连续两次失败后暂停推荐。
- 本地向量回退改用 SQLite 增量更新，保留旧 JSON，编号检索优先查全文索引。
- Muse Code 配置生成器改用 mcp_servers。distill_playbook 现在要求两步以上、verified=true 和可核对的 outcome。

## [2.1.0] - 2026-12-09

### Added

- **记忆「以新换旧」（Supersede 冲突替代）**：整合新记忆时自动检测同作用域下的偏好/决策更新，标记旧记忆 `superseded_by` 并在知识图谱建立 `supersedes` 边，召回时自动屏蔽过期旧偏好。
- **成功经验自动蒸馏「操作手册」**：新增 `SuccessPlaybookDistiller` 与 MCP 工具 `distill_playbook`，将跑通的多步骤复杂任务自动沉淀为标准 YAML `SKILL.md` 步骤卡。
- **旧技能自动「瘦身淘汰」**：新增 `SkillLifecyclePruner` 并接入 `weekly-governance`，将持续报错或长期闲置的自动生成技能自动归档至 `skills/archived/`。
- **代码知识图谱增强**：`DynamicKnowledgeGraph` 新增 Python AST 模块导入依赖索引，并与 `blueprint.py` 能力清单同步更新。
- **一键检测与自更新 (`daming-os update`)**：新增零依赖 `updater.py`、`daming-os update [--check|--force|--dry-run]` 命令及 MCP `check_update` 工具（带 24h 本地缓存与离线 Fail-Open）。

### Fixed

- 修复 `WorkspaceProposalValidator` 与 `SyntaxVerifier` 对标准 YAML frontmatter `SKILL.md` 误拒的问题；
- 修复 `semantic-cache.json` 与 `fallback-vectors.json` 并发写入非原子化的损坏风险；
- 补齐 `memory_feedback` / `memory_forget` 自纠错记忆闭环与 `PostToolUse` 报错即时入避坑记忆 + 跨进程自进化。

## [2.0.0] - 2026-12-09

### Added

- **零依赖 MCP Server (`daming-os mcp`)**：基于标准库实现 stdio JSON-RPC 2.0 MCP 服务，暴露 `memory_recall`、`memory_store`、`memory_graph`、`record_growth_signal`、`list_skills`、`get_skill` 六大主动记忆与自进化工具，直接适配 **Muse Code、OpenClaw 2.0、Claude Code、Codex**。
- **Muse Code 原生插件与声明式 Hooks**：新增 `.muse-plugin/plugin.json`、`.muse/hooks.json` 模板、`daming-os hook <SessionStart|PostToolUse|Stop>` 命令及 `daming-os mcp-config --target muse|openclaw|claude-code|codex` 配置生成器，支持会话启动与压缩后自动重注入长期记忆。
- **即时热记忆召回**：`MemorySystem.query()` 合并检索尚未夜间整合的 `incoming_memories` 队列，当天写入的记忆立即生效可搜。
- **零依赖中文/CJK 检索增强**：`LocalHashEmbeddingProvider` 与 `fts5_search` 新增 CJK bigram 切词与参数化匹配回退，无外部 Embedding API 时中文召回率显著提升。

### Fixed & Changed

- **跨会话长期记忆默认打通**：`DamingAdapter.before_turn` 默认按 `tenant_id + agent_id` 跨会话召回（保持多租户与跨 Agent 严格隔离），不再被新建的 `session_id` 锁死历史记忆。
- **修复排序算法与死参数**：`MemorySystem._apply_safety_and_qvalue` 改用相关性 + 真实时间衰减 (`created_at` 30 天半衰期) + `q_value` 排序，不再用 `1/len(content)` 惩罚长篇核心记忆；默认 `top_k=5`、`max_chars=2400`。
- **长期记忆默认永不过期**：`MemoryPolicy.default_ttl_days` 默认改为 `None`（按需显式配置 TTL），避免 90 天后静默丢失长期经验。
- **标准 YAML `SKILL.md` 蒸馏**：`SkillDistiller` 与 `MetaPromptRewriter` 改输出标准 YAML frontmatter（含 `name` / `description`）并结合真实故障证据生成规则，兼容 Muse Code 与 OpenClaw 技能导入。

## [1.4.0] - 2026-07-27

### Added

- 独立 `DamingRuntime`：内置持久化 Scheduler 默认启动，任何支持 Hook 的 Agent 可直接接入，不再依赖 OpenClaw 的 Cron、Hook、记忆插件或技能加载器。
- 记忆系统 3.0 全链路：Hot 捕获、SQLite/FTS、向量检索本地回退、结构化 Wiki、`wiki_edges` 图扩散、Bitable 双向同步、Glacier 无损归档、质量门与文件变更发现。
- 成长系统 2.0 全链路：五类 GEP 信号、事件补算、经验聚类、技能结晶、三方审计、OTP Hook 回调、安全部署/回滚、版本与知识回写。
- `/xuexi` 即时经验结晶、Meta-Prompt（灵魂自我改写）提案/审批/部署，以及部署后自动注入 Agent 上下文。

### Changed

- 统一动态图谱与检索图为同一 `wiki_edges` 存储，消除“构图成功但召回不可见”的重复实现。
- Bitable 改为先拉取、再合并、再推送，并将远端知识导入可检索的 Warm Memory。
- 已验证成长结果立即回写 Memory、Wiki、图谱、Release Ledger 与质量门，不再等待夜间整理。
- 默认技能蒸馏输出标准 `SKILL.md`，由懒加载器发现并记录实际注入使用。

### Changed

- 将白皮书中曾由 OpenClaw 原生运行时代管的 Hook、调度、L2 语义缓存、Warm 向量写入、上下文压缩和技能懒加载接入 Daming OS 独立运行时。
- 默认 GEP 门限调整为白皮书规定的 3.0；标准 Adapter 会订阅自身生命周期事件驱动成长提案。

## [1.3.1] - 2026-07-27

### Added

- 通用维护、回顾、归档恢复、知识图谱、工作区迁移和健康报告能力。
- 成长治理：结构化反思、五维巡检、GEP 策略、审计/OTP 审批、部署验证、自动回滚与版本审计。
- 通用 Heartbeat、调度协议和配置漂移检测。

## [1.3.0] - 2026-07-27

### Added

- 通用 Agent 生命周期适配器与持久化事件记录，支持跨宿主接入。
- 追加式热记忆日志、会话折叠、作用域/保留期/敏感信息治理。
- 通用 Embedding Provider 接口与 OpenAI-compatible 实现。
- 主动事件巡检、重复问题聚类、经验生命周期与 Skill 候选蒸馏。
- 高风险任务质量门，以及可恢复的成长 Proposal 工作流。

### Changed

- 记忆 consolidation 持久化作用域元数据；租户查询拒绝返回未隔离或已过期记录。
- 更新 README，明确 Daming OS 不依赖 OpenClaw，可服务任意 Agent 运行时。

All notable changes to this project will be documented in this file.

## [1.2.0] - 2026-07-07

### Added
- **图激活扩散算法修复与语义加权增强**：修复了 `db.py` 中 `wiki_edges` 列名不匹配（`source_id` / `target_id` vs `source_node` / `target_node`）导致检索静默瘫痪的 Bug；新增了基于边关系 `link_type` 的动态扩散权重赋值机制（`depends_on` = 1.0, `causes` = 0.9, `extends` = 0.8, 其他 = 0.5）。
- **对话多轮合并预处理支持**：在 `MemorySystem.query` 接口中，新增了 `messages` 历史会话列表参数支持，原生以启发式滑动窗口拼接最近 3 轮的 user 发言，防止短提问下因上下文指代丢失而引起的检索失效。
- **YAML 格式安全卡片转义**：在冷记忆生成机制中强化了卡片标题 `title` 双引号转义的防灾机制，规避 YAML 解析崩溃。

## [1.1.0] - 2026-06-24

### Fixed
- **OpenClaw Context Overflow Bug** (#1): Resolved the critical issue where multi-turn agent sessions exploded and exceeded context window limits after 2-3 dialog turns.
  - Added a heuristic `MessageCompactor` to filter out low-density historical traces.
  - Implemented physical markdown truncation (`max_chars=1000`) on memory recall.
  - Cleansed old `<MemoryHint>` tags dynamically in the memory wrapper to eliminate recursive memory-nesting.

### Added
- **On-Demand Memory Retrieval**: Modified `@attach_memory` to default to `auto_recall=False` (aligned with OpenClaw's `"autoRecall": false` mode), giving agents control to query the memory engine manually only when errors or complex logic occur.
- **Async Memory Hint prefetching**: Added support for asynchronous shadow prefetching.

### Removed
- Removed the Github Star prompt during workspace initialization to keep the CLI experience clean and professional.

## 2026-10-29 02:17 迭代

- **PR**：41 feat: add weekly TODO and performance optimization automation
- **链接**：https://github.com/dylanma8232-art/Daming-OS/pull/41
- **改动文件**：
- .github/workflows/weekly-optimization.yml

## 2026-10-29 05:22 迭代

- **PR**：42 🧹 [code health improvement] Remove unused Iterable import
- **链接**：https://github.com/dylanma8232-art/Daming-OS/pull/42
- **改动文件**：
- daming_os/memory/maintenance.py

## 2026-10-29 05:24 迭代

- **PR**：43 🧹 Remove unused import in inspector.py
- **链接**：https://github.com/dylanma8232-art/Daming-OS/pull/43
- **改动文件**：
- daming_os/growth/inspector.py

## 2026-10-29 05:24 迭代

- **PR**：44 🧹 [code health] Remove unused import from blueprint.py
- **链接**：https://github.com/dylanma8232-art/Daming-OS/pull/44
- **改动文件**：
- daming_os/blueprint.py

## 2026-10-29 05:24 迭代

- **PR**：45 🧹 [code health improvement] Remove unused `Optional` import in `llm.py`
- **链接**：https://github.com/dylanma8232-art/Daming-OS/pull/45
- **改动文件**：
- daming_os/llm.py

## 2026-10-29 05:24 迭代

- **PR**：46 🧹 Code Health: Remove unused `List` import in `scheduling.py`
- **链接**：https://github.com/dylanma8232-art/Daming-OS/pull/46
- **改动文件**：
- daming_os/scheduling.py

## 2026-10-29 05:24 迭代

- **PR**：47 🧹 Remove unused import in growth inspector
- **链接**：https://github.com/dylanma8232-art/Daming-OS/pull/47
- **改动文件**：
- daming_os/growth/inspector.py

## 2026-10-29 05:25 迭代

- **PR**：48 🧹 Remove unused `json` import in `detector.py`
- **链接**：https://github.com/dylanma8232-art/Daming-OS/pull/48
- **改动文件**：
- daming_os/growth/detector.py

## 2026-10-29 05:25 迭代

- **PR**：49 🧹 Verify unused import issue in test_bug.py
- **链接**：https://github.com/dylanma8232-art/Daming-OS/pull/49
- **改动文件**：
- 

## 2026-10-29 05:25 迭代

- **PR**：50 🧪 Add missing error test for HealthMonitor check
- **链接**：https://github.com/dylanma8232-art/Daming-OS/pull/50
- **改动文件**：
- tests/test_operations.py

## 2026-10-29 05:25 迭代

- **PR**：51 🧹 Remove unused Iterable import from blueprint.py
- **链接**：https://github.com/dylanma8232-art/Daming-OS/pull/51
- **改动文件**：
- daming_os/blueprint.py

## 2026-10-29 05:26 迭代

- **PR**：53 🧹 [code health improvement] Remove unused typing imports in memory graph
- **链接**：https://github.com/dylanma8232-art/Daming-OS/pull/53
- **改动文件**：
- daming_os/memory/graph.py

## 2026-10-29 05:28 迭代

- **PR**：54 🧪 test: add tests for QualityGate in quality.py
- **链接**：https://github.com/dylanma8232-art/Daming-OS/pull/54
- **改动文件**：
- tests/test_quality.py

## 2026-10-29 05:44 迭代

- **PR**：56 ⚡ perf: precompute vector norm in semantic cache
- **链接**：https://github.com/dylanma8232-art/Daming-OS/pull/56
- **改动文件**：
- daming_os/memory/cache.py
- daming_os/memory/cache.py.orig

## 2026-10-30 03:52 迭代

- **PR**：68 fix(ci): secure Jules auto-merge workflow against fork PR spoofing
- **链接**：https://github.com/dylanma8232-art/Daming-OS/pull/68
- **改动文件**：
- .github/workflows/auto-merge-jules.yml
- tests/test_workflow_security.py

## 2026-10-30 03:53 迭代

- **PR**：70 Fix memory scope boundaries for agent_id and session_id
- **链接**：https://github.com/dylanma8232-art/Daming-OS/pull/70
- **改动文件**：
- daming_os/memory/core.py
- daming_os/memory/governance.py
- tests/test_governance_and_workflow.py

## 2026-10-30 03:54 迭代

- **PR**：71 Fix L2 semantic cache cross-tenant leakage and revalidate cached results
- **链接**：https://github.com/dylanma8232-art/Daming-OS/pull/71
- **改动文件**：
- daming_os/memory/cache.py
- daming_os/memory/core.py
- tests/test_semantic_cache_isolation.py

## 2026-10-30 03:55 迭代

- **PR**：73 Pull remote wiki updates before pushing local documents in WikiSynchronizer
- **链接**：https://github.com/dylanma8232-art/Daming-OS/pull/73
- **改动文件**：
- daming_os/memory/services.py
- tests/test_portable_runtime.py

## 2026-10-30 03:56 迭代

- **PR**：74 Namespace session identity by full scope for hot journal and consolidation
- **链接**：https://github.com/dylanma8232-art/Daming-OS/pull/74
- **改动文件**：
- daming_os/adapter.py
- daming_os/memory/consolidator.py
- daming_os/memory/core.py
- daming_os/memory/governance.py
- tests/test_scoped_session_isolation.py

## 2026-10-30 04:41 迭代

- **PR**：69 Isolate L2 semantic cache search by scope prefix
- **链接**：https://github.com/dylanma8232-art/Daming-OS/pull/69
- **改动文件**：
- .github/workflows/auto-merge-jules.yml
- CHANGELOG.md
- daming_os/adapter.py
- daming_os/memory/cache.py
- daming_os/memory/consolidator.py
- daming_os/memory/core.py
- daming_os/memory/governance.py
- daming_os/memory/services.py
- tests/test_governance_and_workflow.py
- tests/test_hot_memory_security.py
- tests/test_portable_runtime.py
- tests/test_scoped_session_isolation.py
- tests/test_semantic_cache_isolation.py
- tests/test_workflow_security.py

## 2026-10-30 06:21 迭代

- **PR**：72 Fix semantic cache cross-tenant leakage
- **链接**：https://github.com/dylanma8232-art/Daming-OS/pull/72
- **改动文件**：
- daming_os/memory/cache.py
- tests/test_semantic_cache_isolation.py

## 2026-10-30 06:26 迭代

- **PR**：75 Block dangerous built-in function calls in sandbox AST validation
- **链接**：https://github.com/dylanma8232-art/Daming-OS/pull/75
- **改动文件**：
- daming_os/growth/sandbox.py
- tests/test_sandbox_security.py

## 2026-11-02 04:02 迭代

- **PR**：76 Fix growth sandbox security, unapproved execution timing, and thread leak
- **链接**：https://github.com/dylanma8232-art/Daming-OS/pull/76
- **改动文件**：
- daming_os/growth/deployment.py
- daming_os/growth/orchestrator.py
- daming_os/growth/sandbox.py
- daming_os/growth/workflow.py
- daming_os/memory/cache.py.orig
- tests/test_sandbox_security.py

## 2026-12-12 15:23 迭代

- **PR**：133 feat(muse): add scoped multilingual recall, active skills and verified playbook feedback
- **链接**：https://github.com/dylanma8232-art/Daming-OS/pull/133
- **改动文件**：
- .gitignore
- .muse-plugin/plugin.json
- .muse/hooks.json
- CHANGELOG.md
- MUSE.md
- MUSE_R3.md
- MUSE_R4.md
- README.md
- README.zh-CN.md
- README_EN.md
- benchmarks/muse_continuity.py
- benchmarks/muse_holdout.py
- benchmarks/muse_replay.py
- benchmarks/muse_router.py
- benchmarks/muse_rule_change.py
- benchmarks/muse_skill_holdout.py
- benchmarks/muse_transfer.py
- benchmarks/muse_year.py
- benchmarks/results/r4/skill-r3.json
- benchmarks/results/r4/skill-r4-model.json
- benchmarks/results/r4/skill-r4.json
- benchmarks/results/r4/year-r3.json
- benchmarks/results/r4/year-r4-model.json
- benchmarks/results/r4/year-r4.json
- daming_os/cli.py
- daming_os/mcp_server.py
- daming_os/memory/consolidator.py
- daming_os/memory/core.py
- daming_os/memory/db.py
- daming_os/memory/governance.py
- daming_os/memory/warm.py
- daming_os/muse_hooks.py
- daming_os/muse_learning.py
- daming_os/muse_personal.py
- daming_os/muse_semantic.py
- daming_os/resources/daming-memory/SKILL.md
- daming_os/resources/daming-recall/SKILL.md
- daming_os/runtime.py
- setup.py
- tests/test_muse_acceptance.py
- tests/test_muse_r3.py
- tests/test_muse_r4.py
- tests/test_v2_muse_mcp_and_recall.py

## 2026-12-13 02:26 迭代

- **PR**：134 feat(muse): R5 语义模型预热复用与静默查询
- **链接**：https://github.com/dylanma8232-art/Daming-OS/pull/134
- **改动文件**：
- CHANGELOG.md
- MUSE.md
- MUSE_R5.md
- benchmarks/muse_startup.py
- daming_os/cli.py
- daming_os/muse_personal.py
- daming_os/muse_semantic.py
- daming_os/muse_worker.py
- daming_os/resources/daming-memory/SKILL.md
- daming_os/resources/daming-recall/SKILL.md
- tests/test_muse_r5.py
