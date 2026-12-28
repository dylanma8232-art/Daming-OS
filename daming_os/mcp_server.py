"""Zero-dependency Model Context Protocol (MCP) stdio server for Daming OS.

Exposes Daming OS Active Memory, Knowledge Graph, Growth Signals, and Skill
Discovery to any MCP-compatible host (Muse Code, OpenClaw 2.0, Claude Code,
Codex, Cursor) without requiring Python in-process hooks or third-party packages.
"""
from __future__ import annotations

import json
import os
import sys
from typing import Any, Dict, List, Optional, TextIO

from .adapter import AgentContext
from .memory.core import QueryOptions
from .memory.governance import MemoryScope
from .runtime import DamingRuntime
from .muse_learning import aliases_for, record_result, register_book

MCP_PROTOCOL_VERSION = "2024-11-05"

TOOLS: List[Dict[str, Any]] = [
    {
        "name": "memory_recall",
        "description": (
            "Search Daming OS long-term and hot memory across sessions using hybrid "
            "sparse/vector/knowledge-graph retrieval. In Muse use only for explicit Daming "
            "requests or explicit reuse of a named playbook. Native memory takes priority. "
            "If candidates are returned, retry once with one clearly relevant exact key. "
            "If still unclear, set topics_only=true "
            "to see up to eight recent preference names and retry with one relevant name."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Natural-language search query"},
                "topics_only": {"type": "boolean", "default": False,
                                "description": "Muse only. List recent preference keys within scope, ignoring query."},
                "top_k": {"type": "integer", "default": 5, "minimum": 1, "maximum": 20},
                "max_chars": {"type": "integer", "default": 2400, "minimum": 200, "maximum": 12000},
                "agent_id": {"type": "string", "description": "Optional agent namespace"},
                "tenant_id": {"type": "string", "description": "Optional tenant namespace"},
                "session_id": {
                    "type": "string",
                    "description": "Optional session filter; omit for cross-session long-term recall",
                },
            },
            "required": ["query"],
        },
    },
    {
        "name": "memory_store",
        "description": (
            "Persist a durable memory, architectural decision, user preference, or "
            "resolved troubleshooting lesson into Daming OS."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "content": {"type": "string", "description": "Memory text to persist"},
                "replace_aliases": {"type": "boolean", "default": False},
                "aliases": {"type": "array", "items": {"type": "string"}, "description": "Alternate phrases for this preference key"},
                "key": {"type": "string", "description": "Stable topic for explicit corrections. Reuse to replace only that preference."},
                "category": {
                    "type": "string",
                    "default": "memory",
                    "description": "Category such as memory, experience, decision, preference, or security_redline",
                },
                "importance": {"type": "number", "default": 0.6, "minimum": 0.0, "maximum": 1.0},
                "agent_id": {"type": "string"},
                "session_id": {"type": "string"},
                "tenant_id": {"type": "string"},
                "promote_now": {
                    "type": "boolean",
                    "default": True,
                    "description": "Immediately index into FTS5, vector layer, and Wiki",
                },
            },
            "required": ["content"],
        },
    },
    {
        "name": "memory_graph",
        "description": "Inspect knowledge-graph neighbors linked to an entity or memory node.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "node_id": {"type": "string", "description": "Entity name or memory item ID"},
            },
            "required": ["node_id"],
        },
    },
    {
        "name": "record_growth_signal",
        "description": (
            "Record a GEP self-evolution signal (discovery, rule_violation, system_error, "
            "user_feedback, task_failure) so Daming OS can cluster recurring issues and distill SKILL.md rules."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "signal_type": {
                    "type": "string",
                    "enum": ["discovery", "rule_violation", "system_error", "user_feedback", "task_failure"],
                },
                "content": {"type": "string", "description": "Concise evidence or lesson"},
                "agent_id": {"type": "string"},
                "session_id": {"type": "string"},
                "tenant_id": {"type": "string"},
            },
            "required": ["signal_type", "content"],
        },
    },
    {
        "name": "list_skills",
        "description": "List available auto-distilled and workspace SKILL.md skills.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "get_skill",
        "description": "Read the full SKILL.md instructions for a named skill on demand.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Skill directory name"},
            },
            "required": ["name"],
        },
    },
    {
        "name": "memory_feedback",
        "description": "Reinforce a helpful memory (higher future ranking) or penalize an unhelpful one.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "item_id": {"type": "string", "description": "Memory item ID returned by memory_recall"},
                "helpful": {"type": "boolean", "default": True},
            },
            "required": ["item_id"],
        },
    },
    {
        "name": "memory_forget",
        "description": "Forget an outdated or contradicted memory so the agent stops repeating stale facts.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "item_id": {"type": "string", "description": "Memory item ID to remove"},
            },
            "required": ["item_id"],
        },
    },
    {
        "name": "distill_playbook",
        "description": (
            "Distill a verified multi-step successful task into a reusable YAML SKILL.md "
            "playbook so the bot executes similar complex tasks smoothly in one shot."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "aliases": {"type": "array", "items": {"type": "string"}},
                "task_name": {"type": "string", "description": "Short name of the completed task"},
                "steps": {
                    "type": "array",
                    "minItems": 2,
                    "items": {"type": "string"},
                    "description": "Ordered list of verified steps that succeeded",
                },
                "outcome": {"type": "string", "description": "Observed result of a successful check"},
                "verified": {"type": "boolean", "description": "Set true only after the check passed"},
                "key_decisions": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["task_name", "steps", "outcome", "verified"],
        },
    },
    {
        "name": "playbook_result",
        "description": "Report a verified reuse outcome once per task. Two consecutive failures pause suggestions.",
        "inputSchema": {"type": "object", "properties": {
            "name": {"type": "string"}, "version": {"type": "string"},
            "run_id": {"type": "string"}, "passed": {"type": "boolean"}},
            "required": ["name", "version", "run_id", "passed"]},
    },
    {
        "name": "check_update",
        "description": "Check GitHub for a newer release of Daming OS so the user or bot knows when to run `daming-os update`.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "force": {"type": "boolean", "default": False},
            },
        },
    },
]


