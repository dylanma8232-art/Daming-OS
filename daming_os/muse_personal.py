"""CLI entry for personal Muse VMs without MCP or lifecycle hooks."""
import hashlib
from pathlib import Path
import uuid

from .mcp_server import DamingMCPServer


def install_skill(skills_dir: str, *, code=False) -> dict:
    name = "daming-recall" if code else "daming-memory"
    source = Path(__file__).parent / "resources" / name / "SKILL.md"
    target = Path(skills_dir).expanduser().resolve() / name / "SKILL.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    body = source.read_bytes()
    if target.exists():
        existing = target.read_bytes()
        stock = ({"b83fa5f7f61bad1753dd139608a0b68353630291c01850a4025a11ed2b413041"} if code else {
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
        if action == "remember":
            return server.call_tool("memory_store", {
                "aliases": data.get("aliases", []), "category": "preference", "key": required("key"), "content": required("content"),
                "session_id": uuid.uuid4().hex,
            })
        if action == "recall":
            reply = server.call_tool("memory_recall", {
                "query": required("query"), "top_k": 3, "topics_only": data.get("topics_only", False),
            })
            if "playbooks" in reply:
                books = reply["playbooks"]
                reply["playbook_count"] = len(books)
                reply["total_hits"] = len(books) + reply["count"]
                if not books:
                    from .growth.learning import playbook_name
                    from .muse_repair import pending_repair
                    from .muse_semantic import OPT_OUT
                    if not OPT_OUT.search(data["query"]):
                        pending = pending_repair(server.runtime, playbook_name(data["query"]))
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
            if meta.get("metadata", {}).get("agent_id") != server.default_agent_id:
                return {"forgotten": False, "item_id": item_id}
            return server.call_tool("memory_forget", {"item_id": item_id})
        raise ValueError("Unsupported Muse action")
    finally:
        server.close()
