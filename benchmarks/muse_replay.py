"""Offline replay. Run once per checkout using PYTHONPATH, never a live user's memory."""
import argparse
from collections import Counter
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
import statistics
import tempfile
import time

import tiktoken

from daming_os.memory.consolidator import MemoryConsolidator
from daming_os.mcp_server import DamingMCPServer
from daming_os.muse_hooks import run_hook_event
from daming_os import __version__


def ms(start):
    return round((time.perf_counter() - start) * 1000, 2)


def stats(samples):
    return {"median": round(statistics.median(samples), 2),
            "p95": sorted(samples)[int(.95 * (len(samples) - 1))]}


def seed(root, native):
    """Same dated contents. R2 fixture avoids quadratic vector JSON rewrites."""
    server = DamingMCPServer(root, default_agent_id="muse")
    memory = server.runtime.adapter.memory
    con = MemoryConsolidator(root=root, embedding_provider=memory.embedding_provider)
    db = sqlite3.connect(con.db_path)
    con._init_schema(db)
    start = time.perf_counter()
    vectors = Path(memory.vector_path) / "fallback-vectors.json"
    vectors.parent.mkdir(parents=True, exist_ok=True)
    if not native:
        stream = vectors.open("w")
        stream.write("[")
    count = 0
    for day in range(180):
        stamp = (datetime(2026, 6, 1, tzinfo=timezone.utc) + timedelta(days=day)).isoformat()
        for j in range(56):
            session = f"d{day}"
            key = "muse_" + session
            agent = "other" if j == 55 else "muse"
            text = f"档案 CASE{count:05d} 验收批次 {day}，复核码 {hashlib.sha256(str(count).encode()).hexdigest()[:10]}"
            meta = dict(agent_id=agent, session_id=session, source="mcp", stored_at=stamp)
            if j == 54:
                meta["expires_at"] = "2020-01-01T00:00:00+00:00"
            if native:
                db.execute("INSERT INTO incoming_memories(session_key,data_json,created_at) VALUES(?,?,?)",
                           (key, json.dumps(dict(content=text, meta=meta)), stamp))
            else:
                uid = hashlib.sha256(f":{agent}:{session}:{key}:{text}".encode()).hexdigest()
                db.execute("INSERT INTO items VALUES(?,?,?,?,?,?,?)",
                           (uid, text[:80], text, .5, "memory", stamp, json.dumps(meta)))
                db.execute("INSERT INTO memory_fts VALUES(?,?)", (uid, text))
                if count:
                    db.execute("INSERT INTO wiki_edges VALUES(?,?,'related_to')", (uid, previous))
                previous = uid
                if count:
                    stream.write(",")
                json.dump(dict(item_id=uid, text=text, vector=memory.embedding_provider.embed(text), **meta), stream)
            count += 1
    db.commit()
    db.close()
    if native:
        assert con.run_nightly_consolidation() == count
    else:
        stream.write("]")
        stream.close()
    server.close()
    return dict(records=count, simulated_days=180, mode="queue" if native else "fixture",
                setup_ms=ms(start), vector_bytes=sum(p.stat().st_size for p in vectors.parent.rglob("*") if p.is_file()))


def stress(root):
    metrics = Counter()
    read_ms, writes = [], []
    for idx in (0, 10, 105, 1013, 2026, 3352, 4371, 5032, 6500, 7832, 9007, 10053, 54, 55, 110, 111):
        start = time.perf_counter()
        result = run_hook_event(root, "UserPromptSubmit", dict(agent_id="muse", prompt=f"CASE{idx:05d}"))
        read_ms.append(ms(start))
        text = result.get("hookSpecificOutput", {}).get("additionalContext", "")
        if idx % 56 in (54, 55):
            metrics["expired_or_foreign_hits"] += bool(text)
        else:
            metrics["valid_queries"] += 1
            metrics["correct"] += hashlib.sha256(str(idx).encode()).hexdigest()[:10] in text
    for i in range(5):
        start = time.perf_counter()
        result = run_hook_event(root, "Stop", dict(agent_id="muse", session_id=str(i),
                                                  prompt=f"保存排程{i}", output=f"结论：排程{i}调整为周一复查"))
        assert result["captured"]
        writes.append(ms(start))
    return {**metrics, "read_ms": stats(read_ms), "write_ms": stats(writes)}


