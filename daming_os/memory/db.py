import sqlite3
import json
import logging
import re
import threading
from contextlib import closing
from pathlib import Path
from typing import Dict, List, Any, Optional

from ..config import config

_local = threading.local()

def _get_fts_connection(db_path: str) -> sqlite3.Connection:
    """Thread-local connection cache for FTS search to eliminate DDL latency."""
    if not hasattr(_local, "fts_conns"):
        _local.fts_conns = {}

    if db_path not in _local.fts_conns:
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(db_path)
        # Ensure FTS5 table exists only once per connection setup
        conn.execute('''
            CREATE VIRTUAL TABLE IF NOT EXISTS memory_fts USING fts5(
                item_id, content
            )
        ''')
        _local.fts_conns[db_path] = conn

    return _local.fts_conns[db_path]

logger = logging.getLogger("daming_os.memory.db")

def topic_matches(topic: str, query: str) -> bool:
    """Allow a Chinese possessive particle while keeping ASCII word boundaries."""
    topic = topic.casefold()
    if not topic:
        return False
    pattern = re.escape(topic)
    if topic[0].isascii() and topic[0].isalnum():
        pattern = r"(?<![a-z0-9])" + pattern
    if topic[-1].isascii() and topic[-1].isalnum():
        pattern += r"(?![a-z0-9])"
    text = query.casefold()
    if re.search(pattern, text):
        return True
    if "的" in text:
        return bool(re.search(pattern, re.sub(r"(?<=[\u3400-\u9fff])的(?=[\u3400-\u9fff])", "", text)))
    return False


