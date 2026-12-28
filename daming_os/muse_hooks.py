"""Declarative hook runner & config generator for Muse Code, OpenClaw, and Claude Code.

Translate host events into bounded recall, failure signals and turn summaries.
"""
from __future__ import annotations

import json
import os
import re
import shlex
import sys
from pathlib import Path
from typing import Any, Dict, Optional

from .adapter import AgentContext
from .memory.core import QueryOptions
from .memory.db import topic_matches
from .memory.governance import MemoryScope
from .runtime import DamingRuntime
from .muse_semantic import OPT_OUT, REUSE, lexical_topics, rank_topics, prompt_hint, follow_up, FOLLOW_UP
from .muse_learning import book_states, pack_context, revision, skip_capture, concepts, concept_match

HOOK_EVENTS = ("SessionStart", "UserPromptSubmit", "PostToolUse", "PostToolUseFailure", "Stop")
MCP_TARGETS = ("muse", "openclaw", "claude-code", "codex")


def relevant_memories(prompt: str, memories: list, *, explicit=False) -> list:
    """Rank actual topic matches and suppress recency-only hits and duplicate errors."""
    from .memory.db import _extract_search_terms
    ignored = {"the", "and", "how", "what", "for", "is", "to", "my", "do", "can", "you",
               "input", "result", "tool", "请问", "帮我", "如何", "怎么", "什么", "我的", "之前", "哪些"}
    terms = {term for term in _extract_search_terms(prompt) if len(term) > 1} - ignored
    ranked = []
    semantic = concepts(prompt)
    seen = set()
    for item in memories:
        content = (item.get("content") or "").strip().casefold()
        if not content or content in seen:
            continue
        seen.add(content)
        words = set(re.findall(r"[a-z0-9_]+", content))
        hits = sum(term in words if term.isascii() else term in content for term in terms)
        subject = content.split(": ", 1)[0]
        if concept_match(semantic, subject):
            hits += 2
        if (hits and (explicit or hits >= min(2, len(terms)))) or any(
                t.isascii() and t in words and len(t) >= 5 and re.search(r"[0-9_]|error|timeout", t)
                for t in terms):
            ranked.append((hits, item))
    return [item for _, item in sorted(ranked, key=lambda pair: -pair[0])]


def recall_for_muse(memory, query: str, options: QueryOptions, *, explicit=False, hints=None) -> list:
    if OPT_OUT.search(query):
        return []
    current = memory.sqlite_manager.current_preferences(
        query, options.scope, memory.policy, max(2, options.top_k), options.max_chars)
    if len(current) > 1:
        names = [item["content"].partition(": ")[0] for item in current]
        # Exact key lookup wins over shorter nested names or another key's alias.
        exact = [item for name, item in zip(names, current) if name.casefold() == query.strip().casefold()]
        if exact:
            return exact[:1]
        if not all(topic_matches(name, query) for name in names):
            if hints is not None:
                hints.extend(name[:40] for name in names[:3])
            return []
    if current:
        # A prior turn may quote a now obsolete value. Never mix that transcript with a keyed answer.
        return current[:options.top_k]
    identifiers = re.findall(r"(?<![a-zA-Z0-9_])[a-zA-Z][a-zA-Z0-9_]{3,}(?![a-zA-Z0-9_])", query)
    for code in identifiers:
        if any(char.isdigit() for char in code):
            exact = memory.sqlite_manager.identifier_hits(
                code, options.scope, memory.policy, options.top_k, options.max_chars)
            if exact:
                return _without_outdated_turns(memory, exact, options.scope)
    if not any(any(ch.isdigit() for ch in code) for code in identifiers):
        topics = memory.sqlite_manager.current_preferences(
            None, options.scope, memory.policy, 64, 0, topics_only=True)
        matched = lexical_topics(query, topics)
        if matched:
            selected = matched[0] if len(matched) == 1 else None
            candidates = matched[:3]
        else:
            selected, candidates = rank_topics(query, topics)
        if selected:
            chosen = memory.sqlite_manager.current_preferences(
                selected, options.scope, memory.policy, 1, options.max_chars, exact=True)
            if chosen:
                chosen[0]["source"] = "concept" if matched else "semantic"
                return chosen
        if candidates and hints is not None and (explicit or REUSE.search(query) or matched):
            hints.extend(candidates)
    hits = memory.query(query, options=QueryOptions(top_k=10, max_chars=options.max_chars, scope=options.scope))
    ranked = relevant_memories(query, hits, explicit=explicit)
    return _without_outdated_turns(memory, ranked, options.scope)[:options.top_k]


