from contextlib import closing
import sqlite3
import logging
import json
import math
from pathlib import Path
from typing import List, Dict, Any, Optional

logger = logging.getLogger("daming_os.memory.warm")

def vector_search(query: str, query_vector: List[float], db_path: str, top_k: int = 20) -> List[Dict[str, Any]]:
    """LanceDB Dense Vector Search. Layer 2 (Warm)."""
    try:
        import lancedb
        db = lancedb.connect(db_path)
        tables = db.list_tables()
        if hasattr(tables, 'tables'):
            table_names = list(tables.tables)
        else:
            table_names = list(tables) if isinstance(tables, (list, tuple)) else []

        if 'learnings' in table_names:
            table = db.open_table('learnings')
            results = table.search(query_vector).limit(top_k).to_list()
            return [{"id": r.get("item_id", r.get("id", "")), "score": 1.0 - r.get("_distance", 0), "source": "lancedb"} for r in results]
    except ModuleNotFoundError:
        # LanceDB is an optional accelerator; the local vector fallback is the
        # supported zero-dependency path.
        pass
    except Exception as e:
        logger.warning(f"LanceDB search failed: {e}")
    if top_k <= 0 or not query_vector:
        return []
    try:
        with closing(_local_index(db_path)) as db:
            coords = _coordinates(query_vector)
            if not coords:
                return []
            db.execute("CREATE TEMP TABLE query_weights (axis INTEGER PRIMARY KEY, weight REAL)")
            db.executemany("INSERT INTO query_weights VALUES (?, ?)", coords)
            rows = db.execute("""
                SELECT p.item, SUM(p.weight * q.weight) AS score
                FROM query_weights q CROSS JOIN postings p ON p.axis=q.axis
                GROUP BY p.item HAVING score>0 ORDER BY score DESC, p.item LIMIT ?
            """, (top_k,))
            return [{"id": uid, "score": score, "source": "local-vector"} for uid, score in rows]
    except (OSError, sqlite3.Error, ValueError, TypeError) as exc:
        logger.warning("Local vector lookup unavailable: %s", exc)
        return []


def _coordinates(vector):
    """Unit-length nonzero coordinates. Hash embeddings are usually very sparse."""
    values = [(axis, float(weight)) for axis, weight in enumerate(vector) if weight]
    norm = math.sqrt(sum(w * w for _, w in values))
    return [(axis, w / norm) for axis, w in values] if norm else []


def _replace(db, uid, vector):
    db.execute("DELETE FROM postings WHERE item=?", (uid,))
    db.executemany("INSERT INTO postings VALUES (?, ?, ?)",
                   ((axis, uid, w) for axis, w in _coordinates(vector)))


def _local_index(db_path):
    directory = Path(db_path)
    directory.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(directory / "vectors.sqlite", timeout=10)
    try:
        if not db.execute("PRAGMA user_version").fetchone()[0]:
            db.execute("BEGIN IMMEDIATE")
            if not db.execute("PRAGMA user_version").fetchone()[0]:
                db.execute("""CREATE TABLE postings(axis INTEGER, item TEXT, weight REAL,
                            PRIMARY KEY(axis,item)) WITHOUT ROWID""")
                db.execute("CREATE INDEX by_item ON postings(item)")
                legacy = directory / "fallback-vectors.json"
                if legacy.exists():
                    for record in json.loads(legacy.read_text(encoding="utf-8")):
                        if isinstance(record, dict) and record.get("item_id") and record.get("vector"):
                            _replace(db, record["item_id"], record["vector"])
                db.execute("PRAGMA user_version=1")
            db.commit()
        return db
    except Exception:
        db.close()
        raise


def _upsert_local_fallback(item_id: str, content: str, vector: List[float], db_path: str,
                          metadata: Optional[Dict[str, Any]]) -> bool:
    """Keep text in the primary database and update only the affected postings."""
    try:
        with closing(_local_index(db_path)) as db, db:
            _replace(db, item_id, vector)
        return True
    except (OSError, sqlite3.Error, ValueError, TypeError) as exc:
        logger.warning("Local vector update unavailable: %s", exc)
        return False


def upsert_memory(item_id: str, content: str, vector: List[float], db_path: str,
                  metadata: Optional[Dict[str, Any]] = None) -> bool:
    """Persist a consolidated memory into the Warm vector layer.

    The original OpenClaw deployment received this write from its memory plugin.
    Standalone Daming OS must own it, otherwise its LanceDB query path is empty.
    """
    if not vector:
        return False
    try:
        import lancedb
        db = lancedb.connect(db_path)
        tables = db.list_tables()
        names = list(tables.tables) if hasattr(tables, "tables") else list(tables)
        record = {
            "item_id": item_id,
            "text": content,
            "vector": vector,
            "importance": float((metadata or {}).get("importance", .5)),
            "category": str((metadata or {}).get("category", "memory")),
            "q_value": float((metadata or {}).get("q_value", .5)),
        }
        if "learnings" in names:
            table = db.open_table("learnings")
            # item_id is SHA-256 in the standard consolidator and therefore safe
            # to interpolate after the defensive quote replacement.
            table.delete("item_id = '" + item_id.replace("'", "''") + "'")
            table.add([record])
        else:
            db.create_table("learnings", data=[record])
        return True
    except ModuleNotFoundError:
        logger.debug("LanceDB is not installed; writing the local vector fallback")
        return _upsert_local_fallback(item_id, content, vector, db_path, metadata)
    except Exception as exc:
        logger.warning("LanceDB upsert failed: %s", exc)
        return _upsert_local_fallback(item_id, content, vector, db_path, metadata)
