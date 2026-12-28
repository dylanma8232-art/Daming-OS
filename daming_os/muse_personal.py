"""CLI entry for personal Muse VMs without MCP or lifecycle hooks."""
import hashlib
import os
import re
import shlex
import sqlite3
import sys
from pathlib import Path
import uuid

from .memory.governance import MemoryScope
from .mcp_server import DamingMCPServer, recall_limit, warn_truncated
from .muse_semantic import OPT_OUT


def install_skill(skills_dir: str, *, code=False, workspace=None) -> dict:
    name = "daming-recall" if code else "daming-memory"
    source = Path(__file__).parent / "resources" / name / "SKILL.md"
    target = Path(skills_dir).expanduser().resolve() / name / "SKILL.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    body = source.read_bytes()
    if not code:
        workspace = Path(workspace or "~/.daming/muse-personal").expanduser().resolve()
        executable = Path(sys.executable).with_name("daming-os")
        command = [str(executable)] if executable.is_file() and os.access(executable, os.X_OK) else [sys.executable, "-m", "daming_os.cli"]
        body = source.read_text(encoding="utf-8").replace("@DAMING@", shlex.join(command)).replace(
            "@WORKSPACE@", shlex.quote(str(workspace))).encode()
    if target.exists():
        existing = target.read_bytes()
        stock = ({"6cfd6f40037901128eec32b177b3815b3efd2f18391a6da3b639853d583412e0", "b83fa5f7f61bad1753dd139608a0b68353630291c01850a4025a11ed2b413041"} if code else {
                "65b7ab8103a307c91aca642537857420ad37eed7830dba82a3dc0bc40c63c4e1",
                "268877ba52a5159c35a3a410ee20fbd6b6917ebd840c5c12bfe18cfdaf836083",
                "52dd6754624d8f21beca48b5b9223be1c9f3cec4640b6b3daee06baeb86394ac",
                "1ff84674bc223154379f4e84153edf35840bf7db08c3a4295be3cee259f42dbe",
                "78cd755a1b3ca9c9f328b3ca50aa2a92d2becbc596b56fd7464c4bdd43fa073e",
                "33b3c815d27d5a2c65f9434c276ba883e2b9330416352ba5e4250cf8b9020c99"})
        if not target.is_symlink() and hashlib.sha256(existing).hexdigest() in stock:
            target.write_bytes(body)
            return {"created": False, "updated": True, "path": str(target)}
        if existing != body:
            raise ValueError(f"Existing skill differs, review before replacing: {target}")
        return {"created": False, "path": str(target)}
    with target.open("xb") as stream:
        stream.write(body)
    return {"created": True, "path": str(target)}