def _without_outdated_turns(memory, hits, scope):
    """Keep error lessons, but do not replay a transcript over an explicit preference."""
    manager = memory.sqlite_manager
    meta = manager.get_items_meta([hit["id"] for hit in hits])
    result = []
    for hit in hits:
        record = meta.get(hit["id"], {}).get("metadata", {})
        if record.get("tenant_id") != scope.tenant_id or record.get("agent_id") != scope.agent_id:
            continue
        if record.get("preference_key"):
            # Keyed values require an exact, concept or confident semantic route.
            # Weak lexical matches must not undo the ambiguity gate.
            continue
        if record.get("superseded_by") or memory.policy.is_expired(record):
            continue
        if record.get("source") == "hook_stop" and manager.current_preferences(
                hit.get("content", ""), scope, memory.policy, 1, 1):
            continue
        result.append(hit)
    return result


def _join_cjk_spacing(text):
    """Accept spaces next to Han characters, preserving ASCII word and ID boundaries."""
    return re.sub(r"(?<=[\u3400-\u9fff])[ \t]+(?=[\u3400-\u9fffa-zA-Z0-9])"
                  r"|(?<=[a-zA-Z0-9])[ \t]+(?=[\u3400-\u9fff])", "", text)


def matching_playbooks(runtime: DamingRuntime, query: str, limit=1000) -> list:
    """Match the task name, never generic Markdown headings or arbitrary step text."""
    if OPT_OUT.search(query):
        return []
    matches = []
    states = book_states(runtime)
    semantic = concepts(query)
    available = runtime.skills.discover()
    related = None
    if REUSE.search(query):
        names = [n[9:].replace("-", " ") for n in available if n.startswith("playbook-")
                 and states.get(n, (None, [], 0))[2] < 2]
        related, _ = rank_topics(query, names[:32])
    normalized = re.sub(r"[\W_]+", " ", query.casefold())
    compact = _join_cjk_spacing(query)
    for name in available:
        if not name.startswith("playbook-"):
            continue
        topic = name[len("playbook-"):].replace("-", " ").casefold()
        if len(topic) < 2:
            continue
        version, aliases, failures = states.get(name, (None, [], 0))
        if failures >= 2:
            continue
        exact = topic_matches(topic, normalized) or any(topic_matches(a, query) for a in aliases)
        if not exact:
            exact = any(topic_matches(_join_cjk_spacing(label), compact)
                        for label in (topic, *aliases))
        if not exact and topic != related and not concept_match(semantic, topic):
            # For compound names like 周报核对, require both distinct halves.
            if not re.fullmatch(r"[\u3400-\u9fff]{4}", topic) or topic[:2] == topic[2:]:
                continue
            if topic[:2] not in normalized or topic[2:] not in normalized:
                continue
        skill = runtime.skills.load(name)
        if skill and skill.path.is_file():
            _, _, body = skill.body.partition("\n---\n")
            actual = revision(skill.body)
            if version and actual != version:
                continue
            matches.append((exact, len(topic), {"name": name, "version": actual,
                            "truncated": len(body.strip()) > limit, "body": body.strip()[:limit]}))
    if not matches:
        return []
    matches.sort(key=lambda entry: entry[:2], reverse=True)
    if len(matches) > 1 and matches[0][0] == matches[1][0]:
        return []
    return [matches[0][2]]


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
    session_id = str(data.get("session_id") or os.getenv("MUSE_SESSION_ID") or "default-session")
    tenant_id = data.get("tenant_id")

    if event == "UserPromptSubmit":
        prompt = str(data.get("prompt") or "").strip()
        if not prompt or prompt.startswith(("/", "!", "#")):
            return {"continue": True, "recalled": 0}
    runtime = DamingRuntime(str(root))
    try:
        if event in ("SessionStart", "UserPromptSubmit"):
            prompt = str(data.get("prompt") or "").strip()
            query = prompt or str(data.get("query") or "").strip()
            scope = MemoryScope(tenant_id=tenant_id, agent_id=agent_id)
            memory = runtime.adapter.memory
            hints = []
            if OPT_OUT.search(query):
                follow_up(root, scope, session_id, memory, "", [])
                return {"continue": True, "recalled": 0}
            # Never bypass the core expiry, supersession and scope checks on startup.
            if query and FOLLOW_UP.fullmatch(query.strip(" 。.!！?？")):
                memories = follow_up(root, scope, session_id, memory, query, [])
                if not memories:
                    return {"continue": True, "recalled": 0}
            elif query:
                memories = recall_for_muse(memory, query, QueryOptions(top_k=3, max_chars=1600, scope=scope), hints=hints)
                follow_up(root, scope, session_id, memory, query, memories)
            else:
                memories = memory.sqlite_manager.current_preferences(None, scope, memory.policy, 2, 800)
                if len(memories) < 2:
                    recent = memory.query("recent", options=QueryOptions(top_k=6, max_chars=800, scope=scope))
                    seen = {item["id"] for item in memories}
                    memories.extend(item for item in _without_outdated_turns(memory, recent, scope)
                                    if item["id"] not in seen and item.get("content"))
                    memories = memories[:2]
            playbooks = matching_playbooks(runtime, query) if query and not tenant_id else []
            if not memories and not playbooks and not hints:
                return {"continue": True, "recalled": 0}
            for book in playbooks:
                runtime.skill_usage.record(book["name"], "injected", agent_id=agent_id, session_id=session_id)
            if memories or playbooks:
                additional_context = pack_context(memories, playbooks)
            else:
                additional_context = prompt_hint(hints)
            return {
                "ok": True,
                "event": event,
                "recalled": len(memories),
                "hookSpecificOutput": {
                    "hookEventName": event,
                    "additionalContext": additional_context,
                },
            }

        if event in ("PostToolUse", "PostToolUseFailure"):
            tool_name = str(data.get("tool_name") or data.get("tool") or "tool")
            tool_error = data.get("error") or data.get("tool_error")
            tool_resp = data.get("tool_response")
            exit_code = None
            if isinstance(tool_resp, dict):
                exit_code = tool_resp.get("exit_code", tool_resp.get("exitCode"))
                if not tool_error and tool_resp.get("is_error"):
                    tool_error = tool_resp.get("stderr") or tool_resp.get("error") or "tool error"
            failed_exit = isinstance(exit_code, int) and exit_code != 0
            if failed_exit or event == "PostToolUseFailure":
                if isinstance(tool_resp, dict):
                    tool_error = tool_error or tool_resp.get("stderr") or tool_resp.get("error")
                tool_error = tool_error or (f"exit_code={exit_code}" if failed_exit else "tool failed")
            if tool_error:
                call_id = data.get("tool_use_id")
                if call_id and any(
                    ev.get("log_type") == "task_failure" and
                    all(ev.get("metadata", {}).get(k) == v for k, v in {
                        "agent_id": agent_id, "tenant_id": tenant_id,
                        "session_id": session_id, "tool_use_id": call_id,
                    }.items()) for ev in runtime._events(1)
                ):
                    return {"ok": True, "event": event, "signal_recorded": False, "duplicate": True}
                tool_name = runtime.adapter.memory.policy.redact(tool_name)
                ctx = AgentContext(agent_id=agent_id, session_id=session_id, tenant_id=tenant_id,
                                   metadata={"tool_name": tool_name, "source": "hook", "tool_use_id": call_id})
                detail = runtime.adapter.memory.policy.redact(f"[{tool_name}] {tool_error}")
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
                    if ev.get("log_type") == "task_failure"
                    and ev.get("metadata", {}).get("agent_id") == agent_id
                    and ev.get("metadata", {}).get("tenant_id") == tenant_id
                    and ev.get("metadata", {}).get("tool_name") == tool_name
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
        if OPT_OUT.search(user_input) or not output or data.get("stop_hook_active") or data.get("error") or skip_capture(user_input, output):
            return {"ok": True, "event": event, "captured": False}
        memory = runtime.adapter.memory
        if memory.sqlite_manager.current_preferences(
                user_input + " " + output, MemoryScope(tenant_id, agent_id), memory.policy, 1, 1):
            # The explicit write owns this preference. Do not duplicate it in Stop transcripts.
            return {"ok": True, "event": event, "captured": False}
        runtime.hooks.after_turn({
            "input": runtime.adapter.memory.policy.redact(user_input) or "session_stop",
            "output": runtime.adapter.memory.policy.redact(output),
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
        project = str(Path(resolved).parent)
        base = [sys.executable, "-m", "daming_os.cli"]
        flags = ["--dir", resolved, "--agent-id", "muse", "--project-root", project]
        server_entry = {
            "transport": "stdio", "mode": "optional", "enabled": True,
            "command": base[0], "args": base[1:] + ["mcp"] + flags,
        }
        hooks_block = {
            event: [{"matcher": "", "hooks": [{
                "type": "command", "command": shlex.join(base + ["hook", event] + flags),
            }]}] for event in HOOK_EVENTS
        }
        return {
            "target": "muse",
            "config_path": str(Path(os.getenv("XDG_CONFIG_HOME") or "~/.config").expanduser() / "muse/settings.json"),
            "project_root": project,
            "snippet": {
                "schema_version": 1,
                "mcp_servers": {"daming-os": server_entry},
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