def recall_limit(args):
    value = args.get("max_chars", 2400)
    if type(value) is not int or not 200 <= value <= 12000:
        raise ValueError("max_chars must be an integer from 200 to 12000")
    return value


def warn_truncated(reply):
    if any(item.get("truncated") or "[Content Truncated" in item.get("content", "")
           for item in reply["memories"] + reply["playbooks"]):
        reply["truncated"] = True
        reply["warning"] = ("Incomplete result. Retry recall with max_chars=12000. "
                            "If still incomplete use get_skill for the full playbook. Do not execute partial steps.")
    return reply


class DamingMCPServer:
    """Stateless JSON-RPC 2.0 dispatcher backed by a DamingRuntime workspace."""

    def __init__(self, workspace: str, *, default_agent_id: str = "mcp-agent",
                 version: str = "2.0.0") -> None:
        self.workspace = workspace
        self.default_agent_id = default_agent_id
        self.version = version
        self.runtime = DamingRuntime(workspace)
        if default_agent_id == "muse-personal":
            # Topic ranking uses a separate optional encoder. Skip generic hash vectors.
            self.runtime.adapter.memory.embedding_provider = None

    def close(self) -> None:
        self.runtime.close()

    def call_tool(self, name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        args = arguments or {}
        if name == "memory_recall":
            query = str(args.get("query", "")).strip()
            if not query:
                raise ValueError("query is required")
            muse = self.default_agent_id in {"muse", "muse-personal"} or bool(os.getenv("MUSE_SESSION_ID"))
            agent_id = args.get("agent_id") or (self.default_agent_id if muse else None)
            tenant_id = args.get("tenant_id")
            session_id = args.get("session_id")
            scope = (
                MemoryScope(tenant_id=tenant_id, agent_id=agent_id, session_id=session_id)
                if any(v is not None for v in (tenant_id, agent_id, session_id))
                else None
            )
            options = QueryOptions(
                top_k=max(1, min(20, int(args.get("top_k", 5)))),
                max_chars=recall_limit(args),
                scope=scope,
            )
            from .muse_semantic import OPT_OUT
            if muse and OPT_OUT.search(query):
                if args.get("topics_only"):
                    return {"topics": []}
                return {"count": 0, "memories": [], "playbooks": [], "candidates": []}
            if args.get("topics_only"):
                if not muse or args["topics_only"] is not True:
                    raise ValueError("topics_only requires Muse and boolean true")
                memory = self.runtime.adapter.memory
                return {"topics": memory.sqlite_manager.current_preferences(
                    None, scope, memory.policy, 8, 0, topics_only=True)}
            if not muse:
                memories = self.runtime.adapter.memory.query(query, options=options)
                return {"count": len(memories), "memories": memories}
            from .muse_hooks import recall_for_muse, matching_playbooks
            hints = []
            memories = recall_for_muse(self.runtime.adapter.memory, query, options, explicit=True, hints=hints)
            limit = options.max_chars if "max_chars" in args else 1000
            books = matching_playbooks(self.runtime, query, limit) if not tenant_id else []
            return warn_truncated({"count": len(memories), "memories": memories,
                                   "playbooks": books, "candidates": [] if memories or books else hints})

        if name == "memory_store":
            content = str(args.get("content", "")).strip()
            if not content:
                raise ValueError("content is required")
            agent_id = str(args.get("agent_id") or self.default_agent_id)
            session_id = str(args.get("session_id") or os.getenv("MUSE_SESSION_ID") or "mcp-session")
            tenant_id = args.get("tenant_id")
            scope = MemoryScope(tenant_id=tenant_id, agent_id=agent_id, session_id=session_id)
            metadata = {
                "category": str(args.get("category", "memory")),
                "importance": float(args.get("importance", 0.6)),
                "source": "mcp",
            }
            if "key" in args:
                key = args["key"]
                if not isinstance(key, str) or not key.strip() or len(key) > 100:
                    raise ValueError("key must be a short nonempty preference topic")
                if not args.get("promote_now", True):
                    raise ValueError("keyed preferences require immediate indexing")
                if type(args.get("replace_aliases", False)) is not bool:
                    raise ValueError("replace_aliases must be a boolean")
                metadata.update(category="preference", replace_aliases=args.get("replace_aliases", False), preference_key=key.strip().casefold(),
                                aliases=aliases_for(args, self.runtime.adapter.memory.policy))
                content = f"{key.strip()}: {content}"
            policy = self.runtime.adapter.memory.policy
            if max(len(content), len(policy.redact(content))) > policy.max_content_chars:
                raise ValueError(f"Record exceeds {policy.max_content_chars} characters including key and separator. Split before writing.")
            stored = self.runtime.adapter.memory.store(content, metadata=metadata, session_key=session_id, scope=scope)
            promoted = 0
            if bool(args.get("promote_now", True)):
                promoted = self.runtime.adapter.memory.promote_pending_memories()
            return {"stored": stored, "promoted": promoted, "agent_id": agent_id}

        if name == "memory_graph":
            node_id = str(args.get("node_id", "")).strip()
            if not node_id:
                raise ValueError("node_id is required")
            neighbors = self.runtime.graph.neighbors(node_id)
            return {"node_id": node_id, "neighbors": neighbors}

        if name == "record_growth_signal":
            signal_type = str(args.get("signal_type", "")).strip()
            content = str(args.get("content", "")).strip()
            if not content:
                raise ValueError("content is required")
            agent_id = str(args.get("agent_id") or self.default_agent_id)
            session_id = str(args.get("session_id") or os.getenv("MUSE_SESSION_ID") or "mcp-session")
            tenant_id = args.get("tenant_id")
            content = self.runtime.adapter.memory.policy.redact(content)
            context = AgentContext(
                agent_id=agent_id,
                session_id=session_id,
                tenant_id=tenant_id,
                metadata={"source": "mcp"},
            )
            self.runtime.adapter.record_signal(signal_type, content, context)
            mistake_remembered = False
            if signal_type in {"task_failure", "system_error", "rule_violation"}:
                scope = MemoryScope(tenant_id=tenant_id, agent_id=agent_id, session_id=session_id)
                self.runtime.adapter.memory.store(
                    f"[Past Mistake / Guardrail] ({signal_type}) {content[:800]}",
                    metadata={"category": "error_lesson", "importance": 0.85, "source": "mcp"},
                    session_key=session_id,
                    scope=scope,
                )
                self.runtime.adapter.memory.promote_pending_memories()
                mistake_remembered = True
            return {"recorded": True, "signal_type": signal_type, "mistake_remembered": mistake_remembered}

        if name == "list_skills":
            names = self.runtime.skills.discover()
            return {"count": len(names), "skills": names}

        if name == "get_skill":
            skill_name = str(args.get("name", "")).strip()
            if not skill_name:
                raise ValueError("name is required")
            if skill_name.startswith("playbook-"):
                from .muse_learning import book_states
                state = book_states(self.runtime).get(skill_name)
                if state and state[2] >= 2:
                    return {"found": False, "name": skill_name, "paused": True}
            skill = self.runtime.skills.load(skill_name)
            if skill is None:
                return {"found": False, "name": skill_name}
            self.runtime.skill_usage.record(skill_name, "mcp_loaded")
            return {"found": True, "name": skill.name, "path": str(skill.path), "body": skill.body}

        if name == "memory_feedback":
            item_id = str(args.get("item_id", "")).strip()
            if not item_id:
                raise ValueError("item_id is required")
            helpful = bool(args.get("helpful", True))
            q_value = self.runtime.adapter.memory.feedback(item_id, helpful=helpful)
            return {"updated": q_value is not None, "item_id": item_id, "q_value": q_value}

        if name == "memory_forget":
            item_id = str(args.get("item_id", "")).strip()
            if not item_id:
                raise ValueError("item_id is required")
            removed = self.runtime.adapter.memory.forget(item_id)
            return {"forgotten": removed, "item_id": item_id}

        if name == "playbook_result":
            return record_result(self.runtime, args)
        if name == "distill_playbook":
            aliases = aliases_for(args, self.runtime.adapter.memory.policy)
            task_name = str(args.get("task_name", "")).strip()
            steps = args.get("steps") if isinstance(args.get("steps"), list) else []
            key_decisions = args.get("key_decisions") if isinstance(args.get("key_decisions"), list) else None
            if args.get("verified") is not True:
                raise ValueError("A successful verification is required before saving a playbook")
            outcome = args.get("outcome")
            if not isinstance(outcome, str) or not outcome.strip() or len(steps) < 2 or not all(
                    isinstance(step, str) and step.strip() for step in steps):
                raise ValueError("Provide at least two verified steps and an observed outcome")
            clean = self.runtime.adapter.memory.policy.redact
            task_name, outcome = clean(task_name), clean(outcome)
            steps = [clean(step) for step in steps]
            key_decisions = [clean(str(d)) for d in key_decisions or []]
            from .growth.learning import playbook_name
            from .muse_repair import pending_repair
            if pending_repair(self.runtime, playbook_name(task_name)):
                raise ValueError("Quarantined workflow requires repair and verify")
            path = self.runtime.playbooks.distill(
                task_name, steps, outcome=outcome, key_decisions=key_decisions,
                create_only=args.get("create_only") is True)
            self.runtime.skills.discover()
            version = register_book(self.runtime, path, aliases)
            return {"distilled": True, "skill": path.parent.name, "path": str(path), "version": version}

        if name == "check_update":
            from .updater import check_for_update
            cache_path = str(self.runtime.workspace / ".daming-os" / "update-check.json")
            return check_for_update(self.version, cache_path=cache_path, force=bool(args.get("force", False)))

        raise KeyError(f"Unknown MCP tool: {name}")

    def handle_request(self, message: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Process a single JSON-RPC 2.0 request and return a response (or None for notifications)."""
        req_id = message.get("id")
        method = message.get("method", "")
        params = message.get("params") or {}

        # Notifications have no id and expect no reply.
        if method.startswith("notifications/") or (req_id is None and method == "initialized"):
            return None

        try:
            if method == "initialize":
                result: Any = {
                    "protocolVersion": MCP_PROTOCOL_VERSION,
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "daming-os", "version": self.version},
                }
            elif method == "ping":
                result = {}
            elif method == "tools/list":
                result = {"tools": TOOLS}
            elif method == "tools/call":
                tool_name = str(params.get("name", ""))
                tool_args = params.get("arguments") if isinstance(params.get("arguments"), dict) else {}
                try:
                    payload = self.call_tool(tool_name, tool_args)
                    result = {
                        "content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False, indent=2)}],
                        "isError": False,
                    }
                except Exception as tool_exc:
                    result = {
                        "content": [{"type": "text", "text": json.dumps({"error": str(tool_exc)}, ensure_ascii=False)}],
                        "isError": True,
                    }
            else:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32601, "message": f"Method not found: {method}"},
                }

            return {"jsonrpc": "2.0", "id": req_id, "result": result}
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32603, "message": str(exc)},
            }

    def serve_stdio(self, stdin: Optional[TextIO] = None, stdout: Optional[TextIO] = None) -> None:
        """Run a newline-delimited JSON-RPC loop over stdio."""
        reader = stdin or sys.stdin
        writer = stdout or sys.stdout
        try:
            for raw_line in reader:
                line = raw_line.strip()
                if not line:
                    continue
                try:
                    request = json.loads(line)
                except json.JSONDecodeError as exc:
                    error_resp = {
                        "jsonrpc": "2.0",
                        "id": None,
                        "error": {"code": -32700, "message": f"Parse error: {exc}"},
                    }
                    writer.write(json.dumps(error_resp, ensure_ascii=False) + "\n")
                    writer.flush()
                    continue
                if not isinstance(request, dict):
                    continue
                response = self.handle_request(request)
                if response is not None:
                    writer.write(json.dumps(response, ensure_ascii=False) + "\n")
                    writer.flush()
        finally:
            self.close()