def run_action(action: str, workspace: str, data: dict) -> dict:
    """Restrict the skill to its own namespace and explicit operations."""
    if not isinstance(data, dict):
        raise ValueError("Expected one JSON object on stdin")

    def required(field):
        value = data.get(field)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{field} must be nonempty text")
        return value.strip()

    server = DamingMCPServer(str(Path(workspace).expanduser().resolve()), default_agent_id="muse-personal")
    try:
        memory = server.runtime.adapter.memory
        scope = MemoryScope(agent_id=server.default_agent_id)
        if action == "catalog":
            return {"playbooks": catalog(server.runtime)}
        if action == "remember":
            key, content = required("key"), required("content")
            session = uuid.uuid4().hex
            result = server.call_tool("memory_store", {
                "aliases": data.get("aliases", []), "replace_aliases": data.get("replace_aliases", False),
                "category": "preference", "key": key, "content": content,
                "session_id": session,
            })
            expected = memory.policy.redact(f"{key}: {content}")
            saved = memory.sqlite_manager.current_preferences(
                memory.policy.redact(key.casefold()), MemoryScope(agent_id=scope.agent_id, session_id=session),
                memory.policy, 1, 12000, exact=True)
            if not saved or saved[0]["content"] != expected:
                raise RuntimeError("Preference read-back mismatch. Inspect current value before retrying.")
            return dict(result, verified=True, item_id=saved[0]["id"], stored_chars=len(expected))
        if action == "recall":
            if data.get("search_content") is True:
                query = required("query")
                hits = [] if OPT_OUT.search(query) else memory.sqlite_manager.current_preferences(
                    query, scope, memory.policy, 10, recall_limit(data), search_content=True)
                return warn_truncated({"memories": hits, "count": len(hits), "total_hits": len(hits),
                                       "playbooks": [], "mode": "current preference text"})
            reply = server.call_tool("memory_recall", {
                "query": required("query"), "top_k": 3, "topics_only": data.get("topics_only", False),
                **({"max_chars": data["max_chars"]} if "max_chars" in data else {}),
            })
            if "playbooks" in reply:
                books = reply["playbooks"]
                if books and books[0]["truncated"] and data.get("full_playbook") is True:
                    from .muse_learning import revision
                    book = books[0]
                    skill = server.runtime.skills.load(book["name"])
                    if not skill or revision(skill.body) != book["version"]:
                        raise ValueError("Playbook changed. Recall again.")
                    book.update(body=skill.body.partition("\n---\n")[2].strip(), truncated=False)
                    reply.pop("warning", None)
                    reply.pop("truncated", None)
                    warn_truncated(reply)
                elif books and books[0]["truncated"]:
                    reply["warning"] = "Incomplete playbook. Retry recall with full_playbook=true before use."
                reply["playbook_count"] = len(books)
                reply["total_hits"] = len(books) + reply["count"]
                if not books:
                    from .growth.learning import playbook_name
                    from .muse_repair import pending_repair
                    if not OPT_OUT.search(data["query"]):
                        pending = pending_repair(server.runtime, playbook_name(data["query"]))
                        if not reply["count"]:
                            reply["playbook_candidates"] = catalog(server.runtime, data["query"])[:5]
                        if pending:
                            reply["pending_repair"] = pending
                if books and not books[0]["truncated"]:
                    book = books[0]
                    reply["feedback"] = {"name": book["name"], "version": book["version"],
                                         "run_id": uuid.uuid4().hex}
            return reply
        if action in ("repair", "verify"):
            from .muse_repair import repair
            return repair(server.runtime, action, data)
        if action == "finish":
            # No inference of success from recall, the text of a preference, or a missing error.
            if data.get("verified") is not True or type(data.get("passed")) is not bool:
                raise ValueError("finish requires verified=true and a boolean passed")
            outcome = required("outcome")
            if "feedback" in data:
                ref = data["feedback"]
                if not isinstance(ref, dict) or any(k in data for k in ("task_name", "steps")):
                    raise ValueError("Use the original feedback reference for a reused procedure")
                if "failure" in data:
                    from .muse_repair import incident
                    from .muse_learning import record_result
                    if data["passed"] or not isinstance(data["failure"], dict):
                        raise ValueError("failure requires a failed, verified execution")
                    reason = incident(data["failure"], server.runtime.adapter.memory.policy)
                    return record_result(server.runtime, dict(ref, passed=False), reason=reason)
                return server.call_tool("playbook_result", {
                    **{k: ref.get(k) for k in ("name", "version", "run_id")}, "passed": data["passed"]})
            if not data["passed"]:
                return {"distilled": False, "reason": "failed_initial_check"}
            if any(k in data for k in ("name", "version", "run_id")):
                raise ValueError("Pass the recall reference inside feedback")
            steps = data.get("steps")
            if (not isinstance(steps, list) or not all(isinstance(s, str) for s in steps)
                    or len({s.strip().casefold() for s in steps if s.strip()}) < 2):
                raise ValueError("Provide at least two distinct steps")
            try:
                return server.call_tool("distill_playbook", {
                    "task_name": required("task_name"), "aliases": data.get("aliases", []),
                    "verified": True, "steps": steps, "outcome": outcome, "create_only": True})
            except FileExistsError:
                return {"distilled": False, "reason": "existing_playbook", "preserved": True}
        if action == "result":
            return server.call_tool("playbook_result", data)
        if action == "learn":
            return server.call_tool("distill_playbook", {
                "aliases": data.get("aliases", []), "task_name": required("task_name"), "steps": data.get("steps"),
                "outcome": required("outcome"), "verified": data.get("verified"),
            })
        if action == "forget":
            item_id = required("item_id")
            meta = server.runtime.adapter.memory.sqlite_manager.get_item_meta(item_id) or {}
            info = meta.get("metadata", {})
            result = {"forgotten": False, "item_id": item_id, "removed": [],
                      "retained": ["other logs", "session journal", "hot files", "vectors", "graph", "older versions",
                                   "playbooks", "backups", "Muse native memory"]}
            if info.get("agent_id") == server.default_agent_id and not info.get("tenant_id"):
                result.update(server.call_tool("memory_forget", {"item_id": item_id}))
                if result["forgotten"]:
                    result["removed"].append("item and active indexes")
                    if data.get("purge_session") is True:
                        purge_session(server.runtime, info, result)
                    from .config import config
                    wiki = server.runtime.workspace / config.WIKI_DIR / "concepts" / (item_id + ".md")
                    if (info.get("preference_key") and wiki.resolve().is_relative_to(server.runtime.workspace)
                            and wiki.is_file() and not wiki.is_symlink()):
                        try:
                            wiki.unlink()
                            result["removed"].append("preference wiki page")
                        except OSError as exc:
                            result["wiki_error"] = str(exc)
            if "preference wiki page" not in result["removed"]:
                result["retained"].append("wiki")
            return result
        raise ValueError("Unsupported Muse action")
    finally:
        server.close()


