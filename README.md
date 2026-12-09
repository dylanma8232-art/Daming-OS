<div align="center">

# 大明 AI 记忆成长系统 (`Daming-OS`)

**让 Muse / OpenClaw / 任意 AI 助手记住犯过的错、越用越聪明、换对话永不失忆**

<p>
  <a href="README.md"><img alt="语言: 简体中文" src="https://img.shields.io/badge/语言-简体中文-c8521b?style=flat-square"></a>
  <a href="README_EN.md"><img alt="文档: English" src="https://img.shields.io/badge/文档-English-2b2927?style=flat-square"></a>
  <a href="https://github.com/dylanma8232-art/Daming-OS/releases/latest"><img alt="Release" src="https://img.shields.io/github/v/release/dylanma8232-art/Daming-OS?display_name=tag&style=flat-square"></a>
  <a href="setup.py"><img alt="Python 3.9+" src="https://img.shields.io/badge/Python-3.9%2B-3776ab?style=flat-square"></a>
  <a href="setup.py"><img alt="零第三方核心依赖" src="https://img.shields.io/badge/核心依赖-零第三方库-2e7d32?style=flat-square"></a>
  <a href="#30-秒让你的-ai-自己装好"><img alt="MCP Native" src="https://img.shields.io/badge/MCP-原生支持-18181B?style=flat-square"></a>
  <a href="LICENSE"><img alt="许可证: CC BY-NC-SA 4.0" src="https://img.shields.io/badge/License-CC_BY--NC--SA_4.0-b45309?style=flat-square"></a>
</p>

<p>
  <b>跨宿主通用 · 100% 本地运行</b>&nbsp;
  <img alt="Muse" src="https://img.shields.io/badge/Muse-0064E0?style=flat-square">
  <img alt="OpenClaw" src="https://img.shields.io/badge/OpenClaw-DC2626?style=flat-square">
  <img alt="Claude Agents" src="https://img.shields.io/badge/Claude_Agents-D97757?style=flat-square&logo=claude&logoColor=white">
  <img alt="MCP Server" src="https://img.shields.io/badge/MCP_Server-2563EB?style=flat-square">
  <img alt="Custom Python Bots" src="https://img.shields.io/badge/自研_Python_Bot-3776AB?style=flat-square&logo=python&logoColor=white">
</p>

