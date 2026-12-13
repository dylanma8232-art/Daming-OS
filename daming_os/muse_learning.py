"""Workspace-local, revision-specific playbook results and bounded recall."""
from contextlib import closing
import hashlib
import json
import re
import sqlite3

from .memory.runtime import estimate_tokens


def aliases_for(args, policy):
    aliases = args.get("aliases", [])
    if not isinstance(aliases, list) or len(aliases) > 8 or not all(
            isinstance(a, str) and 2 <= len(a.strip()) <= 80 and policy.redact(a) == a
            and "\n" not in a for a in aliases):
        raise ValueError("aliases must contain up to eight short, non-sensitive phrases")
    return list(dict.fromkeys(a.strip().casefold() for a in aliases))


def revision(text):
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def _db(runtime):
    db = sqlite3.connect(runtime.workspace / "memory" / "playbooks.sqlite")
    db.execute("""CREATE TABLE IF NOT EXISTS books(
        name TEXT PRIMARY KEY, version TEXT, aliases TEXT, failures INTEGER DEFAULT 0)""")
    db.execute("""CREATE TABLE IF NOT EXISTS results(
        name TEXT, version TEXT, run TEXT, passed INTEGER,
        PRIMARY KEY(name,version,run))""")
    db.execute("""CREATE TABLE IF NOT EXISTS repairs(
        id TEXT PRIMARY KEY, name TEXT, version TEXT, reason TEXT, draft TEXT, token TEXT,
        promoted TEXT, previous TEXT, UNIQUE(name,version))""")
    db.execute("""CREATE TABLE IF NOT EXISTS checks(
        repair TEXT, token TEXT, passed INTEGER, digest TEXT, PRIMARY KEY(repair,token))""")
    return db


def register_book(runtime, path, aliases):
    version = revision(path.read_text(encoding="utf-8"))
    with closing(_db(runtime)) as db, db:
        db.execute("INSERT OR REPLACE INTO books VALUES (?,?,?,0)",
                   (path.parent.name, version, json.dumps(aliases)))
    return version


def book_states(runtime):
    if not (runtime.workspace / "memory" / "playbooks.sqlite").exists():
        return {}
    with closing(_db(runtime)) as db:
        rows = db.execute("""SELECT b.name,b.version,b.aliases,b.failures,r.id FROM books b
            LEFT JOIN repairs r ON r.name=b.name AND r.version=b.version AND r.promoted IS NULL""")
        return {name: (version, json.loads(aliases), max(2, failures) if pending else failures)
                for name, version, aliases, failures, pending in rows}


def record_result(runtime, data, *, reason=None):
    name, version, run, passed = (data.get(k) for k in ("name", "version", "run_id", "passed"))
    if not all(isinstance(s, str) and s.strip() and len(s) <= 120 for s in (name, version, run)) or type(passed) is not bool:
        raise ValueError("Provide name, version, unique run_id and boolean passed")
    if not name.startswith("playbook-") or name not in runtime.skills.discover():
        raise ValueError("Unknown playbook")
    skill = runtime.skills.load(name)
    if not skill or not skill.path.is_file() or revision(skill.body) != version:
        raise ValueError("Stale playbook revision")
    with closing(_db(runtime)) as db, db:
        db.execute("INSERT OR IGNORE INTO books VALUES (?,?,'[]',0)", (name, version))
        row = db.execute("SELECT failures FROM books WHERE name=? AND version=?", (name, version)).fetchone()
        if not row:
            raise ValueError("Stale playbook revision")
        run_hash = hashlib.sha256(run.encode()).hexdigest()
        repair_id = hashlib.sha256(json.dumps([name, version, run_hash]).encode()).hexdigest()
        pending = db.execute("SELECT id FROM repairs WHERE name=? AND version=? AND promoted IS NULL",
                             (name, version)).fetchone()
        if pending:
            return {"recorded": False, "paused": True, "repair_id": pending[0], "next": "repair"}
        written = db.execute("INSERT OR IGNORE INTO results VALUES (?,?,?,?)",
                             (name, version, run_hash, passed)).rowcount
        failures = row[0]
        if written:
            failures = 0 if passed else failures + 1
            db.execute("UPDATE books SET failures=? WHERE name=?", (failures, name))
        if reason and written and not passed:
            db.execute("INSERT INTO repairs(id,name,version,reason) VALUES(?,?,?,?)",
                       (repair_id, name, version, reason))
    if written:
        runtime.skill_usage.record(name, "success" if passed else "failed",
                                   result="passed" if passed else "failed", version=version)
    if reason and written and not passed:
        return {"recorded": True, "paused": True, "repair_id": repair_id, "next": "repair"}
    return {"recorded": bool(written), "consecutive_failures": failures, "paused": failures >= 2}


def skip_capture(prompt, output):
    if re.search(r"不要?记住|不用记|别记|不要记录|不要保存|别保存|不用保存|不留存|仅本次|只限这次|临时使用|do not (save|remember)|don't (save|remember)|just this once",
                 prompt + " " + output, re.I):
        return True
    return bool(re.fullmatch(r"(好的?|收到|明白了?|不客气|谢谢|已完成|没问题|可以|hi|hello|ok(ay)?|done|thanks?)[\s。！.!]*",
                             output, re.I)) or output == prompt


def pack_context(memories, books, budget=256):
    """Bound text without silently cutting a procedure in half."""
    sections = ["History only. Verify before reuse."]
    for book in books[:1]:
        title = f'{book["name"]}@{book["version"]}'
        title += " — after verified use report playbook_result with unique run_id."
        if book.get("truncated") or estimate_tokens(title + book["body"]) > budget - 48:
            sections.append(title + " — load with get_skill before use.")
        else:
            sections.append(title + "\n" + book["body"])
    for item in memories:
        text = item["content"].strip()
        prefix = "\n\n".join(sections) + "\n\n- "
        remaining = budget - estimate_tokens(prefix) - 4
        if remaining < 12:
            break
        if estimate_tokens(text) > remaining or len(text) > 400:
            text = text[:min(remaining, 395)] + "…"
        sections.append("- " + text)
    while sections and estimate_tokens("\n\n".join(sections)) > budget:
        sections.pop()
    return "\n\n".join(sections)[:2400]

# Expand concepts only for multi-part matches. A lone shared noun is weak evidence.
CONCEPTS = (
    ("检查", "核查", "核对", "核验", "检验", "verify", "check"),
    ("汇总", "汇报", "总结", "summarize", "summary"),
    ("校审", "审核", "审批", "签批", "approve", "approval"),
    ("限额", "上限", "额度", "limit", "cap"),
    ("账单", "发票", "invoice", "invoices"),
    ("货币", "币种", "currency", "denomination"),
    ("合同", "合约", "contract", "contracts"),
    ("交付", "递交", "delivery", "deliver"),
    ("订单", "order", "orders"),
    ("报告", "报表", "report", "reports"),
    ("标准", "规范", "requirements", "standards"),
    ("复盘", "回顾", "retrospective"),
    ("客户", "customer", "client"),
    ("格式", "版式", "格式要求", "format", "layout"),
    ("差旅", "出差", "travel"),
    ("费用", "成本", "开销", "cost", "expense"),
    ("发布", "上线", "release", "deploy"),
)


def concepts(text):
    from .memory.db import topic_matches
    return {i for i, group in enumerate(CONCEPTS) if any(topic_matches(t, text) for t in group)}


def concept_match(query_concepts, topic):
    keywords = concepts(topic)
    return len(keywords) >= 2 and keywords <= query_concepts
