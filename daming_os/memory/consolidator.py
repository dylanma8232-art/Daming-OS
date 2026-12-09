import hashlib
import json
import logging
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from ..config import config
from .embeddings import EmbeddingProvider
from .warm import upsert_memory

logger = logging.getLogger("daming_os.memory.consolidator")

class MemoryConsolidator:
    """
    Handles deep sleep background tasks for the 大明记忆系统.
    Consolidates hot memory to warm (LanceDB/SQLite) and cold (Obsidian Markdown) layers.
    """
    def __init__(self, embedding_provider: Optional[EmbeddingProvider] = None, root: Optional[str] = None):
        root = Path(root) if root else Path(config.WORKSPACE_ROOT)
        self.root = root
        self.wiki_dir = root / config.WIKI_DIR
        path = Path(config.SQLITE_META_PATH)
        self.db_path = path if path.is_absolute() else root / path
        self.embedding_provider = embedding_provider
        
    def _init_schema(self, conn: sqlite3.Connection):
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("CREATE TABLE IF NOT EXISTS items (item_id TEXT PRIMARY KEY, title TEXT, content TEXT, importance REAL DEFAULT 0.5, category TEXT DEFAULT 'memory', created_at TEXT, metadata_json TEXT DEFAULT '{}')")
        columns = {row[1] for row in conn.execute("PRAGMA table_info(items)")}
        if "metadata_json" not in columns:
            conn.execute("ALTER TABLE items ADD COLUMN metadata_json TEXT DEFAULT '{}'")
        conn.execute("CREATE VIRTUAL TABLE IF NOT EXISTS memory_fts USING fts5(item_id, content)")
        conn.execute("CREATE TABLE IF NOT EXISTS wiki_edges (source_node TEXT NOT NULL, target_node TEXT NOT NULL, link_type TEXT NOT NULL DEFAULT 'related_to', PRIMARY KEY(source_node, target_node, link_type))")
        conn.execute("CREATE TABLE IF NOT EXISTS incoming_memories (id INTEGER PRIMARY KEY AUTOINCREMENT, session_key TEXT, data_json TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP)")

    def _process_row(self, conn: sqlite3.Connection, row_id: int, session_key: str, raw: str, created_at: str) -> int:
        consolidated = 0
        try:
            data = json.loads(raw)
            content = str(data.get("content", "")).strip()
            metadata = data.get("meta", {})
            if not content:
                return 0
            tenant_id = metadata.get("tenant_id") or ""
            agent_id = metadata.get("agent_id") or ""
            sess_id = metadata.get("session_id") or ""
            scope_str = f"{tenant_id}:{agent_id}:{sess_id}" if (tenant_id or agent_id) else session_key
            item_id = hashlib.sha256(f"{scope_str}:{session_key}:{content}".encode()).hexdigest()
            exists = conn.execute("SELECT 1 FROM items WHERE item_id=?", (item_id,)).fetchone()
            if not exists:
                title = content.replace("\n", " ")[:80]
                timestamp = created_at or datetime.now(timezone.utc).isoformat()
                conn.execute(
                    "INSERT OR IGNORE INTO items (item_id, title, content, importance, category, created_at, metadata_json) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (item_id, title, content, 0.5, "memory", timestamp,
                     json.dumps(metadata, ensure_ascii=False)),
                )
                conn.execute("INSERT OR IGNORE INTO memory_fts (item_id, content) VALUES (?, ?)", (item_id, content))
                category = str(metadata.get("category", "memory"))
                section = "experiences" if category in {"experience", "memory"} else ("reports" if category == "report" else "concepts")
                wiki_path = self.wiki_dir / section / f"{item_id}.md"
                wiki_path.parent.mkdir(parents=True, exist_ok=True)
                wiki_path.write_text(f"# {title}\n\n{content}\n", encoding="utf-8")

                # 构建知识图谱语义连线与实体关联 (Triple Linkage)
                triplets = self._extract_triplets(content)
                for src, tgt, rel in triplets:
                    conn.execute("INSERT OR IGNORE INTO wiki_edges(source_node, target_node, link_type) VALUES (?, ?, ?)", (src, tgt, rel))

                # 记忆「以新换旧」：检测同作用域下高度相似或明确替换偏好的旧记忆并标记 superseded_by
                self._mark_superseded_memories(conn, item_id, content, metadata)

                previous = conn.execute("SELECT item_id FROM items WHERE item_id<>? ORDER BY created_at DESC LIMIT 1", (item_id,)).fetchone()
                if previous:
                    conn.execute("INSERT OR IGNORE INTO wiki_edges(source_node,target_node,link_type) VALUES (?,?,?)", (item_id, previous[0], "related_to"))
                consolidated += 1

            # Vector promotion is intentionally outside the insert
            # branch: a memory created while embeddings were offline
            # must become searchable when a later run has a provider.
            # 项 4：仅在向量提升成功后才删除队列项，否则保留以便下一轮重试。
            vector_promoted = True
            if self.embedding_provider is not None:
                try:
                    vector = self.embedding_provider.embed(content)
                    memory_db = Path(config.MEMORY_DB_PATH)
                    vector_db = memory_db if memory_db.is_absolute() else self.root / memory_db
                    if not upsert_memory(item_id, content, vector, str(vector_db), metadata):
                        vector_promoted = False
                except Exception as exc:
                    # SQLite/FTS remains durable when an embedding service is
                    # unavailable; the next maintenance run can retry it.
                    vector_promoted = False
                    logger.warning("Warm vector promotion failed for %s: %s", item_id, exc)
            if vector_promoted:
                conn.execute("DELETE FROM incoming_memories WHERE id=?", (row_id,))
            else:
                logger.warning("Retaining queue item %s for vector promotion retry", row_id)
        except (ValueError, TypeError) as exc:
            logger.warning("Skipping invalid memory queue item %s: %s", row_id, exc)
        return consolidated

    def run_nightly_consolidation(self):
        """
        Merge redundant L1/L2 data, update semantic representations,
        and generate physical markdown files for long-term storage.
        """
        self.wiki_dir.mkdir(parents=True, exist_ok=True)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.db_path, timeout=30.0)) as conn:
            self._init_schema(conn)
            rows = conn.execute("SELECT id, session_key, data_json, created_at FROM incoming_memories ORDER BY id").fetchall()
            consolidated = 0
            for row_id, session_key, raw, created_at in rows:
                consolidated += self._process_row(conn, row_id, session_key, raw, created_at)
            conn.commit()
            logger.info("Memory consolidation complete: %s new items", consolidated)
            return consolidated

    def _extract_triplets(self, content: str) -> list[tuple[str, str, str]]:
        """从记忆文本中正则/启发式智能抽取实体-关系-实体三元组。"""
        import re
        triplets = []
        # 1. 抽取偏好与关联模式 (e.g., User prefers Python)
        pref_matches = re.findall(r"([A-Za-z0-9_\u4e00-\u9fff]+)\s*(?:偏好|喜欢|推荐|使用|采用)\s*([A-Za-z0-9_\u4e00-\u9fff]+)", content)
        for src, tgt in pref_matches:
            if len(src) >= 2 and len(tgt) >= 2:
                triplets.append((src, tgt, "prefers"))

        # 2. 抽取依赖与架构关系 (e.g., Daming Agent depends on FastAPI)
        dep_matches = re.findall(r"([A-Za-z0-9_\u4e00-\u9fff]+)\s*(?:依赖|基于|运行在|部署在)\s*([A-Za-z0-9_\u4e00-\u9fff]+)", content)
        for src, tgt in dep_matches:
            if len(src) >= 2 and len(tgt) >= 2:
                triplets.append((src, tgt, "depends_on"))

        # 3. 抽取包含与配置关系 (e.g., Config contains API_KEY)
        has_matches = re.findall(r"([A-Za-z0-9_\u4e00-\u9fff]+)\s*(?:包含|配置|设置|绑定)\s*([A-Za-z0-9_\u4e00-\u9fff]+)", content)
        for src, tgt in has_matches:
            if len(src) >= 2 and len(tgt) >= 2:
                triplets.append((src, tgt, "configures"))

        return triplets

    def _mark_superseded_memories(self, conn: sqlite3.Connection, new_item_id: str,
                                  content: str, metadata: dict) -> int:
        """Detect older conflicting/updated preferences in the same scope and mark them superseded."""
        import re
        update_cues = (
            "改用", "以后用", "以后全用", "不再用", "换成", "改为", "不要再用", "已切换",
            "switch to", "instead of", "no longer", "replace ", "from now on", "prefer ",
        )
        lowered = content.lower()
        if not any(cue in lowered for cue in update_cues):
            return 0

        def _grams(text: str) -> set:
            low = text.lower()
            words = set(re.findall(r"[a-z0-9_]{2,}", low))
            for run in re.findall(r"[\u4e00-\u9fff]{2,}", low):
                for i in range(len(run) - 1):
                    words.add(run[i:i + 2])
            return words

        new_grams = _grams(content)
        if not new_grams:
            return 0

        tenant_id = metadata.get("tenant_id")
        agent_id = metadata.get("agent_id")
        rows = conn.execute(
            "SELECT item_id, content, metadata_json FROM items WHERE item_id<>? ORDER BY created_at DESC LIMIT 50",
            (new_item_id,),
        ).fetchall()
        superseded = 0
        for old_id, old_content, old_meta_raw in rows:
            try:
                old_meta = json.loads(old_meta_raw or "{}")
            except (ValueError, TypeError):
                old_meta = {}
            if old_meta.get("superseded_by"):
                continue
            if tenant_id is not None and old_meta.get("tenant_id") != tenant_id:
                continue
            if agent_id is not None and old_meta.get("agent_id") != agent_id:
                continue
            old_grams = _grams(old_content or "")
            if not old_grams:
                continue
            overlap = len(new_grams & old_grams) / max(1, min(len(new_grams), len(old_grams)))
            if overlap >= 0.35:
                old_meta["superseded_by"] = new_item_id
                conn.execute(
                    "UPDATE items SET metadata_json=? WHERE item_id=?",
                    (json.dumps(old_meta, ensure_ascii=False), old_id),
                )
                conn.execute(
                    "INSERT OR IGNORE INTO wiki_edges(source_node, target_node, link_type) VALUES (?, ?, ?)",
                    (new_item_id, old_id, "supersedes"),
                )
                superseded += 1
        return superseded
