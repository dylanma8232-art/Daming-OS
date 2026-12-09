<div align="center">

# Daming-OS (`Daming-OS`)

**Local-First Persistent Memory, Self-Correcting Recall & Self-Evolving Skill OS for Muse, MuseBot, OpenClaw & MCP Agents**

<p>
  <a href="README.md"><img alt="Language: 简体中文" src="https://img.shields.io/badge/语言-简体中文-c8521b?style=flat-square"></a>
  <a href="README_EN.md"><img alt="Docs: English" src="https://img.shields.io/badge/Language-English-2b2927?style=flat-square"></a>
  <a href="https://github.com/dylanma8232-art/Daming-OS/releases/latest"><img alt="Release" src="https://img.shields.io/github/v/release/dylanma8232-art/Daming-OS?display_name=tag&style=flat-square"></a>
  <a href="setup.py"><img alt="Python 3.9+" src="https://img.shields.io/badge/Python-3.9%2B-3776ab?style=flat-square"></a>
  <a href="setup.py"><img alt="Zero Core Dependencies" src="https://img.shields.io/badge/Core_Deps-Zero-2e7d32?style=flat-square"></a>
  <a href="#30-second-setup-for-muse-code--openclaw--mcp"><img alt="MCP Native" src="https://img.shields.io/badge/MCP-Native-18181B?style=flat-square"></a>
  <a href="LICENSE"><img alt="License: CC BY-NC-SA 4.0" src="https://img.shields.io/badge/License-CC_BY--NC--SA_4.0-b45309?style=flat-square"></a>
</p>

<p>
  <b>Host-Neutral · Local-First</b>&nbsp;
  <img alt="Muse" src="https://img.shields.io/badge/Muse-0064E0?style=flat-square">
  <img alt="MuseBot" src="https://img.shields.io/badge/MuseBot-1D4ED8?style=flat-square">
  <img alt="OpenClaw" src="https://img.shields.io/badge/OpenClaw-DC2626?style=flat-square">
  <img alt="Claude Agents" src="https://img.shields.io/badge/Claude_Agents-D97757?style=flat-square&logo=claude&logoColor=white">
  <img alt="MCP Server" src="https://img.shields.io/badge/MCP_Server-2563EB?style=flat-square">
  <img alt="Custom Python Agents" src="https://img.shields.io/badge/Python_Bots-3776AB?style=flat-square&logo=python&logoColor=white">
</p>

