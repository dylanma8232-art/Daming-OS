"""Local CLI counters contain no prompts, results or user identifiers."""
from contextlib import closing
import os
from pathlib import Path
import sqlite3


def record_call(root, action):
    with closing(sqlite3.connect(root / "memory" / "usage.sqlite")) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS calls(at INTEGER, action TEXT)")
        db.execute("DELETE FROM calls WHERE at < strftime('%s','now','-7 days')")
        db.execute("INSERT INTO calls VALUES (strftime('%s','now'), ?)", (action,))


def diagnostics(root, services):
    counts = {"recall": 0, "finish": 0}
    path = root / "memory" / "usage.sqlite"
    if path.is_file():
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
            counts.update(db.execute("SELECT action,count(*) FROM calls WHERE at >= "
                                     "strftime('%s','now','-7 days') GROUP BY action"))
    sizes = {}
    for folder, _, files in os.walk(root):
        for name in files:
            file = Path(folder) / name
            if file.is_symlink():
                continue
            key = str(file.relative_to(root)) if name.endswith((".db", ".sqlite")) else file.relative_to(root).parts[0]
            try:
                sizes[key] = sizes.get(key, 0) + file.stat().st_size
            except OSError:
                continue
    return {"mode": "Personal Muse CLI runs on demand. Maintenance requires a host scheduler or manual run.",
            "cli_calls_7d": counts, "usage_notice": "No recorded calls in 7 days" if not any(counts.values())
            else "Includes tests and retries. Does not measure task success.",
            "maintenance_never_run": [s["job"] for s in services.values()
                                      if s.get("job") in ("daily-maintenance", "weekly-governance")
                                      and not s.get("last_run")],
            "bytes": sizes, "total_bytes": sum(sizes.values())}
