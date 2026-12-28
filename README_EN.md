<div align="center">

# Daming-OS

**Local memory and verified playbooks for AI assistants**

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

Personal Muse uses Daming for corrections, playbook versions and reuse feedback. Current instructions take priority. Muse native memory is authoritative. Flag conflicts, discard stale results and avoid duplicating routine facts. Use only on explicit Daming requests or explicit reuse of a named playbook. Ordinary tasks skip it. Without invocation there is no injection or capture. Show the target, summary and impact before writes and await confirmation. The reviewer reports both success and failure in the original task thread with the finish receipt or missing consent. For confirmed logic errors, obtain consent and immediately report failure with evidence to quarantine, then repair and verify.

## Setup

Run this block from the source root inside the Muse VM. Requires Python 3.9+, venv, SQLite FTS5, a persistent writable HOME and access to build dependencies. The isolated install works with PEP 668.

```sh
python3 -m venv "$HOME/.venvs/daming" &&
"$HOME/.venvs/daming/bin/python" -m pip install --no-deps . &&
"$HOME/.venvs/daming/bin/daming-os" muse install-skill
```

Check doctor.ok, workspace, path and on_path. If PATH lacks the command or points to an old install, use the absolute command above or run `source "$HOME/.venvs/daming/bin/activate"`. The installer prefers an existing `~/workspace/custom-skills`, falling back to `~/workspace/skills`. Restart the session, check discovery and run the installed example. Back up before upgrading, reinstall the package and skill, remove startup rules requiring routine lookup or automatic writes, and merge customized skills manually. For existing libraries supply `--dir /absolute/path` at installation and on subsequent calls. The default is `~/.daming/muse-personal` under the current HOME. Ordinary calls reject uninitialized workspaces. Separate clients by workspace. Recalled text enters host context.

- `daming-os muse catalog` lists available playbooks. On misses recall can suggest partial matches. Confirm the project before querying the full task name. Paraphrases and cross-language matches are unreliable without a semantic model. Use `search_content:true` for literal search of up to ten current preference records, excluding cold archives.
- remember accepts 12000 characters including key and separator. Split longer records across distinct keys and check verified. Aliases merge unless `replace_aliases:true`. Default recall limits are 2400 characters for preferences and 1000 for playbooks. Retry truncated results with `max_chars:12000`. Use `full_playbook:true` for complete playbooks. Never run incomplete steps.
- forget removes the active item by item_id and its preference Wiki page. Optional `purge_session:true` attempts to remove dedicated session journals and hot files. Check removed and retained. Manage older versions, other logs, playbooks, vectors, backups and native memory separately.
- Personal CLI runs on demand. Run maintain manually or configure host scheduling. Per workspace, doctor shows storage, maintenance never run and seven-day CLI recall/finish calls including retries and tests. New personal preferences skip hash vectors. Existing files remain.
- `DAMING_READ_ONLY=1` or global `--read-only` permits only status and current personal preference recall without counting calls. This applies to the CLI. Obtain separate consent for `muse install-model --confirm`, `muse warm --confirm` and `update --confirm`. Install optional semantic dependencies inside the venv with `python -m pip install '.[semantic]'`. Use model-status to inspect and cool to disable reuse.
- The skill registers in one host. Check side chats and scheduled jobs separately. Muse Code supports `daming-os muse install-code-skill` with [separate project MCP and optional Hooks](MUSE.md). Stop can capture conversations. For OpenClaw, Claude Code and Codex use `daming-os mcp-config --target openclaw`, substituting claude-code or codex. agy remains unverified.

---

## Dual-Loop Architecture

| Capability | Engineering Guarantees |
|---|---|
| **Active Memory MCP & Hooks** | Zero-dep stdio MCP server (11 tools) + `SessionStart` / `PostToolUse` / `Stop` declarative hooks |
| **Tiered Memory + Supersede** | Immediate hot-queue recall, SQLite FTS5 + CJK bigram + optional vector search, automatic preference superseding & Glacier archiving |
| **Code & Knowledge Graph** | Unified `wiki_edges` graph indexing both Markdown wikilinks and Python AST import dependencies |
| **Self-Evolution & Skill Pruning** | Instant mistake guardrails, multi-step success playbooks (`SKILL.md`), scheduled or manual stale-skill archiving |
| **Safety & Self-Update** | Automatic secret redaction, AST sandbox + one-time OTP approval + atomic rollback, and `daming-os update --confirm` |

---

## CLI Reference

| Command | Purpose |
|---|---|
| `daming-os update --check` | Check releases. Upgrade separately with `daming-os update --confirm` |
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
