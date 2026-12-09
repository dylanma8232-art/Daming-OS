<div align="center">

# 大明 AI 记忆成长系统 (`Daming-OS`)

**给 Muse / MuseBot / OpenClaw 装上 100% 本地长期记忆、抗压缩失忆与自进化大脑**

<p>
  <a href="README.md"><img alt="语言: 简体中文" src="https://img.shields.io/badge/语言-简体中文-c8521b?style=flat-square"></a>
  <a href="README_EN.md"><img alt="文档: English" src="https://img.shields.io/badge/文档-English-2b2927?style=flat-square"></a>
  <a href="https://github.com/dylanma8232-art/Daming-OS/releases/latest"><img alt="Release" src="https://img.shields.io/github/v/release/dylanma8232-art/Daming-OS?display_name=tag&style=flat-square"></a>
  <a href="setup.py"><img alt="Python 3.9+" src="https://img.shields.io/badge/Python-3.9%2B-3776ab?style=flat-square"></a>
  <a href="setup.py"><img alt="零第三方核心依赖" src="https://img.shields.io/badge/核心依赖-零第三方库-2e7d32?style=flat-square"></a>
  <a href="#30-秒接入-muse--musebot--openclaw"><img alt="MCP Native" src="https://img.shields.io/badge/MCP-原生支持-18181B?style=flat-square"></a>
  <a href="LICENSE"><img alt="许可证: CC BY-NC-SA 4.0" src="https://img.shields.io/badge/License-CC_BY--NC--SA_4.0-b45309?style=flat-square"></a>
</p>

<p>
  <b>跨宿主通用 · 本地优先</b>&nbsp;
  <img alt="Muse" src="https://img.shields.io/badge/Muse-0064E0?style=flat-square">
  <img alt="MuseBot" src="https://img.shields.io/badge/MuseBot-1D4ED8?style=flat-square">
  <img alt="OpenClaw" src="https://img.shields.io/badge/OpenClaw-DC2626?style=flat-square">
  <img alt="Claude Agents" src="https://img.shields.io/badge/Claude_Agents-D97757?style=flat-square&logo=claude&logoColor=white">
  <img alt="MCP Server" src="https://img.shields.io/badge/MCP_Server-2563EB?style=flat-square">
  <img alt="Custom Python Agents" src="https://img.shields.io/badge/自研_Python_Bot-3776AB?style=flat-square&logo=python&logoColor=white">
</p>