def behavior(root):
    enc = tiktoken.get_encoding("o200k_base")
    def hook(event, **kw):
        return run_hook_event(root, event, dict(agent_id="muse", **kw))
    def call(name, **kw):
        server = DamingMCPServer(root, default_agent_id="muse")
        try:
            return server.call_tool(name, kw)
        finally:
            server.close()
    def ask(query):
        return hook("UserPromptSubmit", prompt=query).get("hookSpecificOutput", {}).get("additionalContext", "")
    noise = [("谢谢", "不客气！"), ("收到", "好的"), ("继续", "已完成"), ("临时测试", "仅本次使用临时布局"),
             ("ok", "OK"), ("今天先这样", "明白了。"), ("不用记", "今天用红色"), ("hi", "hello")]
    captured = [hook("Stop", prompt=q, output=a)["captured"] for q, a in noise]
    useful = [("发布检查", "发布前执行全部回归"), ("预算上限", "每月不可超过3000元"), ("发票归档", "保存PDF原件")]
    saved = [hook("Stop", prompt=q, output=a)["captured"] for q, a in useful]
    topics = [("周报格式", "先结论后风险", ["每周简报版式", "weekly report layout"]),
              ("交付方式", "使用加密压缩包", ["交付渠道", "delivery method"]),
              ("会议纪要", "分责任人列行动项", ["会后记录", "meeting notes"])]
    for key, value, aliases in topics:
        call("memory_store", key=key, content=value, aliases=aliases)
    positive = [(q, value) for key, value, aliases in topics for q in (key, *aliases)] + useful
    negative = ["烤蛋糕", "我想买鞋", "发票税率", "会议室预订", "周报收件人", "交付日期", "预算审批人", "发布海报",
                "分配会议室", "今天天气", "周报在哪", "想调整字体"]
    outputs = [ask(q) for q, _ in positive] + [ask(q) for q in negative]
    correct = [answer in out for (_, answer), out in zip(positive, outputs)]
    false_hits = [q for q, out in zip(negative, outputs[len(positive):]) if out]
    # An executable toy worker follows a recalled instruction, without model inference.
    cases = [(f"报表核算{i}", f"账目校验{i}") for i in range(8)]
    errors = dict(no_memory=0, with_memory=0)
    for i, (name, alias) in enumerate(cases):
        call("distill_playbook", task_name=name, aliases=[alias], verified=True,
             steps=["按单号去重", "合计金额"], outcome="与总账一致")
        rows = [("a", 15+i), ("a", 15+i), ("b", 30)]
        for q in (name, alias):
            context = ask(q)
            for label, instructions in [("no_memory", ""), ("with_memory", context)]:
                total = sum(dict(rows).values()) if "按单号去重" in instructions else sum(v for _, v in rows)
                errors[label] += total != 45+i
    lengthy = "核对签字及合同附件，逐项确认。" * 100
    call("memory_store", key="合同复查", content=lengthy)
    long_tokens = len(enc.encode(ask("合同复查")))
    return dict(noise_retained=sum(captured), noise_total=len(noise), useful_saved=sum(saved),
                correct=sum(correct), positive=len(positive), missed=[q for (q, _), ok in zip(positive, correct) if not ok],
                false_hits=false_hits, negative=len(negative), injected_tokens=sum(len(enc.encode(t)) for t in outputs),
                long_tokens=long_tokens, worker_errors=errors, worker_tasks=len(cases)*2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--native", action="store_true")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        data = {"version": __version__, "behavior": behavior(str(path/"small"))}
        print(data, flush=True)
        data["load"] = seed(str(path/"large"), args.native)
        print(data["load"], flush=True)
        data["stress"] = stress(str(path/"large"))
        Path(args.out).write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
        print(data["stress"])
