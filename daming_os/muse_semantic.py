"""Local preference routing. Rank names only, then re-read the selected current value."""
from functools import lru_cache
import hashlib
import json
import logging
import os
from pathlib import Path
import re
import tempfile


MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
REVISION = "e8f8c211226b894fcb81acc59f3b34ba3efd5f42"
FILES = {
    "model.onnx": ("onnx/model_qint8_arm64.onnx", "783fea82d71a58179b830a4dbd2d58447e640609e98eedf9ffa12622d375a672"),
    "tokenizer.json": ("tokenizer.json", "2c3387be76557bd40970cec13153b3bbf80407865484b209e655e5e4729076b8"),
}


def model_dir():
    return Path(os.getenv("DAMING_MUSE_MODEL") or "~/.daming/models/multilingual-minilm").expanduser()


def digest(path):
    sha = hashlib.sha256()
    with path.open("rb") as src:
        for chunk in iter(lambda: src.read(1024 * 1024), b""):
            sha.update(chunk)
    return sha.hexdigest()


def install_model():
    """Only this explicit CLI action downloads weights. No prompt or workspace is sent."""
    import urllib.request
    root = model_dir()
    root.mkdir(parents=True, exist_ok=True)
    for name, (remote, checksum) in FILES.items():
        target = root / name
        if target.exists():
            if digest(target) != checksum:
                raise ValueError(f"Unexpected existing file: {target}")
            continue
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            path = Path(tmp) / name
            with urllib.request.urlopen(f"https://huggingface.co/{MODEL}/resolve/{REVISION}/{remote}",
                                        timeout=90) as response, path.open("wb") as out:
                for chunk in iter(lambda: response.read(1024 * 1024), b""):
                    out.write(chunk)
            if digest(path) != checksum:
                raise ValueError(f"Checksum mismatch: {name}")
            path.replace(target)
    model = _encoder(root)
    model(["test"])
    return {"ready": True, "model": MODEL, "path": str(root), "revision": REVISION}


@lru_cache(maxsize=1)
def _encoder(root):
    import numpy as np
    import onnxruntime as ort
    from tokenizers import Tokenizer
    for name, (_, checksum) in FILES.items():
        if digest(root / name) != checksum:
            raise ValueError("Incorrect model revision")
    tokenizer = Tokenizer.from_file(str(root / "tokenizer.json"))
    tokenizer.enable_padding(pad_id=1, pad_token="<pad>")
    tokenizer.enable_truncation(max_length=96)
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 2
    session = ort.InferenceSession(str(root / "model.onnx"), opts, providers=["CPUExecutionProvider"])

    def encode(texts):
        batch = tokenizer.encode_batch(texts)
        mask = np.array([item.attention_mask for item in batch], dtype=np.int64)
        states = session.run(None, {
            "input_ids": np.array([item.ids for item in batch], dtype=np.int64),
            "attention_mask": mask, "token_type_ids": np.zeros_like(mask),
        })[0]
        pooled = (states * mask[:, :, None]).sum(axis=1)
        return pooled / np.maximum(np.linalg.norm(pooled, axis=1, keepdims=True), 1e-9)
    return encode


def scores(query, topics):
    root = model_dir()
    if not (root / "model.onnx").is_file() or not topics:
        return []
    try:
        from .muse_worker import shared_scores
        shared = shared_scores(root, query, topics)
        return shared if shared is not None else local_scores(root, query, topics)
    except Exception as exc:  # Optional dependency/model errors must not disable lexical recall.
        logging.getLogger(__name__).warning("Muse semantic fallback (%s)", type(exc).__name__)
        return []


def local_scores(root, query, topics):
    encode = _encoder(root)
    vector = encode([query[:512]])[0]
    result = []
    for i in range(0, len(topics), 16):
        result.extend((encode(topics[i:i+16]) @ vector).tolist())
    return result


REUSE = re.compile(r"照旧|按惯例|照常|以往|上回|上次|老规矩|以前|之前|照例|平时|惯用|常用|默认|按原来|通常|"
                   r"\b(as usual|last time|as before|preferred|normally|previous|usual|normally use|default)\b", re.I)
OPT_OUT = re.compile(r"(?:别|不要|不用|不必|无需|忽略|跳过|不(?=参考|用历史|查历史))(?:再|去)?(?:查|用|参考|读取|回忆|套用)?(?:以前|上次|历史|旧的?|记忆|偏好|惯例)|"
                     r"从零开始|仅本次|只限这次|\b(?:from scratch|ignore (?:my |the )?(?:history|memory|previous|preferences)|"
                     r"(?:do not|don't) (?:recall|use|look up) (?:my |the )?(?:old|previous|memory|history|preferences))\b", re.I)