def purge_session(runtime, info, result):
    """Personal remember assigns a fresh session per record. Never remove shared logs."""
    session = info.get("session_id", "")
    if not info.get("preference_key") or not re.fullmatch("[a-f0-9]{32}", session):
        return
    memory = runtime.adapter.memory
    key = MemoryScope(agent_id="muse-personal", session_id=session).scoped_key()
    paths = {"hot files": Path(memory.hot_state.session_dir) / f"hot_memory_{key}.json",
             "session journal": memory.hot_journal._path(key)}
    for label, path in paths.items():
        try:
            if path.resolve().is_relative_to(runtime.workspace) and path.is_file() and not path.is_symlink():
                if label == "session journal" and len(path.read_bytes().splitlines()) != 1:
                    continue
                path.unlink()
                result["removed"].append(label)
                result["retained"].remove(label)
        except OSError as exc:
            result.setdefault("cleanup_errors", []).append(str(exc))


def catalog(runtime, query=None):
    """Partial project names can suggest a book, never authorize its reuse."""
    from .memory.db import _extract_search_terms
    from .muse_learning import book_states, revision
    terms = set(_extract_search_terms(query)) if query else set()
    ranked = []
    runtime.skills.discover()
    for name, (version, aliases, failures) in book_states(runtime).items():
        if failures >= 2:
            continue
        skill = runtime.skills.load(name)
        if not skill or revision(skill.body) != version:
            continue
        topic = name.removeprefix("playbook-").replace("-", " ")
        labels = " ".join([topic, *aliases])
        score = len(terms.intersection(_extract_search_terms(labels)))
        if not query or score:
            ranked.append((score, name, topic, aliases))
    return [{"name": name, "query": topic, "aliases": aliases}
            for _, name, topic, aliases in sorted(ranked, reverse=True)]


def readonly_recall(workspace, data):
    """Avoid runtime initialization, activity logs and model worker startup."""
    from .memory.db import HardenedSQLiteManager
    from .memory.governance import MemoryPolicy

    class Reader(HardenedSQLiteManager):
        def _get_connection(self):
            db = sqlite3.connect(Path(self.db_path).as_uri() + "?mode=ro", uri=True)
            db.row_factory = sqlite3.Row
            return db

    query = data.get("query") if isinstance(data, dict) else None
    if not isinstance(query, str) or not query.strip() or data.get("topics_only") or data.get("search_content"):
        raise ValueError("Read-only recall requires a preference query")
    path = workspace / "memory/memory_meta.db"
    limit = recall_limit(data)
    hits = [] if OPT_OUT.search(query) or not path.is_file() else Reader(str(path)).current_preferences(
        query.strip(), MemoryScope(agent_id="muse-personal"), MemoryPolicy(), 3, limit)
    return warn_truncated({"count": len(hits), "total_hits": len(hits), "memories": hits,
                           "playbooks": [], "read_only": "current preferences only"})