[为什么需要它](#为什么需要它) · [30 秒接入 Muse / MuseBot / OpenClaw](#30-秒接入-muse--musebot--openclaw) · [双闭环架构全景](#双闭环架构全景) · [对比云端记忆插件](#对比云端记忆插件) · [CLI 运维命令速查](#cli-运维命令速查) · [更新日志](CHANGELOG.md)

</div>

---

## 为什么需要它

无论是刚上手 **Muse / MuseBot**，还是长期在本地养 **OpenClaw（龙虾）** 或自研个人 AI Bot，只要进入真实长周期干活，很快都会撞上三个“越用越笨”的硬伤：

- **换会话就失忆、上下文一压缩就忘规矩**：昨天刚定好的架构约束、踩过的排错坑，今天新开窗口或长对话触发压缩后，AI 又像刚入职一样重头犯错。
- **报错死循环、经验留不下来**：工具报错只会原地盲目重试，踩过的坑无法沉淀成可复用的标准 `SKILL.md`，下次遇到同类问题继续交学费。
- **云端记忆插件不可控、换模型记忆就丢**：把核心项目记忆交给云端 SaaS 既怕隐私泄露，又被单一平台锁死。

**`Daming-OS v2.0`** 最初为 **OpenClaw（龙虾）** 长期实战打磨（已稳定运行半年以上，数月前的记忆随时可找回），现已全面升级为 **面向 Muse / MuseBot / OpenClaw 与任意 AI Bot 的本地记忆与自进化底座**——核心包**零第三方依赖**，既支持发给 AI 一键通过 **MCP + 生命周期 Hooks** 无侵入挂载，也保留完整的 Python 运行时接入能力。

---

## 30 秒接入 Muse / MuseBot / OpenClaw

### 最懒办法：直接发给你的 AI，让它自己装

把下面这句话直接复制发给 **Muse / MuseBot / OpenClaw / Claude**，AI 会自动帮你装好并完成体检：

```text
请阅读 https://github.com/dylanma8232-art/Daming-OS ，按文档为我安装并配置 Daming-OS（初始化本地 .daming 记忆目录、挂载 MCP 与生命周期 Hooks），完成后运行 daming-os doctor 验证并告诉我结果。
```

### 方式 1：手动为 Muse / MuseBot / OpenClaw 配置（零改代码）

安装核心包（仅依赖 Python 3.9+ 标准库）：

```bash
pip install "daming-os @ git+https://github.com/dylanma8232-art/Daming-OS.git"
daming-os init --dir ./.daming --integration muse
daming-os mcp-config --target muse --dir ./.daming
```

将输出的 `mcpServers` 与 `hooks` 片段粘贴进 `~/.config/muse/settings.json`（或直接复用仓库内置的 [`.muse-plugin/plugin.json`](.muse-plugin/plugin.json) 与 [`.muse/hooks.json`](.muse/hooks.json)），即可立刻获得：
1. **主动记忆与自纠错 MCP 工具（Active Memory）**：Bot 按需调用 `memory_recall`、`memory_store`、`memory_feedback`（强化有用记忆）、`memory_forget`（遗忘过期旧偏好）、`memory_graph`、`record_growth_signal`、`list_skills`、`get_skill`；
2. **抗压缩失忆 Hook（`SessionStart`）**：新会话启动或长对话压缩后，自动把跨会话长期记忆与演化规则通过 `additionalContext` 注入上下文；
3. **自动捕获与排错 Hook（`PostToolUse` / `Stop`）**：工具报错自动记入 GEP 自进化信号，对话结束自动沉淀长期记忆并即时可搜。

> 同样支持一键生成其他宿主配置：`daming-os mcp-config --target openclaw` / `claude-code` / `codex`。

### 方式 2：自研 Python Agent 三行挂载

```bash
daming-os install --host-dir .
```

```python
from daming_bootstrap import daming

session_id = daming.new_session_id()
ctx = daming.before_turn("检索上次确认的发布门禁约束", session_id=session_id)
# 运行宿主模型与工具调用，按需将 ctx["daming_memories"] 注入上下文
daming.after_turn("检索上次确认的发布门禁约束", "已按约束核验通过。", session_id=session_id)
```

---

## 双闭环架构全景

Daming-OS 通过统一事件总线将 **记忆系统 3.0** 与 **成长自愈系统 2.0** 串成闭环——跨会话记忆即时可搜、中文检索零依赖开箱即用，已验证的排错经验自动蒸馏为 Muse Code / OpenClaw 通用的标准 YAML `SKILL.md`：

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/architecture-zh-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="assets/architecture-zh-light.png">
  <img alt="Daming-OS 记忆系统 3.0 与成长自愈系统 2.0 双闭环架构图" src="assets/architecture-zh-dark.png" width="100%">
</picture>

| 核心子系统 | 关键能力模块 | v2.0 工程实现与边界保障 |
|---|---|---|
| **Active Memory MCP** | **零依赖 stdio MCP Server** | 原生暴露 10 个标准 MCP 工具（召回/写入/强化反馈/遗忘纠错/图谱/成长信号/技能懒加载/SOP 蒸馏/版本检查），无需改宿主源码 |
| **Muse / Claude Hooks** | **`SessionStart` / `PostToolUse` / `Stop`** | 会话启动与压缩后自动重注入长期记忆；工具报错**立刻入避坑记忆**并跨进程触发进化；每轮结束自动沉淀经验 |
| **记忆系统 3.0** | **Hot → Warm → Glacier + 以新换旧** | 默认**跨会话长期召回**与**写入即刻可搜**；新偏好自动覆盖冲突旧偏好（`supersedes`）；SQLite FTS5 + 零依赖中文 bigram + 可选向量混合召回 |
| **代码与知识图谱** | **统一 `wiki_edges` 动态权重图** | 同时索引 Markdown 双链与 Python AST 模块导入依赖，按关系边动态赋权执行激活扩散 |
| **成长与自愈 2.0** | **GEP 避坑 + 成功手册 + 技能瘦身** | 重复报错自动提炼避坑规则；成功多步任务自动蒸馏 YAML `SKILL.md` 操作手册；退化或长期闲置技能每周自动归档瘦身 |
| **安全演化与自更新** | **AST 沙箱 + 一次性 OTP + 一键自更新** | 写入前自动脱敏密钥/Token；自修改提案必须经沙箱校验 + 一次性 OTP 放行；内置 `daming-os update` 自动检测 GitHub 新版并一键升级 |

---

## 对比云端记忆插件

| 能力维度 | 裸跑 Muse / OpenClaw | 云端记忆插件（如 SaaS 类） | **Daming-OS v2.0** |
|---|---|---|---|
| **数据隐私与可控性** | 仅当前窗口，易失忆 | 记忆上传第三方云端 | **100% 本地 SQLite + Markdown + Git 可管** |
| **跨会话 / 抗压缩失忆** | 压缩后易忘长期约束 | 支持记忆检索 | **跨会话默认召回 + `SessionStart` 自动重注入** |
| **报错自愈与技能沉淀** | 无 | 仅记忆，无自进化 | **GEP 信号聚类 + 自动蒸馏标准 `SKILL.md` + OTP 审批** |
| **零依赖中文检索** | 依赖宿主模型 | 依赖云端 API | **内置 CJK bigram 稀疏 + 本地向量混合召回** |
| **多宿主通用** | 绑定单一工具 | 部分支持 | **Muse / MuseBot / OpenClaw / Claude / Python Bot 通用** |

---

## 按需扩展与高级模式

<details>
<summary>展开查看：语义向量扩展、常驻调度器与多租户适配器</summary>

核心包保持零依赖，需要高维向量检索、LLM 蒸馏或精准分词时按需安装扩展：

```bash
pip install "daming-os[vector] @ git+https://github.com/dylanma8232-art/Daming-OS.git"  # LanceDB 向量支持
pip install "daming-os[llm] @ git+https://github.com/dylanma8232-art/Daming-OS.git"     # LiteLLM 多模型接口
pip install "daming-os[full] @ git+https://github.com/dylanma8232-art/Daming-OS.git"    # 完整可选依赖集
```

显式多租户适配器（`DamingAdapter`）：

```python
from daming_os import AgentContext, DamingAdapter

adapter = DamingAdapter()
context = AgentContext(agent_id="release-auditor", session_id="session-42", tenant_id="team-core")
memories = adapter.before_turn("核对数据库迁移回滚预案", context)
adapter.after_turn("核对数据库迁移回滚预案", "回滚预案已确认。", context)
```

独立常驻运行时与自动维护调度（`DamingRuntime`）：

```python
from daming_os import DamingRuntime

runtime = DamingRuntime("./.daming", skill_dirs=["./skills"])
runtime.hooks.install(agent.register_hook)
runtime.start_scheduler(poll_seconds=30)
```

</details>

---

## CLI 运维命令速查

| 命令 | 用途 |
|---|---|
| `daming-os mcp --dir ./.daming` | 启动零依赖 stdio MCP Server（供 Muse / MuseBot / OpenClaw 连接） |
| `daming-os mcp-config --target muse --dir ./.daming` | 一键生成 Muse / OpenClaw / Claude Code / Codex 的 MCP 与 Hook 配置片段 |
| `daming-os hook <SessionStart\|PostToolUse\|Stop> --dir ./.daming` | 供 `.muse/hooks.json` 调用的声明式生命周期 Hook 入口 |
| `daming-os install --host-dir .` | 在 Python 宿主目录生成隔离 `.daming/` 状态区、`daming_bootstrap.py` 并执行冒烟自检 |
| `daming-os init --dir ./.daming --integration muse` | 初始化独立工作区配置（支持 `muse` / `openclaw` / `claude-code` / `codex` / `langgraph` / `generic`） |
| `daming-os update [--check]` | 检测 GitHub 最新版本并一键自动升级本地 Daming-OS |
| `daming-os status --dir ./.daming` | 查看当前工作区清单、后台调度任务状态与最近运行回执 |
| `daming-os doctor --dir ./.daming` | 执行存储读写、索引完整性与配置漂移健康体检 |
| `daming-os maintain --dir ./.daming --consolidate` | 手动触发近期记忆回顾与冷温层整合 |
| `daming-os approvals --dir ./.daming list / issue / approve` | 查看、签发一次性 OTP 并安全放行演化提案进入冷备部署 |

---

## 关于作者

作者：**[dylanma8232-art](https://github.com/dylanma8232-art)** · **[返回个人主页查看更多开源项目 →](https://github.com/dylanma8232-art)**

本项目基于 [CC BY-NC-SA 4.0](LICENSE) 协议开源。欢迎提交 Issue 或 PR（见 [CONTRIBUTING.md](CONTRIBUTING.md)）。
