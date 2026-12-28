<div align="center">

# 大明 OS · AI 长期记忆与自我成长系统

**为 AI 助手保存本地记忆与可复验的操作手册**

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

个人版 Muse 用大明补充纠错、手册版本和复用反馈。当前指示优先，Muse 原生记忆是正本。冲突时说明差异，弃用大明旧值，不复制日常事实。仅在用户明确点名大明或要求按老规矩复用指定手册时调用。普通任务跳过，未调用就不会注入或记录。写入前展示目标、内容摘要和影响，等用户确认。验收者在原任务线程报告成功或失败，附 finish 回执或说明未获授权。确认手册逻辑错误后，经确认立即上报 failure 隔离，再用 repair 和 verify 复验。

## 接入方式

在 Muse 虚拟机的源码根目录执行以下整段。需要 Python 3.9+、venv、SQLite FTS5、持久可写 HOME 和可获取的构建依赖。隔离安装适用于 PEP 668。

```sh
python3 -m venv "$HOME/.venvs/daming" &&
"$HOME/.venvs/daming/bin/python" -m pip install --no-deps . &&
"$HOME/.venvs/daming/bin/daming-os" muse install-skill
```

查看 doctor.ok、workspace、path 和 on_path。PATH 为空或指向旧版时用上面的绝对命令，或先执行 `source "$HOME/.venvs/daming/bin/activate"`。安装器优先选已有的 `~/workspace/custom-skills`，否则用 `~/workspace/skills`。重启会话，确认技能可见，按安装后的示例查询。升级前备份，重装包与技能，移除旧启动约定中要求每轮查库或自动写入的规则。自改技能需人工合并。已有库在安装和后续调用时都加 `--dir /绝对路径`，否则取当前 HOME 下的 `~/.daming/muse-personal`。普通操作遇未初始化库会拒绝。不同客户分库，召回内容会进入宿主上下文。

- `daming-os muse catalog` 列可用手册。recall 未命中时可返回词片段候选，先核对项目再用完整任务名查询。无语义模型时同义改写、跨语言无保证。传 `search_content:true` 可按字面搜索当前偏好正文，最多十条，不查冷归档。
- remember 单条含键与分隔符最多 12000 字符，超限需分块，用不同键并核对 verified。更新默认合并别名，`replace_aliases:true` 显式替换。recall 默认偏好 2400、手册 1000 字符。见 truncated 时用 `max_chars:12000` 重查，手册可用 `full_playbook:true` 取全文，不执行残缺步骤。
- forget 按 item_id 移除活动条目和对应偏好 Wiki 页。可选 `purge_session:true` 尝试删除专属会话日志与热文件。核对 removed 和 retained，历史版本、其他日志、手册、向量、备份和宿主记忆需另管。
- 个人 CLI 按需运行。维护需手动执行 maintain 或另配宿主调度。doctor 按库报告体积、未运行的维护和近七天 CLI recall/finish 调用，含测试与重试。个人版不再为新偏好生成哈希向量，旧文件保留。
- `DAMING_READ_ONLY=1` 或全局 `--read-only` 仅允许 status 和个人 recall 的当前偏好查询，不计数。此开关限 CLI。下载模型 `muse install-model --confirm`、预热 `muse warm --confirm`、升级 `update --confirm` 均须单独授权。可选语义依赖在虚拟环境安装 `python -m pip install '.[semantic]'`。用 model-status 查看、cool 关闭复用。
- 个人技能不跨宿主登记，旁聊、定时任务需分别核实。Muse Code 可用 `daming-os muse install-code-skill`，项目 MCP 与自动 Hooks 需[单独配置](MUSE.md)，Stop 可能保存对话。OpenClaw、Claude Code、Codex 各用 `daming-os mcp-config --target openclaw` 并按需换成 claude-code 或 codex。agy 未验证。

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
| **避坑进化与操作手册** | 重复异常生成待复核经验；调用方提供通过验收的步骤和结果后生成 `SKILL.md`；低效/闲置技能由周维护归档 |
| **安全护栏与一键自更新** | 写入前自动脱敏密钥/Token；代码自修改强制经 AST 沙箱 + 一次性 OTP 审批 + 冷备回滚；`daming-os update --confirm` 自动检测升级 |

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
| `daming-os update --check` | 检测 GitHub 版本，升级另用 `daming-os update --confirm` |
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
