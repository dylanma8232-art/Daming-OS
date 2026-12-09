"""Declarative hook runner & config generator for Muse Code, OpenClaw, and Claude Code.

Translates standard CLI hook payloads (SessionStart, PostToolUse, Stop) into
Daming OS Active Memory recall, post-compaction re-injection, and GEP growth capture.
"""
from __future__ import annotations

import json
import shlex
import sys
from pathlib import Path
from typing import Any, Dict, Optional

from .adapter import AgentContext
from .memory.core import QueryOptions
from .memory.governance import MemoryScope
from .runtime import DamingRuntime

HOOK_EVENTS = ("SessionStart", "PostToolUse", "Stop")
MCP_TARGETS = ("muse", "openclaw", "claude-code", "codex")


def _extract_agent_id(payload: Dict[str, Any], workspace: Path) -> str:
    if payload.get("agent_id"):
        return str(payload["agent_id"])
    cwd = payload.get("cwd")
    if isinstance(cwd, str) and cwd.strip():
        return Path(cwd).name or "default-agent"
    return workspace.resolve().parent.name or "default-agent"


def run_hook_event(workspace: str, event: str, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Execute a single declarative hook event and return host-compatible JSON."""
    if event not in HOOK_EVENTS:
        raise ValueError(f"unsupported hook event: {event} (expected one of {', '.join(HOOK_EVENTS)})")
    data = payload if isinstance(payload, dict) else {}
    root = Path(workspace).resolve()
    agent_id = _extract_agent_id(data, root)
    session_id = str(data.get("session_id") or "default-session")
    tenant_id = data.get("tenant_id")

    runtime = DamingRuntime(str(root))
    try:
        if event == "SessionStart":
            query = str(data.get("prompt") or data.get("query") or f"{agent_id} constraints decisions memory")
            scope = MemoryScope(tenant_id=tenant_id, agent_id=agent_id, session_id=None)
            memories = runtime.adapter.memory.query(query, options=QueryOptions(top_k=5, max_chars=1600, scope=scope))
            # Also include top recent items for this agent when query has no keyword overlap yet
            if not memories:
                recent = runtime.adapter.memory.sqlite_manager.get_top_items(limit=5)
                if recent:
                    ids = [item["item_id"] for item in recent]
                    contents = runtime.adapter.memory.sqlite_manager.get_items_meta(ids)
                    from .memory.db import get_markdown_contents
                    texts = get_markdown_contents(ids, runtime.adapter.memory.sqlite_manager)
                    for item in recent:
                        item_id = item["item_id"]
                        meta = (contents.get(item_id) or {}).get("metadata", {})
                        if meta.get("agent_id") in (None, agent_id) and texts.get(item_id):
                            memories.append({"id": item_id, "content": texts[item_id][:800]})
            skill_ctx = runtime._skill_context(query, AgentContext(agent_id=agent_id, session_id=session_id, tenant_id=tenant_id))

            sections = []
            if memories:
                lines = [f"- {m.get('content', '').strip()[:600]}" for m in memories if m.get("content")]
                if lines:
                    sections.append("## Daming-OS Long-Term Memory\n" + "\n".join(lines))
            if skill_ctx:
                sections.append("## Daming-OS Evolved Rules & Skills\n" + skill_ctx[:1600])

            additional_context = "\n\n".join(sections)
            return {
                "ok": True,
                "event": event,
                "recalled": len(memories),
                "hookSpecificOutput": {
                    "hookEventName": "SessionStart",
                    "additionalContext": additional_context,
                },
            }

        if event == "PostToolUse":
            tool_name = str(data.get("tool_name") or data.get("tool") or "tool")
            tool_error = data.get("error") or data.get("tool_error")
            tool_resp = data.get("tool_response")
            exit_code = None
            if isinstance(tool_resp, dict):
                exit_code = tool_resp.get("exit_code", tool_resp.get("exitCode"))
                if not tool_error and tool_resp.get("is_error"):
                    tool_error = tool_resp.get("stderr") or tool_resp.get("error") or "tool error"
            if tool_error or (isinstance(exit_code, int) and exit_code != 0):
                ctx = AgentContext(agent_id=agent_id, session_id=session_id, tenant_id=tenant_id,
                                   metadata={"tool_name": tool_name, "source": "hook"})
                detail = f"[{tool_name}] {tool_error or f'exit_code={exit_code}'}"
                runtime.adapter.record_signal("task_failure", detail[:1000], ctx)

                # Immediately persist the mistake as a high-importance lesson so
                # future sessions remember what went wrong and avoid repeating it.
                scope = MemoryScope(tenant_id=tenant_id, agent_id=agent_id, session_id=session_id)
                mistake_text = f"[Past Mistake / Guardrail] Tool {tool_name} failed: {detail[:800]}"
                runtime.adapter.memory.store(
                    mistake_text,
                    metadata={"category": "error_lesson", "importance": 0.85, "tool_name": tool_name, "source": "hook"},
                    session_key=session_id,
                    scope=scope,
                )
                runtime.adapter.memory.promote_pending_memories()

                # Cross-process self-evolution: reconcile recent events so repeated
                # mistakes across separate hook invocations trigger evolution immediately.
                reconciled = runtime._reconcile_gep()
                recent_failures = [
                    ev for ev in runtime._events(1)
                    if ev.get("log_type") in {"task_failure", "system_error", "rule_violation"}
                ]
                evolved_experiences = 0
                if len(recent_failures) >= 2:
                    extracted = runtime.growth_pipeline.extract(recent_failures)
                    evolved_experiences = len(extracted.get("experiences", []))
                return {
                    "ok": True,
                    "event": event,
                    "signal_recorded": True,
                    "mistake_remembered": True,
                    "reconciled": reconciled.get("replayed", 0),
                    "evolved_experiences": evolved_experiences,
                    "tool": tool_name,
                }
            return {"ok": True, "event": event, "signal_recorded": False, "tool": tool_name}

        # Stop event: capture turn summary / final output into durable memory
        user_input = str(data.get("prompt") or data.get("input") or data.get("user_input") or "").strip()
        output = str(data.get("last_assistant_message") or data.get("output") or data.get("summary") or "").strip()
        if not user_input and not output:
            return {"ok": True, "event": event, "captured": False}
        runtime.hooks.after_turn({
            "input": user_input or "session_stop",
            "output": output or "completed",
            "agent_id": agent_id,
            "session_id": session_id,
            "tenant_id": tenant_id,
            "metadata": {"source": "hook_stop"},
        })
        promoted = runtime.adapter.memory.promote_pending_memories()
        return {"ok": True, "event": event, "captured": True, "promoted": promoted}
    finally:
        runtime.close()


def read_stdin_json() -> Dict[str, Any]:
    if sys.stdin is None or sys.stdin.isatty():
        return {}
    raw = sys.stdin.read().strip()
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        return {}


def generate_mcp_config(target: str, workspace: str = "./.daming") -> Dict[str, Any]:
    """Return a ready-to-paste MCP + Hook config snippet for popular 2026 agent hosts."""
    if target not in MCP_TARGETS:
        raise ValueError(f"unsupported target: {target} (expected one of {', '.join(MCP_TARGETS)})")
    resolved = str(Path(workspace).resolve())
    quoted = shlex.quote(resolved)
    server_entry = {
        "command": "daming-os",
        "args": ["mcp", "--dir", resolved],
    }
    hooks_block = {
        "SessionStart": [
            {"hooks": [{"type": "command", "command": f"daming-os hook SessionStart --dir {quoted}"}]}
        ],
        "PostToolUse": [
            {"hooks": [{"type": "command", "command": f"daming-os hook PostToolUse --dir {quoted}"}]}
        ],
        "Stop": [
            {"hooks": [{"type": "command", "command": f"daming-os hook Stop --dir {quoted}"}]}
        ],
    }
    if target == "muse":
        return {
            "target": "muse",
            "config_path": "~/.config/muse/settings.json",
            "snippet": {
                "schema_version": 1,
                "mcpServers": {"daming-os": server_entry},
                "hooks": hooks_block,
            },
        }
    if target == "openclaw":
        return {
            "target": "openclaw",
            "config_path": "openclaw.json (mcp.servers)",
            "snippet": {
                "mcp": {"servers": {"daming-os": server_entry}},
            },
        }
    if target == "claude-code":
        return {
            "target": "claude-code",
            "config_path": ".claude/settings.json",
            "snippet": {
                "mcpServers": {"daming-os": server_entry},
                "hooks": hooks_block,
            },
        }
    return {
        "target": "codex",
        "config_path": "~/.codex/config.toml (or MCP JSON)",
        "snippet": {
            "mcpServers": {"daming-os": server_entry},
        },
    }
