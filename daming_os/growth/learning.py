"""Durable experience lifecycle and host-neutral skill distillation."""
from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from ..config import config


class ExperienceStore:
    """Tracks extracted learnings, review state and verified application counts."""
    def __init__(self, db_path: Optional[str] = None):
        raw = Path(db_path or config.GROWTH_DB_PATH)
        self.path = raw if raw.is_absolute() else Path(config.WORKSPACE_ROOT) / raw
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._transaction() as conn:
            conn.execute("CREATE TABLE IF NOT EXISTS experiences (id TEXT PRIMARY KEY, pattern TEXT NOT NULL, lesson TEXT NOT NULL, action_item TEXT NOT NULL, confidence REAL NOT NULL, status TEXT NOT NULL, source_events TEXT NOT NULL, applied_count INTEGER NOT NULL DEFAULT 0, last_applied_at TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL)")

    def _connect(self):
        connection = sqlite3.connect(self.path)
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA busy_timeout=5000")
        connection.execute("PRAGMA foreign_keys=ON")
        return connection

    @contextmanager
    def _transaction(self):
        connection = self._connect()
        try:
            yield connection
            connection.commit()
        finally:
            connection.close()

    def create(self, *, pattern: str, lesson: str, action_item: str, confidence: float,
               source_events: Iterable[Dict[str, Any]], status: str = "pending") -> str:
        identifier = "learning-" + uuid.uuid4().hex
        now = datetime.now(timezone.utc).isoformat()
        with self._transaction() as conn:
            conn.execute("INSERT INTO experiences VALUES (?, ?, ?, ?, ?, ?, ?, 0, NULL, ?, ?)",
                         (identifier, pattern, lesson, action_item, max(0.0, min(1.0, confidence)), status,
                          json.dumps(list(source_events), ensure_ascii=False), now, now))
        return identifier

    def transition(self, identifier: str, status: str) -> None:
        if status not in {"pending", "verified", "deprecated"}:
            raise ValueError(f"Unknown experience status: {status}")
        with self._transaction() as conn:
            if not conn.execute("SELECT 1 FROM experiences WHERE id=?", (identifier,)).fetchone():
                raise KeyError(identifier)
            conn.execute("UPDATE experiences SET status=?, updated_at=? WHERE id=?",
                         (status, datetime.now(timezone.utc).isoformat(), identifier))

    def mark_applied(self, identifier: str) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._transaction() as conn:
            cursor = conn.execute("UPDATE experiences SET applied_count=applied_count+1, last_applied_at=?, updated_at=? WHERE id=? AND status='verified'", (now, now, identifier))
            if cursor.rowcount != 1:
                raise ValueError("Experience must exist and be verified before use")

    def candidates(self, min_confidence: float = 0.7) -> List[Dict[str, Any]]:
        with self._transaction() as conn:
            rows = conn.execute("SELECT id, pattern, lesson, action_item, confidence, applied_count FROM experiences WHERE status='verified' AND confidence>=? ORDER BY confidence DESC, applied_count DESC", (min_confidence,)).fetchall()
        return [{"id": row[0], "pattern": row[1], "lesson": row[2], "action_item": row[3], "confidence": row[4], "applied_count": row[5]} for row in rows]


class SkillDistiller:
    """Emits standard YAML-frontmatter SKILL.md candidates compatible with Muse Code, OpenClaw, and Claude Code."""
    def __init__(self, output_dir: str):
        self.output_dir = Path(output_dir)

    def distill(self, learning: Dict[str, Any]) -> Path:
        if not learning.get("pattern"):
            raise ValueError("A learning pattern is required")
        self.output_dir.mkdir(parents=True, exist_ok=True)
        skill_name = "learning-" + learning["id"].replace("learning-", "")[:16]
        output = self.output_dir / skill_name / "SKILL.md"
        output.parent.mkdir(parents=True, exist_ok=True)
        instruction = str(learning["pattern"]).strip()
        rationale = str(learning.get("lesson", "")).strip()
        verification = str(learning.get("action_item", "")).strip()
        description = (rationale or instruction)[:180]
        frontmatter = "\n".join([
            "---",
            f"name: {json.dumps(skill_name, ensure_ascii=False)}",
            f"description: {json.dumps(description, ensure_ascii=False)}",
            "schema_version: 1",
            "kind: agent-skill-candidate",
            f"source_learning_id: {json.dumps(str(learning['id']), ensure_ascii=False)}",
            "requires_human_review: true",
            "---",
        ])
        body = (
            f"{frontmatter}\n\n"
            f"# {skill_name}\n\n"
            f"## Pattern & Instruction\n\n{instruction}\n\n"
            f"## Rationale\n\n{rationale or 'Distilled from verified agent experience.'}\n\n"
            f"## Verification\n\n{verification or 'Verify on next matching task.'}\n"
        )
        output.write_text(body, encoding="utf-8")
        return output