class HardenedSQLiteManager:
    """
    Manager for interacting with the main memory metadata SQLite database.
    """
    def __init__(self, db_path: Optional[str] = None):
        raw = Path(db_path or config.SQLITE_META_PATH)
        self.db_path = str(raw if raw.is_absolute() else Path(config.WORKSPACE_ROOT) / raw)

    def _get_connection(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _extract_item_meta(self, row: sqlite3.Row) -> Dict[str, Any]:
        metadata = {}
        if "metadata_json" in row.keys() and row["metadata_json"]:
            try:
                metadata = json.loads(row["metadata_json"])
            except Exception as parse_e:
                # Use item_id if available, otherwise just log the error
                item_id = row["item_id"] if "item_id" in row.keys() else "unknown"
                logger.warning(f"Failed to parse metadata_json for {item_id}: {parse_e}")

        return {
            "importance": row["importance"],
            "category": row["category"],
            "created_at": row["created_at"] if "created_at" in row.keys() else None,
            "metadata": metadata
        }

    def get_adjacency_list(self) -> Dict[str, List[Dict[str, Any]]]:
        """从 SQLite wiki_edges 加载邻接表，并根据 link_type 进行多维语义扩散加权"""
        adj_list = {}
        try:
            with closing(self._get_connection()) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='wiki_edges'")
                if not cursor.fetchone():
                    return adj_list

                # 3.0 DDL 列名变更为 source_node, target_node, 包含 link_type 分类
                cursor.execute("SELECT source_node, target_node, link_type FROM wiki_edges")
                for row in cursor.fetchall():
                    src = row['source_node']
                    target = row['target_node']
                    link_type = row['link_type']
                    
                    # 根据语义分类 link_type 赋予动态扩散能量权重
                    if link_type == "depends_on":
                        weight = 1.0
                    elif link_type == "causes":
                        weight = 0.9
                    elif link_type == "extends":
                        weight = 0.8
                    else:
                        weight = 0.5
                        
                    if src not in adj_list:
                        adj_list[src] = []
                    adj_list[src].append({"target_node": target, "weight": weight})
        except Exception as e:
            logger.warning(f"Failed to get adjacency list: {e}")
        return adj_list

    def identifier_hits(self, identifier, scope, policy, limit, max_chars):
        """A lexical identifier must not lose its rank to a vector hash collision."""
        with closing(self._get_connection()) as conn:
            if not conn.execute("SELECT 1 FROM sqlite_master WHERE name='memory_fts'").fetchone():
                return []
            rows = conn.execute("""
                SELECT i.item_id, i.content, i.metadata_json FROM memory_fts f
                JOIN items i ON i.item_id=f.item_id
                WHERE memory_fts MATCH ? ORDER BY i.rowid DESC
            """, ('content : "' + identifier.replace('"', '""') + '"',))
            result = []
            for row in rows:
                meta = json.loads(row["metadata_json"])
                if (meta.get("agent_id") != scope.agent_id or meta.get("tenant_id") != scope.tenant_id
                        or scope.session_id and meta.get("session_id") != scope.session_id
                        or meta.get("superseded_by") or policy.is_expired(meta)):
                    continue
                if topic_matches(identifier, row["content"]):
                    result.append({"id": row["item_id"], "content": row["content"][:max_chars],
                                    "truncated": len(row["content"]) > max_chars,
                                   "source": "identifier"})
                if len(result) >= limit:
                    break
            return result

    def current_preferences(self, query, scope, policy, limit, max_chars, *, topics_only=False, exact=False, only_id=None, search_content=False):
        """Fetch current topics before ranking so historical versions cannot crowd them out."""
        with closing(self._get_connection()) as conn:
            if not conn.execute("SELECT 1 FROM sqlite_master WHERE name='current_preferences'").fetchone():
                return []
            content = "NULL" if topics_only else "i.content"
            rows = conn.execute(f"""
                SELECT p.topic, i.item_id, {content} AS content, i.metadata_json FROM current_preferences p
                JOIN items i ON p.item_id=i.item_id
                WHERE p.tenant=? AND p.agent=? AND (? IS NULL OR p.item_id=?)
                ORDER BY CASE WHEN ? THEN length(p.topic) ELSE 0 END DESC, i.rowid DESC
            """, (scope.tenant_id or "", scope.agent_id or "", only_id, only_id, query is not None))
            matches = []
            for row in rows:
                meta = json.loads(row["metadata_json"])
                if exact and row["topic"] != query:
                    continue
                if search_content and query.casefold() not in row["content"].casefold():
                    continue
                if not search_content and not exact and query is not None and not any(topic_matches(t, query) for t in
                                                 [row["topic"], *meta.get("aliases", [])]):
                    continue
                if scope.session_id and meta.get("session_id") != scope.session_id:
                    continue
                if meta.get("superseded_by") or policy.is_expired(meta):
                    continue
                if topics_only:
                    topic = row["topic"]
                    if len(topic) <= 40 and policy.redact(topic) == topic and topic.isprintable():
                        matches.append(topic)
                else:
                    matches.append({"id": row["item_id"], "content": row["content"][:max_chars],
                                    "truncated": len(row["content"]) > max_chars,
                                    "source": "current_preference"})
                if len(matches) >= limit:
                    break
            return matches

    def get_top_items(self, limit: int = 20) -> List[Dict[str, Any]]:
        """Fallback method to get top items if vector search fails"""
        items = []
        try:
            with closing(self._get_connection()) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='items'")
                if not cursor.fetchone():
                    return items

                cursor.execute(
                    "SELECT item_id, title, created_at FROM items ORDER BY created_at DESC LIMIT ?", 
                    (limit,)
                )
                for row in cursor.fetchall():
                    items.append({
                        "item_id": row["item_id"],
                        "title": row["title"],
                        "created_at": row["created_at"]
                    })
        except Exception as e:
            logger.warning(f"Failed to get top items: {e}")
        return items

    def get_item_meta(self, item_id: str) -> Optional[Dict[str, Any]]:
        """获取节点的元数据 (importance, category 等)"""
        try:
            with closing(self._get_connection()) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='items'")
                if not cursor.fetchone():
                    return None

                cursor.execute(
                    "SELECT importance, category, created_at, metadata_json FROM items WHERE item_id = ?",
                    (item_id,)
                )
                row = cursor.fetchone()
                if row:
                    return self._extract_item_meta(row)
        except Exception as e:
            logger.warning(f"Failed to get item meta for {item_id}: {e}")
        return None

    def get_items_meta(self, item_ids: List[str]) -> Dict[str, Dict[str, Any]]:
        """批量获取节点的元数据"""
        if not item_ids:
            return {}

        try:
            with closing(self._get_connection()) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='items'")
                if not cursor.fetchone():
                    return {}

                # Use chunks of 999 to avoid SQLite's parameter limit
                result = {}
                chunk_size = 999
                for i in range(0, len(item_ids), chunk_size):
                    chunk = item_ids[i:i + chunk_size]
                    placeholders = ",".join(["?"] * len(chunk))

                    cursor.execute(
                        f"SELECT item_id, importance, category, created_at, metadata_json FROM items WHERE item_id IN ({placeholders})",
                        chunk
                    )

                    for row in cursor.fetchall():
                        result[row["item_id"]] = self._extract_item_meta(row)
                return result
        except Exception as e:
            logger.warning(f"Failed to get items meta: {e}")
        return {}

    def update_item_qvalue(self, item_id: str, delta: float) -> Optional[float]:
        """Reinforce or penalize a memory item's utility Q-value in [0.05, 1.0]."""
        try:
            with closing(self._get_connection()) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='items'")
                if not cursor.fetchone():
                    return None
                cursor.execute("SELECT metadata_json FROM items WHERE item_id = ?", (item_id,))
                row = cursor.fetchone()
                if not row:
                    return None
                try:
                    metadata = json.loads(row["metadata_json"] or "{}")
                except (ValueError, TypeError):
                    metadata = {}
                current = float(metadata.get("q_value", 0.5))
                updated = round(max(0.05, min(1.0, current + float(delta))), 4)
                metadata["q_value"] = updated
                metadata["feedback_count"] = int(metadata.get("feedback_count", 0)) + 1
                cursor.execute(
                    "UPDATE items SET metadata_json = ? WHERE item_id = ?",
                    (json.dumps(metadata, ensure_ascii=False), item_id),
                )
                conn.commit()
                return updated
        except Exception as exc:
            logger.warning("Failed to update q_value for %s: %s", item_id, exc)
            return None

    def forget_item(self, item_id: str) -> bool:
        """Delete an outdated or contradicted memory from items and FTS5 index."""
        try:
            with closing(self._get_connection()) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='items'")
                if not cursor.fetchone():
                    return False
                if cursor.execute("SELECT 1 FROM sqlite_master WHERE name='current_preferences'").fetchone():
                    row = cursor.execute("SELECT metadata_json FROM items WHERE item_id=?", (item_id,)).fetchone()
                    if row:
                        queue_id = json.loads(row[0] or "{}").get("preference_queue_id")
                        if queue_id:
                            cursor.execute("DELETE FROM incoming_memories WHERE id=?", (queue_id,))
                    cursor.execute("DELETE FROM current_preferences WHERE item_id=?", (item_id,))
                cursor.execute("DELETE FROM items WHERE item_id = ?", (item_id,))
                deleted = cursor.rowcount > 0
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='memory_fts'")
                if cursor.fetchone():
                    cursor.execute("DELETE FROM memory_fts WHERE item_id = ?", (item_id,))
                conn.commit()
                return deleted
        except Exception as exc:
            logger.warning("Failed to forget item %s: %s", item_id, exc)
            return False

def _extract_search_terms(query: str) -> List[str]:
    """Extract ASCII words and CJK bigrams for zero-dependency multilingual search."""
    cleaned = re.sub(r"^scope:[^\n]*\n", "", query)
    terms: List[str] = []
    seen = set()
    for word in re.findall(r"[A-Za-z0-9_]+", cleaned.lower()):
        if len(word) >= 2 and word not in seen:
            seen.add(word)
            terms.append(word)
    for run in re.findall(r"[\u4e00-\u9fff\u3400-\u4dbf]+", cleaned):
        if len(run) == 1:
            if run not in seen:
                seen.add(run)
                terms.append(run)
        else:
            for idx in range(len(run) - 1):
                gram = run[idx:idx + 2]
                if gram not in seen:
                    seen.add(gram)
                    terms.append(gram)
    return terms[:24]


def fts5_search(query: str, db_path: Optional[str] = None, top_k: int = 10) -> List[Dict[str, Any]]:
    """SQLite FTS5 稀疏关键字检索（含零依赖中文 bigram 回退）"""
    raw = Path(db_path or config.SQLITE_META_PATH)
    db_path = str(raw if raw.is_absolute() else Path(config.WORKSPACE_ROOT) / raw)
    results: List[Dict[str, Any]] = []
    seen_ids = set()
    try:
        conn = _get_fts_connection(db_path)
        cursor = conn.cursor()

        # 清洗查询文本，转换为 FTS5 MATCH 语法
        cleaned_text = re.sub(r"^scope:[^\n]*\n", "", query)
        clean_query = ''.join(c if c.isalnum() else ' ' for c in cleaned_text)
        match_query = ' OR '.join(w for w in clean_query.split() if w)

        if match_query:
            cursor.execute('''
                SELECT item_id, rank
                FROM memory_fts
                WHERE memory_fts MATCH ?
                ORDER BY rank
                LIMIT ?
            ''', (match_query, top_k))
            for row in cursor.fetchall():
                item_id = row[0]
                rank = row[1]
                seen_ids.add(item_id)
                results.append({"id": item_id, "score": abs(rank), "source": "fts5"})

        # 零依赖中文/CJK 检索增强：SQLite 默认 unicode61 对连续中文不切词，
        # 当结果不足且查询含中文或词元时，使用参数化 bigram 匹配补齐召回。
        if len(results) < top_k:
            terms = _extract_search_terms(cleaned_text)
            has_cjk = bool(re.search(r"[\u4e00-\u9fff\u3400-\u4dbf]", cleaned_text))
            if terms and (has_cjk or not results):
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='items'")
                if cursor.fetchone():
                    like_clauses = " OR ".join("LOWER(content) LIKE ?" for _ in terms)
                    params = [f"%{t}%" for t in terms]
                    cursor.execute(
                        f"SELECT item_id, content FROM items WHERE {like_clauses} ORDER BY created_at DESC LIMIT ?",
                        params + [top_k * 4],
                    )
                    scored = []
                    for row in cursor.fetchall():
                        item_id = row[0]
                        if item_id in seen_ids:
                            continue
                        lowered_content = (row[1] or "").lower()
                        hits = sum(1 for t in terms if t in lowered_content)
                        if hits > 0:
                            scored.append((hits / len(terms), item_id))
                    scored.sort(key=lambda pair: -pair[0])
                    for score, item_id in scored[: top_k - len(results)]:
                        seen_ids.add(item_id)
                        results.append({"id": item_id, "score": round(score, 4), "source": "cjk_like"})
        return results
    except Exception as e:
        logger.warning(f"FTS5 search failed: {e}")
        return results


def search_incoming_memories(query: str, db_path: Optional[str] = None, limit: int = 10) -> List[Dict[str, Any]]:
    """Search hot incoming_memories queue so newly stored turns are immediately recallable."""
    raw = Path(db_path or config.SQLITE_META_PATH)
    db_path = str(raw if raw.is_absolute() else Path(config.WORKSPACE_ROOT) / raw)
    terms = _extract_search_terms(query)
    if not terms:
        return []
    try:
        with closing(sqlite3.connect(db_path)) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='incoming_memories'")
            if not cursor.fetchone():
                return []
            cursor.execute(
                "SELECT id, session_key, data_json, created_at FROM incoming_memories ORDER BY id DESC LIMIT 200"
            )
            matches: List[Dict[str, Any]] = []
            for row_id, session_key, raw_json, created_at in cursor.fetchall():
                try:
                    data = json.loads(raw_json)
                except (ValueError, TypeError):
                    continue
                content = str(data.get("content", "")).strip()
                if not content:
                    continue
                lowered = content.lower()
                hits = sum(1 for t in terms if t in lowered)
                if hits <= 0:
                    continue
                matches.append({
                    "id": f"hot:{row_id}",
                    "content": content,
                    "metadata": data.get("meta", {}) if isinstance(data.get("meta"), dict) else {},
                    "created_at": created_at,
                    "score": round(hits / len(terms), 4),
                    "source": "hot_queue",
                })
            matches.sort(key=lambda item: -item["score"])
            return matches[:limit]
    except Exception as exc:
        logger.warning("Hot queue search failed: %s", exc)
        return []

def get_markdown_content(item_id: str, sqlite_manager: HardenedSQLiteManager) -> Optional[str]:
    """Retrieves physical content for an item"""
    try:
        with closing(sqlite_manager._get_connection()) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='items'")
            if not cursor.fetchone():
                return None
            
            cursor.execute("SELECT content FROM items WHERE item_id = ?", (item_id,))
            row = cursor.fetchone()
            if row:
                return row["content"]
    except Exception as e:
        logger.warning(f"Failed to fetch content for {item_id}: {e}")
    return None

def get_markdown_contents(item_ids: List[str], sqlite_manager: HardenedSQLiteManager) -> Dict[str, str]:
    """Retrieves physical content for multiple items"""
    contents = {}
    if not item_ids:
        return contents

    try:
        with closing(sqlite_manager._get_connection()) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='items'")
            if not cursor.fetchone():
                return contents

            placeholders = ','.join(['?'] * len(item_ids))
            query = f"SELECT item_id, content FROM items WHERE item_id IN ({placeholders})"
            cursor.execute(query, item_ids)
            for row in cursor.fetchall():
                contents[row["item_id"]] = row["content"]
    except Exception as e:
        logger.warning(f"Failed to fetch content for multiple items: {e}")
    return contents

def queue_incoming_memory(session_key: str, memory_data: Dict[str, Any], db_path: Optional[str] = None) -> bool:
    """无锁单向写入: 将新记忆存入 incoming_memories 队列"""
    raw = Path(db_path or config.SQLITE_META_PATH)
    db_path = str(raw if raw.is_absolute() else Path(config.WORKSPACE_ROOT) / raw)

    if not hasattr(_local, 'conns'):
        _local.conns = {}

    conn = _local.conns.get(db_path)

    try:
        if conn is None:
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(db_path)
            conn.execute('PRAGMA journal_mode=WAL')
            cursor = conn.cursor()
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS incoming_memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_key TEXT,
                    data_json TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            _local.conns[db_path] = conn

        cursor = conn.cursor()
        cursor.execute(
            'INSERT INTO incoming_memories (session_key, data_json) VALUES (?, ?)',
            (session_key, json.dumps(memory_data, ensure_ascii=False))
        )
        conn.commit()
        return True
    except Exception as e:
        if 'conn' in locals() and conn is not None:
            try:
                conn.rollback()
            except Exception:
                pass
        logger.error(f"Failed to queue memory: {e}")
        return False