[Why Daming-OS](#why-daming-os) · [30-Second Setup](#30-second-setup-for-muse-code--openclaw--mcp) · [Architecture](#dual-loop-architecture) · [CLI Reference](#cli-reference) · [Changelog](CHANGELOG.md)

</div>

---

## Why Daming-OS

Running personal AI bots like **Muse**, **MuseBot**, or **OpenClaw** on long-horizon tasks hits three recurring failure modes:

- **Cross-session amnesia & post-compaction drift**: Decisions and project constraints vanish when you open a new session or after context compaction.
- **Repeated mistakes with no skill compounding**: Tool failures loop in-place instead of distilling verified lessons into reusable `SKILL.md` workflows.
- **Cloud lock-in for memory**: SaaS memory plugins push private project history to external clouds and lock you into one vendor.

**`Daming-OS v2.0`**—battle-tested on OpenClaw for months of continuous long-term memory—brings a **zero-core-dependency, 100% local** Active Memory MCP server (with self-correcting `memory_feedback` & `memory_forget`), declarative lifecycle hooks, and OTP-gated self-evolution loop to **Muse, MuseBot, OpenClaw, and custom Python AI bots**.

---

## 30-Second Setup for Muse / MuseBot / OpenClaw / MCP

### Easiest Way: Send One Sentence to Your AI Bot

Paste this prompt into **Muse / MuseBot / OpenClaw / Claude** and let the agent install and verify everything for you:

```text
Read https://github.com/dylanma8232-art/Daming-OS and install/configure Daming-OS for this environment (initialize local .daming memory state, configure MCP and lifecycle hooks), then run daming-os doctor to verify and report the result.
```

### Option 1: Manual Setup for Muse Code / OpenClaw / Claude Code (No Host Code Changes)

```bash
pip install "daming-os @ git+https://github.com/dylanma8232-art/Daming-OS.git"
daming-os init --dir ./.daming --integration muse
daming-os mcp-config --target muse --dir ./.daming
```

Paste the generated `mcpServers` and `hooks` block into `~/.config/muse/settings.json` (or use the bundled [`.muse-plugin/plugin.json`](.muse-plugin/plugin.json) and [`.muse/hooks.json`](.muse/hooks.json)):
- **Active Memory MCP tools**: `memory_recall`, `memory_store`, `memory_feedback`, `memory_forget`, `memory_graph`, `record_growth_signal`, `list_skills`, `get_skill`.
- **Anti-compaction hooks**: `SessionStart` re-injects cross-session memory and evolved rules via `hookSpecificOutput.additionalContext`; `PostToolUse` records tool failures as GEP growth signals; `Stop` persists and indexes new turn knowledge immediately.

Also supports `daming-os mcp-config --target openclaw | claude-code | codex`.

### Option 2: Python Agent In-Process Mount

```bash
daming-os install --host-dir .
```

```python
from daming_bootstrap import daming

session_id = daming.new_session_id()
ctx = daming.before_turn("Check release gate constraints", session_id=session_id)
daming.after_turn("Check release gate constraints", "Verified.", session_id=session_id)
```

---

## Dual-Loop Architecture

| Subsystem | Key Capabilities | v2.0 Guarantees |
|---|---|---|
| **Active Memory MCP** | **Zero-dep stdio MCP Server** | 10 standard MCP tools (recall, store, feedback, forget, graph, growth signals, skills, SOP playbook distillation, update check) |
| **Declarative Hooks** | **`SessionStart` / `PostToolUse` / `Stop`** | Native Muse / Claude hook schema; tool mistakes are persisted immediately and trigger cross-process self-evolution |
| **Memory 3.0 + Code KG** | **Hot → Warm → Glacier + Supersede** | Cross-session recall, immediate hot-queue search, automatic preference superseding, CJK bigram + FTS5 + AST code dependency graph |
| **Growth & Self-Healing 2.0** | **Mistake Guardrails + Playbooks + Pruning** | Recurring failure guardrails, multi-step success playbooks (`SKILL.md`), weekly stale-skill pruning, OTP-gated rollback & `daming-os update` |

---

## CLI Reference

| Command | Purpose |
|---|---|
| `daming-os mcp --dir ./.daming` | Run zero-dependency stdio MCP server |
| `daming-os mcp-config --target muse --dir ./.daming` | Generate ready-to-paste MCP + Hook config (`muse` / `openclaw` / `claude-code` / `codex`) |
| `daming-os hook <SessionStart\|PostToolUse\|Stop> --dir ./.daming` | Execute declarative lifecycle hooks from stdin JSON |
| `daming-os install --host-dir .` | Install isolated `.daming/` state, `daming_bootstrap.py`, and run smoke check |
| `daming-os init --dir ./.daming --integration muse` | Initialize workspace (`muse`, `openclaw`, `claude-code`, `codex`, `langgraph`, `generic`) |
| `daming-os update [--check]` | Check GitHub releases/tags and self-update local installation |
| `daming-os status / doctor / maintain / approvals` | Inspect health, consolidate memory, and manage OTP-gated evolution proposals |

---

## Author

Author: **[dylanma8232-art](https://github.com/dylanma8232-art)** · **[View more open-source projects →](https://github.com/dylanma8232-art)**

Licensed under [CC BY-NC-SA 4.0](LICENSE). Contributions welcome (see [CONTRIBUTING.md](CONTRIBUTING.md)).
