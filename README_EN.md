<div align="center">

# Daming-OS (`Daming-OS`)

**Give Muse, OpenClaw, or Any AI Agent Persistent Local Memory, Mistake Recall & Self-Evolving Skills**

<p>
  <a href="README.md"><img alt="Language: 简体中文" src="https://img.shields.io/badge/语言-简体中文-c8521b?style=flat-square"></a>
  <a href="README_EN.md"><img alt="Docs: English" src="https://img.shields.io/badge/Language-English-2b2927?style=flat-square"></a>
  <a href="https://github.com/dylanma8232-art/Daming-OS/releases/latest"><img alt="Release" src="https://img.shields.io/github/v/release/dylanma8232-art/Daming-OS?display_name=tag&style=flat-square"></a>
  <a href="setup.py"><img alt="Python 3.9+" src="https://img.shields.io/badge/Python-3.9%2B-3776ab?style=flat-square"></a>
  <a href="setup.py"><img alt="Zero Core Dependencies" src="https://img.shields.io/badge/Core_Deps-Zero-2e7d32?style=flat-square"></a>
  <a href="#muse-setup"><img alt="MCP Native" src="https://img.shields.io/badge/MCP-Native-18181B?style=flat-square"></a>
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

[What You Get](#what-you-get) · [Muse setup](#muse-setup) · [Architecture](#dual-loop-architecture) · [CLI Reference](#cli-reference) · [Changelog](CHANGELOG.md)

</div>

---

## What You Get

Use explicit preference keys for corrections and save reusable steps after checking the result. Daming uses independent storage in the runtime environment.

## Muse setup

Install this checkout with `python3 -m pip install .` or use the matching wheel.

- Personal Muse runs in its own cloud VM. Run `daming-os muse install-skill` there and check that the host discovers the skill. It runs on demand.
- Muse Code uses `daming-os init --dir ./.daming --integration muse` and `daming-os mcp-config --target muse --dir ./.daming`. Merge the snippet into settings, keeping one server map and a single hook source. Check /mcp in a new session.
- MCP distill_playbook now requires verified=true, two or more steps and an observed outcome. The caller supplies this evidence.
- For local multilingual retrieval, install `python3 -m pip install '.[semantic]'`, then run `daming-os muse install-model`. Run `daming-os muse install-code-skill` in a Muse Code project to install recall instructions.
- See [integration](MUSE.md) and [semantic recall and skill selection results](MUSE_R4.md). Real Muse model behavior is unverified.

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
| `daming-os hook <SessionStart\|PostToolUse\|Stop> --dir ./.daming` | Execute declarative lifecycle hooks from stdin JSON |
| `daming-os install --host-dir .` | Install isolated `.daming/` state, `daming_bootstrap.py`, and run smoke check |
| `daming-os init --dir ./.daming --integration muse` | Initialize workspace (`muse`, `openclaw`, `claude-code`, `codex`, `langgraph`, `generic`) |
| `daming-os status / doctor / maintain / approvals` | Inspect health, consolidate memory, and manage OTP-gated evolution proposals |

---

## Author

Author: **[dylanma8232-art](https://github.com/dylanma8232-art)** · **[View more open-source projects →](https://github.com/dylanma8232-art)**

Licensed under [CC BY-NC-SA 4.0](LICENSE). Contributions welcome (see [CONTRIBUTING.md](CONTRIBUTING.md)).