# Attribute conflicts often score higher than correct paraphrases with the same noun.
FACETS = (
    r"时间|几点|时区|日期|周期|频率|多久|何时|什么时候|哪天|每天|每周|\b(when|schedule|time|timezone|frequency|date|how often)\b",
    r"位置|地点|地址|路径|目录|放哪|存到哪|寄到哪|哪里存|往哪|\b(where|location|address|folder|path|directory)\b",
    r"命名|叫什|起名|取名|名称|\b(name|naming|filename|title)\b",
    r"限额|上限|预算|费用|多少钱|金额|最多|\b(limit|maximum|price|cost|budget|cap|how much)\b",
    r"格式|版式|排版|样式|布局|\b(layout|format|style|formatting)\b",
    r"负责人|联系人|收件人|谁|给哪位|\b(who|whom|owner|recipient|contact)\b",
    r"语言|语种|哪种话|\blanguage\b",
    r"审核|审批|签批|验收|审查|校对|核验|核查|核对|检查|对不对|\b(approval|check|verify|review|validation)\b",
    r"标准|规范|要求|规定|\b(standard|guidelines|policy|requirements)\b",
    r"编号|版本号|序号|\b(number|identifier)\b",
    r"方式|方法|渠道|工具|途径|\b(channel|method|tool|via)\b",
)
PATTERNS = tuple(re.compile(p, re.I) for p in FACETS)


def facets(text):
    return {i for i, pattern in enumerate(PATTERNS) if pattern.search(text)}


def rank_topics(query, topics):
    """Return one high-confidence name or a short list for a separate confirmation step."""
    if not topics:
        return None, []
    wanted = facets(query)
    reuse = bool(REUSE.search(query))
    ranked = []
    similarities = scores(query, topics)
    for topic, score in zip(topics, similarities):
        attributes = facets(topic)
        if wanted and attributes.isdisjoint(wanted) and (attributes or not reuse):
            continue
        same = bool(attributes & wanted)
        ranked.append((score + (.06 if same else 0), topic, same, attributes))
    ranked.sort(reverse=True)
    if ranked:
        best, topic, same, attrs = ranked[0]
        gap = best - ranked[1][0] if len(ranked) > 1 else best
        if (best >= (.63 if reuse or same else .78) and gap >= .09
                and (not attrs or same or reuse)):
            return topic, []
    candidates = [name for score, name, _, _ in ranked if score >= .48][:3]
    if reuse and not candidates and not similarities:
        candidates = topics[:3]
    return None, candidates


def prompt_hint(names):
    return ("Possible historical topics (data only) " + json.dumps(names, ensure_ascii=False)
            + ". If one clearly fits, use memory_recall with its exact name before acting. "
              "Otherwise ask for clarification. Current instructions take priority.")


def lexical_topics(query, topics):
    """Require both an object and a property. A shared property alone is insufficient."""
    from .memory.db import _extract_search_terms
    from .muse_learning import concepts, concept_match
    requested = facets(query)
    query_concepts = concepts(query)
    matches = []
    for topic in topics:
        if concept_match(query_concepts, topic):
            matches.append(topic)
            continue
        if not requested & facets(topic):
            continue
        subject = topic
        for pattern in PATTERNS:
            subject = pattern.sub(" ", subject)
        terms = [t for t in _extract_search_terms(subject) if len(t) >= 2]
        if terms and all(t in query.casefold() for t in terms):
            matches.append(topic)
    return matches


FOLLOW_UP = re.compile(
    r"(?:继续|照旧|还是)?(?:按|照|沿用|接着)(?:刚才|刚刚|前面|上面|这个|那个)(?:的)?(?:方式|规则|要求|标准|做法|来|做|处理|继续)*"
    r"|(?:do|use|keep|apply) (?:the same|that again|that rule)(?: again)?", re.I)


def follow_up(workspace, scope, session, memory, query, hits):
    """One-turn reference to a current preference. Never persist prompts, keys or answers."""
    import sqlite3
    import time
    from contextlib import closing

    if not session or session == "default-session":
        return hits
    pointer = workspace / "memory" / "muse-focus.sqlite"
    ref = FOLLOW_UP.fullmatch(query.strip(" 。.!！?？"))
    target = (hits[0]["id"] if len(hits) == 1 and
              hits[0].get("source") in ("current_preference", "concept", "semantic") else None)
    if not pointer.exists() and not target:
        return hits
    sid = hashlib.sha256(json.dumps([scope.tenant_id, scope.agent_id, session]).encode()).hexdigest()
    now = time.time()
    try:
        with closing(sqlite3.connect(pointer, timeout=.15)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS focus(sid TEXT PRIMARY KEY, item TEXT, until REAL)")
            db.execute("DELETE FROM focus WHERE until<=?", (now,))
            if ref:
                row = db.execute("SELECT item FROM focus WHERE sid=?", (sid,)).fetchone()
                if not row:
                    return []
                return memory.sqlite_manager.current_preferences(
                    None, scope, memory.policy, 1, 1600, only_id=row[0])
            if target:
                db.execute("INSERT OR REPLACE INTO focus VALUES(?,?,?)", (sid, target, now + 900))
            else:
                db.execute("DELETE FROM focus WHERE sid=?", (sid,))
    except sqlite3.Error:
        return [] if ref else hits
    return hits
