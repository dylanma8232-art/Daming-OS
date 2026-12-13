"""Quarantine failed revisions. Only promote replayed, version-bound candidates."""
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
import os
import re
import tempfile
import uuid

from .muse_learning import _db, revision


def _text(value, policy, limit=240):
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= limit:
        raise ValueError("Expected a short nonempty check or step")
    value = value.strip()
    if not value.isprintable() or policy.redact(value) != value:
        raise ValueError("Use a nonsensitive, single-line summary")
    return value


def incident(data, policy):
    """Expected is fixed before a new procedure is proposed."""
    details = {key: _text(data.get(key), policy) for key in ("cause", "expected", "actual")}
    if details["expected"] == details["actual"]:
        raise ValueError("A failed check must show a discrepancy")
    return json.dumps(details, ensure_ascii=False)


def pending_repair(runtime, name):
    if not (runtime.workspace / "memory" / "playbooks.sqlite").exists():
        return None
    with closing(_db(runtime)) as db:
        row = db.execute("""SELECT r.id, r.reason FROM repairs r JOIN books b
            ON r.name=b.name AND r.version=b.version
            WHERE r.name=? AND r.promoted IS NULL""", (name,)).fetchone()
    if row:
        return {"repair_id": row[0], "failure": json.loads(row[1]), "next": "repair"}


def _replace(path, body):
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf-8", delete=False) as out:
        try:
            out.write(body)
            out.flush()
            os.fsync(out.fileno())
            os.replace(out.name, path)
        finally:
            if os.path.exists(out.name):
                os.unlink(out.name)


def repair(runtime, action, data):
    policy = runtime.adapter.memory.policy
    ticket = _text(data.get("repair_id"), policy, 64)
    with closing(_db(runtime)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("""SELECT r.name,r.version,r.reason,r.draft,r.token
            FROM repairs r JOIN books b ON b.name=r.name AND b.version=r.version
            WHERE r.id=? AND r.promoted IS NULL""", (ticket,)).fetchone()
        if not row:
            raise ValueError("Unknown, completed or stale repair")
        name, version, reason, draft, token = row
        path = runtime.playbooks.output_dir / name / "SKILL.md"
        if (not re.fullmatch(r"playbook-[a-z0-9一-鿿-]+", name) or path.is_symlink()
                or path.parent.is_symlink() or not path.is_file()):
            raise ValueError("Expected an auto-generated playbook")
        original = path.read_text(encoding="utf-8")
        header, sep, old = original.partition("## Verified Steps\n\n")
        if revision(original) != version or not sep or "kind: success-playbook" not in header:
            raise ValueError("Stale or unsupported playbook")
        details = json.loads(reason)
        if action == "repair":
            steps = data.get("steps")
            if not isinstance(steps, list) or not 2 <= len(steps) <= 12:
                raise ValueError("Provide 2 to 12 revised steps")
            steps = [_text(step, policy) for step in steps]
            numbered = "\n".join(f"{i}. {step}" for i, step in enumerate(steps, 1))
            if len(set(steps)) < 2 or numbered == old.split("\n\n##")[0].strip():
                raise ValueError("Change the workflow before replay")
            check = _text(data.get("control_expected"), policy)
            if check == details["expected"]:
                raise ValueError("Use a distinct control with its own expected result")
            header = re.sub(r"(?m)^verified_at: .*?$", 'verified_at: "' + datetime.now(timezone.utc).isoformat() + '"', header)
            # Keep the original constraints when the source included key decisions.
            _, mark, decisions = old.partition("\n## Key Decisions\n")
            constraints = mark + decisions.partition("\n## Expected Outcome")[0] if mark else ""
            body = (header + sep + numbered + constraints + "\n\n## Expected Outcome\n\n"
                    + _text(data.get("criterion"), policy))
            if len(body.partition("\n---\n")[2]) > 1000:
                raise ValueError("Shorten the procedure before replay")
            token = uuid.uuid4().hex
            draft = json.dumps(dict(body=body, control=check), ensure_ascii=False)
            db.execute("UPDATE repairs SET draft=?,token=? WHERE id=?", (draft, token, ticket))
            return dict(candidate=token, repair_id=ticket, active=False, steps=steps,
                        next="Run revised steps on failure and control. Send both outputs to verify.")
        if not token or data.get("candidate") != token:
            raise ValueError("Missing or stale candidate")
        proposal = json.loads(draft)
        replay = _text(data.get("replay_actual"), policy)
        control = _text(data.get("control_actual"), policy)
        passed = (replay == details["expected"] and control == proposal["control"])
        db.execute("INSERT INTO checks VALUES (?,?,?,?)", (ticket, token, int(passed),
                   hashlib.sha256(json.dumps([replay, control]).encode()).hexdigest()))
        if not passed:
            db.execute("UPDATE repairs SET token=NULL WHERE id=?", (ticket,))
            return dict(promoted=False, paused=True, replay_ok=replay == details["expected"],
                        control_ok=control == proposal["control"], next="repair")
        body = proposal["body"] + "\n"
        new = revision(body)
        if path.read_text(encoding="utf-8") != original:
            raise ValueError("Playbook changed during repair")
        db.execute("UPDATE repairs SET promoted=?,previous=? WHERE id=?", (new, original, ticket))
        db.execute("UPDATE books SET version=?, failures=0 WHERE name=? AND version=?", (new, name, version))
        _replace(path, body)
        try:
            db.commit()
        except Exception:
            _replace(path, original)
            raise
        runtime.skills.invalidate(name)
        return dict(promoted=True, version=new, previous_version=version, paused=False)
