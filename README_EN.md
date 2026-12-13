<div align="center">

# Daming-OS

**Give AI assistants long-term memory across chats and the ability to learn from mistakes and reuse proven solutions.**

<p>
  <a href="README.md"><img alt="Language: 简体中文" src="https://img.shields.io/badge/语言-简体中文-c8521b?style=flat-square"></a>
  <a href="README_EN.md"><img alt="Docs: English" src="https://img.shields.io/badge/Language-English-2b2927?style=flat-square"></a>
  <a href="setup.py"><img alt="Python 3.9+" src="https://img.shields.io/badge/Python-3.9%2B-3776ab?style=flat-square"></a>
  <a href="setup.py"><img alt="Zero Core Dependencies" src="https://img.shields.io/badge/Core_Deps-Zero-2e7d32?style=flat-square"></a>
  <a href="#setup"><img alt="MCP Native" src="https://img.shields.io/badge/MCP-Native-18181B?style=flat-square"></a>
  <a href="LICENSE"><img alt="License: CC BY-NC-SA 4.0" src="https://img.shields.io/badge/License-CC_BY--NC--SA_4.0-b45309?style=flat-square"></a>
</p>

<p>
  <b>Host-Neutral · 100% Local-First</b>&nbsp;
  <img alt="Muse" src="https://img.shields.io/badge/Muse-0064E0?style=flat-square">
  <img alt="OpenClaw" src="https://img.shields.io/badge/OpenClaw-DC2626?style=flat-square">
  <img alt="Claude Agents" src="https://img.shields.io/badge/Claude_Agents-D97757?style=flat-square&logo=claude&logoColor=white">
  <img alt="MCP Server" src="https://img.shields.io/badge/MCP_Server-2563EB?style=flat-square">
  <img alt="Python Bots" src="https://img.shields.io/badge/Python_Bots-3776AB?style=flat-square&logo=python&logoColor=white">
</p>

[Overview](#overview) · [Setup](#setup) · [Architecture](#dual-loop-architecture) · [CLI Reference](#cli-reference) · [Changelog](CHANGELOG.md) · [Releases](https://github.com/dylanma8232-art/Daming-OS/releases)

</div>

---

## Overview

Daming-OS helps AI assistants remember decisions across conversations and improve how they handle recurring tasks. It works with OpenClaw, Muse, Claude Code, Codex, and custom Python agents.

### Long-term memory

Your assistant can look up preferences, project decisions, and the reasons behind them in a new chat. If you switch your weekly report from a table to three bullet points, the new format becomes the default. Ask for a table just this week and your usual format stays in place.

### Learning from experience

When a task fails, the assistant can record what went wrong and check for the same problem next time. Once a fix works, it can save the verified steps as a playbook. If that playbook fails twice in a row, Daming-OS stops recommending it.

For example, if a monthly report missed orders because two files used different time zones, the assistant can reuse the verified fix next month by aligning time zones before counting orders.

## Setup

Install this checkout with `python3 -m pip install .` or use the matching wheel.

- For OpenClaw, run `daming-os mcp-config --target openclaw` and load the generated configuration in your host. For Claude Code or Codex, use `claude-code` or `codex` as the target.
- Personal Muse runs in its own cloud VM. Run `daming-os muse install-skill` there and check that the host discovers the skill. It runs on demand.
- Muse Code uses `daming-os init --dir ./.daming --integration muse` and `daming-os mcp-config --target muse --dir ./.daming`. Merge the snippet into settings, keeping one server map and a single hook source. Check /mcp in a new session.
- MCP distill_playbook requires verified=true, two or more steps and an observed outcome. The caller supplies this evidence.
- For local multilingual retrieval, install `python3 -m pip install '.[semantic]'`, then run `daming-os muse install-model`. Run `daming-os muse install-code-skill` in a Muse Code project to install recall instructions.
- On macOS and Linux, run `daming-os muse warm` after model installation to share the local encoder across CLI calls. Check `daming-os muse model-status` or disable reuse with `daming-os muse cool`. The worker exits after 20 idle minutes and reloads on demand.
- For quiet lookups, follow the [startup instructions](MUSE.md) in the host workspace and test in a new conversation. A [personal Muse trial](MUSE_R5.md) showed proactive recall without progress messages. Behavior depends on the host. See also the [multilingual simulation](MUSE_R4.md).

---

## Dual-Loop Architecture

| Capability | Engineering Guarantees |
|---|---|
| **Active Memory MCP & Hooks** | Zero-dep stdio MCP server (11 tools) + `SessionStart` / `PostToolUse` / `Stop` declarative hooks |
| **Tiered Memory + Supersede** | Immediate hot-queue recall, SQLite FTS5 + CJK bigram + optional vector search, automatic preference superseding & Glacier archiving |
| **Code & Knowledge Graph** | Unified `wiki_edges` graph indexing both Markdown wikilinks and Python AST import dependencies |
| **Self-Evolution & Skill Pruning** | Instant mistake guardrails, multi-step success playbooks (`SKILL.md`), weekly stale-skill archiving |
| **Safety & Self-Update** | Automatic secret redaction, AST sandbox + one-time OTP approval + atomic rollback, and `daming-os update` |

---

## CLI Reference

| Command | Purpose |
|---|---|
| `daming-os update [--check]` | Check GitHub releases/tags and self-update local installation |
| `daming-os mcp --dir ./.daming` | Run zero-dependency stdio MCP server |
| `daming-os mcp-config --target muse --dir ./.daming` | Generate ready-to-paste MCP + Hook config (`muse` / `openclaw` / `claude-code` / `codex`) |
| `daming-os hook <SessionStart\|UserPromptSubmit\|PostToolUse\|PostToolUseFailure\|Stop> --dir ./.daming` | Execute declarative lifecycle hooks from stdin JSON |
| `daming-os install --host-dir .` | Install isolated `.daming/` state, `daming_bootstrap.py`, and run smoke check |
| `daming-os init --dir ./.daming --integration muse` | Initialize workspace (`muse`, `openclaw`, `claude-code`, `codex`, `langgraph`, `generic`) |
| `daming-os status / doctor / maintain / approvals` | Inspect health, consolidate memory, and manage OTP-gated evolution proposals |

---

## Author

Author: **[dylanma8232-art](https://github.com/dylanma8232-art)** · **[View more open-source projects →](https://github.com/dylanma8232-art)**

Licensed under [CC BY-NC-SA 4.0](LICENSE). Contributions welcome (see [CONTRIBUTING.md](CONTRIBUTING.md)).