[装上它能得到什么](#装上它能得到什么) · [30 秒让你的 AI 自己装好](#30-秒让你的-ai-自己装好) · [对比裸跑与云端插件](#对比裸跑与云端插件) · [底层双闭环架构](#底层双闭环架构) · [CLI 命令速查](#cli-命令速查) · [更新日志](CHANGELOG.md)

</div>

---

## 装上它能得到什么

刚上手 **Muse** 或 **OpenClaw（龙虾）** 时，最头疼的就是 AI “用完就忘、同一个坑反复踩、越聊越笨”。**`Daming-OS`** 是从长期真实“养龙虾”实战打磨出来的本地记忆与自进化底座，装上之后立刻解决四个核心痛点：

- **犯过的错立刻记住，不再重复踩坑**：工具报错或任务失败会当场记成高优先级避坑提醒；下次新开对话，AI 自动先看避坑清单，不再原地重犯。
- **会自我进化，越用越顺手**：重复踩的坑自动提炼成规则，跑通的复杂任务自动沉淀成可复用的「操作手册（`SKILL.md`）」；过时或低效的旧规则还会定期自动瘦身归档，不让大脑变臃肿。
- **跨会话永不失忆，且支持「以新换旧」**：换新窗口、上下文压缩都不丢长期记忆（数月前的习惯也能秒找回）；你改口新偏好时，系统自动用新规则覆盖旧偏好，永远按你最新想法干活。
- **100% 本地零依赖，隐私可控 + 一键自更新**：核心仅依赖 Python 标准库，所有记忆留在你本地（SQLite + Markdown），不上传第三方云端；内置 `daming-os update`，有新版本随时一键同步。

---

## 30 秒让你的 AI 自己装好

### 最省事的方法：复制一句话发给你的 AI

直接把下面这段话发给 **Muse / OpenClaw / Claude**，AI 会自己读文档完成安装、挂载和体检：

```text
请阅读 https://github.com/dylanma8232-art/Daming-OS ，按文档为我安装并配置 Daming-OS（初始化本地 .daming 记忆目录、挂载 MCP 与生命周期 Hooks），完成后运行 daming-os doctor 验证并告诉我结果。
```

### 手动安装（零改宿主代码）

```bash
pip install "daming-os @ git+https://github.com/dylanma8232-art/Daming-OS.git"
daming-os init --dir ./.daming --integration muse
daming-os mcp-config --target muse --dir ./.daming
```

将输出的 `mcpServers` 与 `hooks` 配置粘贴进宿主配置文件（或直接复用仓库内置的 [`.muse-plugin/plugin.json`](.muse-plugin/plugin.json) 与 [`.muse/hooks.json`](.muse/hooks.json)），即可自动获得：
1. **开机与防失忆自动注入**：新会话启动或对话压缩后，自动召回长期记忆与避坑规则；
2. **报错即记 + 自动进化**：工具失败立刻记入避坑记忆，同类报错重复即当场触发经验进化；
3. **10 个主动记忆与自进化 MCP 工具**：AI 可随时主动查记忆、存经验、强化/遗忘旧偏好、查代码图谱、把成功任务蒸馏成操作手册，以及检测系统更新。

> 其他宿主一键生成配置：`daming-os mcp-config --target openclaw` / `claude-code` / `codex`。

---

## 对比裸跑与云端插件

| 体验维度 | 裸跑 Muse / OpenClaw | 云端记忆插件（SaaS） | **Daming-OS** |
|---|---|---|---|
| **记忆归属与隐私** | 仅当前窗口，关掉易忘 | 记忆上传第三方云端 | **100% 本地 SQLite + Markdown，隐私完全可控** |
| **犯错避坑 & 自我进化** | 无，容易反复踩同一坑 | 只有记忆，不会进化 | **犯错即记 + 成功变操作手册 + 旧技能自动瘦身** |
| **偏好更新（以新换旧）** | 容易新旧混在一起 | 依赖云端付费模型 | **本地自动冲突替换，支持强化与精准遗忘** |
| **零依赖中文检索** | 依赖宿主模型 | 依赖外部 API | **内置中文分词混合召回，离线照样准** |
| **跨宿主与自更新** | 绑定单一工具 | 绑定单一平台 | **Muse / OpenClaw / Claude / Python 通用，一键自更新** |

---

## 底层双闭环架构

Daming-OS 通过统一事件总线将 **长期记忆系统** 与 **自愈成长系统** 串成闭环——所有经过验证的避坑经验与成功操作手册，都会实时回写到记忆库、代码/知识图谱与标准 `SKILL.md` 目录：

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/architecture-zh-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="assets/architecture-zh-light.png">
  <img alt="Daming-OS 长期记忆与自愈成长双闭环架构图" src="assets/architecture-zh-dark.png" width="100%">
</picture>

| 核心能力 | 实现方式与安全保障 |
|---|---|
| **主动记忆与 Hooks** | 零依赖 stdio MCP Server（10 个工具）+ `SessionStart` / `PostToolUse` / `Stop` 声明式钩子 |
| **三层记忆 + 以新换旧** | 热队列即时可搜 + SQLite FTS5 / 中文混合召回 + 可选向量层 + Glacier 冷归档；新偏好自动替代旧偏好 |
| **代码与知识图谱** | 统一 `wiki_edges` 图谱，同时索引 Markdown 双链与 Python AST 模块导入依赖，执行图激活扩散 |
| **避坑进化与操作手册** | 重复异常自动提炼避坑规则；多步成功任务自动蒸馏标准 YAML `SKILL.md`；低效/闲置技能每周自动归档 |
| **安全护栏与一键自更新** | 写入前自动脱敏密钥/Token；代码自修改强制经 AST 沙箱 + 一次性 OTP 审批 + 冷备回滚；`daming-os update` 自动检测升级 |

---

## 进阶接入与可选扩展

<details>
<summary>展开查看：Python 宿主三行挂载、向量/LLM 可选扩展、常驻调度器</summary>

### 自研 Python Bot 三行接入

```bash
daming-os install --host-dir .
```

```python
from daming_bootstrap import daming

session_id = daming.new_session_id()
ctx = daming.before_turn("检索上次确认的发布约束", session_id=session_id)
# 运行宿主模型与工具调用，按需将 ctx["daming_memories"] 注入上下文
daming.after_turn("检索上次确认的发布约束", "已按约束核验通过。", session_id=session_id)
```

### 按需安装可选扩展

```bash
pip install "daming-os[vector] @ git+https://github.com/dylanma8232-art/Daming-OS.git"  # LanceDB 向量支持
pip install "daming-os[llm] @ git+https://github.com/dylanma8232-art/Daming-OS.git"     # LiteLLM 多模型接口
pip install "daming-os[full] @ git+https://github.com/dylanma8232-art/Daming-OS.git"    # 完整可选依赖集
```

### 常驻运行时与多租户适配器

```python
from daming_os import AgentContext, DamingAdapter, DamingRuntime

adapter = DamingAdapter()
ctx = AgentContext(agent_id="my-bot", session_id="session-42", tenant_id="team-core")
memories = adapter.before_turn("核对迁移回滚预案", ctx)
adapter.after_turn("核对迁移回滚预案", "回滚预案已确认。", ctx)

runtime = DamingRuntime("./.daming", skill_dirs=["./skills"])
runtime.start_scheduler(poll_seconds=30)
```

</details>

---

## CLI 命令速查

| 命令 | 用途 |
|---|---|
| `daming-os update [--check]` | 检测 GitHub 最新版本并一键自动升级本地 Daming-OS |
| `daming-os mcp --dir ./.daming` | 启动零依赖 stdio MCP Server（供 Muse / OpenClaw 连接） |
| `daming-os mcp-config --target muse --dir ./.daming` | 一键生成 Muse / OpenClaw / Claude Code / Codex 的 MCP 与 Hook 配置 |
| `daming-os hook <SessionStart\|PostToolUse\|Stop> --dir ./.daming` | 供 `.muse/hooks.json` 调用的生命周期 Hook 入口 |
| `daming-os install --host-dir .` | 在 Python 宿主目录生成隔离 `.daming/`、`daming_bootstrap.py` 并运行冒烟自检 |
| `daming-os init --dir ./.daming --integration muse` | 初始化独立工作区（支持 `muse` / `openclaw` / `claude-code` / `codex` / `langgraph` / `generic`） |
| `daming-os doctor --dir ./.daming` | 执行存储读写、索引完整性与配置健康体检 |
| `daming-os status --dir ./.daming` | 查看当前工作区清单、后台调度状态与最近运行回执 |
| `daming-os maintain --dir ./.daming --consolidate` | 手动触发近期记忆回顾与冷温层整合 |
| `daming-os approvals --dir ./.daming list / issue / approve` | 查看、签发一次性 OTP 并安全放行演化提案进入冷备部署 |

---

## 关于作者

作者：**[dylanma8232-art](https://github.com/dylanma8232-art)** · **[返回个人主页查看更多开源项目 →](https://github.com/dylanma8232-art)**

本项目基于 [CC BY-NC-SA 4.0](LICENSE) 协议开源。欢迎提交 Issue 或 PR（见 [CONTRIBUTING.md](CONTRIBUTING.md)）。
