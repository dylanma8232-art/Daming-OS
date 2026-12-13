<div align="center">

# 大明 OS · AI 长期记忆与自我成长系统

**让 Muse / OpenClaw / 任意 AI 助手记住犯过的错、越用越聪明、换对话永不失忆**

<p>
  <a href="README.md"><img alt="语言: 简体中文" src="https://img.shields.io/badge/语言-简体中文-c8521b?style=flat-square"></a>
  <a href="README_EN.md"><img alt="文档: English" src="https://img.shields.io/badge/文档-English-2b2927?style=flat-square"></a>
  <a href="setup.py"><img alt="Python 3.9+" src="https://img.shields.io/badge/Python-3.9%2B-3776ab?style=flat-square"></a>
  <a href="setup.py"><img alt="零第三方核心依赖" src="https://img.shields.io/badge/核心依赖-零第三方库-2e7d32?style=flat-square"></a>
  <a href="#接入方式"><img alt="MCP Native" src="https://img.shields.io/badge/MCP-原生支持-18181B?style=flat-square"></a>
  <a href="LICENSE"><img alt="许可证: CC BY-NC-SA 4.0" src="https://img.shields.io/badge/License-CC_BY--NC--SA_4.0-b45309?style=flat-square"></a>
</p>

<p>
  <b>跨宿主通用 · 数据保存在运行环境中</b>&nbsp;
  <img alt="Muse" src="https://img.shields.io/badge/Muse-0064E0?style=flat-square">
  <img alt="OpenClaw" src="https://img.shields.io/badge/OpenClaw-DC2626?style=flat-square">
  <img alt="Claude Agents" src="https://img.shields.io/badge/Claude_Agents-D97757?style=flat-square&logo=claude&logoColor=white">
  <img alt="MCP Server" src="https://img.shields.io/badge/MCP_Server-2563EB?style=flat-square">
  <img alt="Custom Python Bots" src="https://img.shields.io/badge/自研_Python_Bot-3776AB?style=flat-square&logo=python&logoColor=white">
</p>

[项目介绍](#项目介绍) · [接入方式](#接入方式) · [底层双闭环架构](#底层双闭环架构) · [CLI 命令速查](#cli-命令速查) · [更新日志](CHANGELOG.md) · [正式发布](https://github.com/dylanma8232-art/Daming-OS/releases)

</div>

---

## 项目介绍

- **犯了错就记住，不再重复踩坑**<br>
  上次合并两张订单表时，AI 把部分订单算了两遍。下次再汇总销售额，它会先按订单号检查有没有重复。

- **会自我进化，越用越顺手**<br>
  你和 AI 一起整理了几次会议纪要，确认了一套好用的流程。以后给它一份新的会议记录，它就能照着这套流程提取决议、列出负责人，还会标出哪些任务没定截止日期。

- **跨会话永不失忆，且支持「以新换旧」**<br>
  以前你要求周报用表格，后来改口说“以后只写三条要点”。下周换个新对话，你只说“照老规矩写周报”，AI 就会按最新要求写三条。

对于有明确验收标准的重复任务，个人版 Muse 可以在核对结果后保存操作手册。下次复用后可回报成败，同一版本连续失败两次就暂停推荐。[查看流程复用真机验收](MUSE_R6.md)

若助手核实错误来自手册本身，可以报告根因并立即隔离该版本。隔离期间，MCP 的 `get_skill` 也无法读取这本手册。只有失败样例和另一组对照的实测值都符合预期，才恢复推荐。助手负责实际复算，大明 OS 核对它提交的结果。[修订流程与真机验收](MUSE_R7.md)

## 接入方式

在运行助手的环境里安装大明 OS。在源码目录执行 `python3 -m pip install .`，或安装对应的 wheel。

| 宿主 | 安装后执行 | 生效条件 |
|---|---|---|
| Meta Muse 个人助手 | `daming-os muse install-skill` | 在 Muse 的虚拟机内执行，确认能发现并调用技能 |
| Meta Muse Code | `daming-os init --dir ./.daming --integration muse`，再执行 `daming-os mcp-config --target muse --dir ./.daming` | 合并配置，重启会话检查 /mcp |
| OpenClaw、Claude Code、Codex | `daming-os mcp-config --target openclaw`，按需换成 claude-code 或 codex | 按宿主配置加载 |

可选离线语义检索适合换说法、跨语言查询。在源码目录运行 `python3 -m pip install '.[semantic]'`，再运行 `daming-os muse install-model`。Muse Code 可在项目根执行 `daming-os muse install-code-skill`，让助手在重复工作前主动检查项目约定。

**减少重复加载**　macOS 和 Linux 安装模型后可执行 `daming-os muse warm`，让不同命令复用本机模型。用 `daming-os muse model-status` 查看状态，`daming-os muse cool` 停用。空闲 20 分钟会释放模型，下次需要时重新加载。

**让查询少打扰**　个人版的记忆保存在 Muse 云端虚拟机里。按[接入说明](MUSE.md)配置工作区启动约定后，新开对话试写一份周报，检查是否直接给出符合惯例的成稿。[个人版真机验收](MUSE_R5.md)观察到了主动查询和静默回复，实际表现取决于宿主。另见[多语言检索模拟](MUSE_R4.md)。

---

## 底层双闭环架构

Daming-OS 通过统一事件总线将 **长期记忆系统** 与 **自愈成长系统** 串成闭环——失败事件用于复盘，成功手册保存在当前工作区，记忆按主题检索：

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/architecture-zh-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="assets/architecture-zh-light.png">
  <img alt="Daming-OS 长期记忆与自愈成长双闭环架构图" src="assets/architecture-zh-dark.png" width="100%">
</picture>

| 核心能力 | 实现方式与安全保障 |
|---|---|
| **主动记忆与 Hooks** | 零依赖 stdio MCP Server（11 个工具）+ `SessionStart` / `PostToolUse` / `Stop` 声明式钩子 |
| **三层记忆 + 以新换旧** | 热队列即时可搜 + SQLite FTS5 / 中文混合召回 + 可选向量层 + Glacier 冷归档；新偏好自动替代旧偏好 |
| **代码与知识图谱** | 统一 `wiki_edges` 图谱，同时索引 Markdown 双链与 Python AST 模块导入依赖，执行图激活扩散 |
| **避坑进化与操作手册** | 重复异常生成待复核经验；调用方提供通过验收的步骤和结果后生成 `SKILL.md`；低效/闲置技能每周自动归档 |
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
| `daming-os hook <SessionStart\|UserPromptSubmit\|PostToolUse\|PostToolUseFailure\|Stop> --dir ./.daming` | 供 `.muse/hooks.json` 调用的生命周期 Hook 入口 |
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