def playbook_name(task_name):
    import re
    slug = re.sub(r"[^a-zA-Z0-9一-鿿]+", "-", task_name.strip().lower()).strip("-")[:32]
    return "playbook-" + (slug or uuid.uuid4().hex[:8])


class SuccessPlaybookDistiller:
    """Distill a verified multi-step success trajectory into a reusable YAML SKILL.md playbook."""
    def __init__(self, output_dir: str):
        self.output_dir = Path(output_dir)

    def distill(self, task_name: str, steps: List[str], *,
                outcome: str = "verified", key_decisions: Optional[List[str]] = None,
                create_only: bool = False) -> Path:
        cleaned_steps = [str(s).strip() for s in steps if str(s).strip()]
        if not task_name.strip() or not cleaned_steps:
            raise ValueError("task_name and at least one step are required")
        skill_name = playbook_name(task_name)
        output = self.output_dir / skill_name / "SKILL.md"
        output.parent.mkdir(parents=True, exist_ok=True)
        description = f"Verified step-by-step playbook for {task_name.strip()}"[:180]
        frontmatter = "\n".join([
            "---",
            f"name: {json.dumps(skill_name, ensure_ascii=False)}",
            f"description: {json.dumps(description, ensure_ascii=False)}",
            "schema_version: 1",
            "kind: success-playbook",
            f"verified_at: {json.dumps(datetime.now(timezone.utc).isoformat(), ensure_ascii=False)}",
            "---",
        ])
        numbered = "\n".join(f"{idx}. {step}" for idx, step in enumerate(cleaned_steps, start=1))
        decisions = [str(d).strip() for d in (key_decisions or []) if str(d).strip()]
        decisions_block = ("\n## Key Decisions\n\n" + "\n".join(f"- {d}" for d in decisions) + "\n") if decisions else ""
        body = (
            f"{frontmatter}\n\n"
            f"# {task_name.strip()}\n\n"
            f"## Verified Steps\n\n{numbered}\n"
            f"{decisions_block}\n"
            f"## Expected Outcome\n\n{outcome.strip() or 'verified'}\n"
        )
        with output.open("x" if create_only else "w", encoding="utf-8") as handle:
            handle.write(body)
        return output


class SkillLifecyclePruner:
    """Retire degraded or long-unused auto-generated skills into an archive directory."""
    def __init__(self, auto_skills_dir: str, archive_dir: str, usage_ledger_path: str):
        self.auto_skills_dir = Path(auto_skills_dir)
        self.archive_dir = Path(archive_dir)
        self.usage_ledger_path = Path(usage_ledger_path)

    def _load_stats(self) -> Dict[str, Dict[str, Any]]:
        stats: Dict[str, Dict[str, Any]] = {}
        if not self.usage_ledger_path.exists():
            return stats
        for line in self.usage_ledger_path.read_text(encoding="utf-8").splitlines():
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            name = str(row.get("skill", ""))
            if not name:
                continue
            entry = stats.setdefault(name, {"uses": 0, "failures": 0, "successes": 0, "last_seen": ""})
            action = str(row.get("action", ""))
            if action in {"injected", "mcp_loaded", "applied", "success"}:
                entry["uses"] += 1
                if action in {"applied", "success"}:
                    entry["successes"] += 1
            elif action in {"failed", "error", "rolled_back"}:
                entry["uses"] += 1
                entry["failures"] += 1
            ts = str(row.get("timestamp", ""))
            if ts > entry["last_seen"]:
                entry["last_seen"] = ts
        return stats

    def prune(self, *, max_idle_days: int = 45, min_outcomes: int = 3,
              min_success_rate: float = 0.4) -> Dict[str, Any]:
        """Archive auto-generated skills that consistently fail or sit unused past max_idle_days."""
        import shutil
        if not self.auto_skills_dir.exists():
            return {"archived": [], "kept": 0}
        stats = self._load_stats()
        now = datetime.now(timezone.utc)
        archived: List[Dict[str, str]] = []
        kept = 0
        for skill_md in sorted(self.auto_skills_dir.glob("*/SKILL.md")):
            skill_dir = skill_md.parent
            name = skill_dir.name
            entry = stats.get(name, {"uses": 0, "failures": 0, "successes": 0, "last_seen": ""})
            outcomes = entry["successes"] + entry["failures"]
            reason = None
            if outcomes >= min_outcomes and (entry["successes"] / outcomes) < min_success_rate:
                reason = f"low_success_rate ({entry['successes']}/{outcomes})"
            else:
                age_days = (now - datetime.fromtimestamp(skill_md.stat().st_mtime, timezone.utc)).total_seconds() / 86400.0
                if entry["uses"] == 0 and age_days >= max_idle_days:
                    reason = f"unused_for_{int(age_days)}d"
            if reason:
                self.archive_dir.mkdir(parents=True, exist_ok=True)
                dest = self.archive_dir / name
                if dest.exists():
                    shutil.rmtree(dest)
                shutil.move(str(skill_dir), str(dest))
                archived.append({"skill": name, "reason": reason})
            else:
                kept += 1
        return {"archived": archived, "kept": kept}
