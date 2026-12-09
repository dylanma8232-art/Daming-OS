<div align="center">

# Daming-OS (`Daming-OS`)

**Give Muse, OpenClaw, or Any AI Agent Persistent Local Memory, Mistake Recall & Self-Evolving Skills**

<p>
  <a href="README.md"><img alt="Language: 简体中文" src="https://img.shields.io/badge/语言-简体中文-c8521b?style=flat-square"></a>
  <a href="README_EN.md"><img alt="Docs: English" src="https://img.shields.io/badge/Language-English-2b2927?style=flat-square"></a>
  <a href="https://github.com/dylanma8232-art/Daming-OS/releases/latest"><img alt="Release" src="https://img.shields.io/github/v/release/dylanma8232-art/Daming-OS?display_name=tag&style=flat-square"></a>
  <a href="setup.py"><img alt="Python 3.9+" src="https://img.shields.io/badge/Python-3.9%2B-3776ab?style=flat-square"></a>
  <a href="setup.py"><img alt="Zero Core Dependencies" src="https://img.shields.io/badge/Core_Deps-Zero-2e7d32?style=flat-square"></a>
  <a href="#30-second-setup-let-your-ai-install-it"><img alt="MCP Native" src="https://img.shields.io/badge/MCP-Native-18181B?style=flat-square"></a>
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

[What You Get](#what-you-get) · [30-Second Setup](#30-second-setup-let-your-ai-install-it) · [Architecture](#dual-loop-architecture) · [CLI Reference](#cli-reference) · [Changelog](CHANGELOG.md)

</div>

---

## What You Get

Personal AI bots like **Muse** and **OpenClaw** tend to forget decisions across sessions and repeat the same mistakes. **`Daming-OS`** is a battle-tested, zero-core-dependency local memory and self-evolution runtime that gives your agent four immediate superpowers:

- **Never repeat the same mistake**: Tool errors and failures are persisted immediately as high-priority guardrails and re-injected at the start of future sessions.
- **Continuous self-evolution**: Recurring issues distill into rules, successful multi-step tasks turn into reusable `SKILL.md` playbooks, and stale or low-performing skills are automatically pruned.
- **Cross-session memory with automatic superseding**: Recall decisions from months ago even after context compaction; when your preferences change, newer memories automatically supersede conflicting older ones.
- **100% local, zero core deps & one-command self-update**: Everything stays on your machine (SQLite + Markdown) with secret redaction, OTP-gated evolution rollback, and `daming-os update`.

---

## 30-Second Setup: Let Your AI Install It

### Easiest Way: Send One Sentence to Your AI Bot

Paste this prompt into **Muse / OpenClaw / Claude** and let the agent install and verify everything for you:

```text
Read https://github.com/dylanma8232-art/Daming-OS and install/configure Daming-OS for this environment (initialize local .daming memory state, configure MCP and lifecycle hooks), then run daming-os doctor to verify and report the result.
```

### Manual Setup (Zero Host Code Changes)

```bash
pip install "daming-os @ git+https://github.com/dylanma8232-art/Daming-OS.git"
daming-os init --dir ./.daming --integration muse
daming-os mcp-config --target muse --dir ./.daming
```

Paste the generated `mcpServers` and `hooks` block into your host settings (or use the bundled [`.muse-plugin/plugin.json`](.muse-plugin/plugin.json) and [`.muse/hooks.json`](.muse/hooks.json)). Also supports `--target openclaw | claude-code | codex`.

---

## Dual-Loop Architecture

| Capability | Engineering Guarantees |
|---|---|
| **Active Memory MCP & Hooks** | Zero-dep stdio MCP server (10 tools) + `SessionStart` / `PostToolUse` / `Stop` declarative hooks |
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
