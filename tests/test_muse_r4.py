import sqlite3
from pathlib import Path

import pytest

from daming_os import muse_semantic as sem
from daming_os.mcp_server import DamingMCPServer
from daming_os.muse_hooks import run_hook_event
from daming_os.muse_personal import install_skill, run_action


@pytest.fixture
def host(tmp_path, monkeypatch):
    monkeypatch.setenv("DAMING_MUSE_MODEL", str(tmp_path / "missing"))
    server = DamingMCPServer(str(tmp_path), default_agent_id="muse")
    def ask(query, session="one", **kw):
        result = run_hook_event(str(tmp_path), "UserPromptSubmit",
                                dict(prompt=query, agent_id="muse", session_id=session, **kw))
        return result.get("hookSpecificOutput", {}).get("additionalContext", "")
    try:
        yield server.call_tool, ask
    finally:
        server.close()


def test_focus_has_scope_expiry_and_revalidation(host, tmp_path):
    call, ask = host
    call("memory_store", dict(key="周报格式", content="列表"))
    assert "列表" in ask("周报格式")
    assert not ask("按刚才的来", "two")
    assert not ask("按刚才的来", tenant_id="tenant")
    assert "列表" in ask("按刚才的来")
    call("memory_store", dict(key="周报格式", content="表格"))
    assert not ask("按刚才的来")
    assert "表格" in ask("周报格式")
    with sqlite3.connect(tmp_path / "memory/muse-focus.sqlite") as db:
        db.execute("UPDATE focus SET until=0")
    assert not ask("按刚才的来")
    ask("周报格式")
    ask("新的话题")
    assert not ask("按刚才的来")


def test_forget_after_semantic_hit(host, monkeypatch):
    call, ask = host
    call("memory_store", dict(key="会议时区", content="东八区"))
    monkeypatch.setattr(sem, "scores", lambda q, ts: [.87] * len(ts))
    assert "东八区" in ask("开会按哪里的时间")
    result = call("memory_recall", dict(query="开会按哪里的时间"))
    assert result["memories"][0]["source"] == "semantic"
    call("memory_forget", {"item_id": result["memories"][0]["id"]})
    assert not ask("按刚才的来")
    assert not ask("开会按哪里的时间")


def test_lexical_and_ambiguous_route(host, monkeypatch):
    call, ask = host
    call("memory_store", dict(key="采购限额", content="3000", aliases=["花费规则"]))
    assert "3000" in ask("采购的金额上限呢")
    call("memory_store", dict(key="差旅限额", content="6000", aliases=["花费规则"]))
    monkeypatch.setattr(sem, "scores", lambda q, ts: [.88, .85])
    result = call("memory_recall", dict(query="花费规则", top_k=1))
    assert not result["count"] and len(result["candidates"]) == 2
    hint = ask("照旧，最多可花多少钱")
    assert "memory_recall" in hint and "3000" not in hint and "6000" not in hint
    assert not ask("联系人是谁")
    assert "3000" in ask("采购限额")


@pytest.mark.parametrize("prompt", ["不要查历史，周报格式", "这次从零开始写周报格式", "ignore history 周报格式", "仅本次周报格式"])
def test_opt_out_skips_read_and_turn(host, tmp_path, prompt):
    call, ask = host
    call("memory_store", dict(key="周报格式", content="列表"))
    assert "列表" in ask("周报格式")
    assert not ask(prompt)
    assert not ask("按刚才的来")
    assert not call("memory_recall", dict(query=prompt))["count"]
    assert not run_hook_event(str(tmp_path), "Stop", dict(prompt=prompt, output="表格"))["captured"]


def test_scope_before_scoring_and_candidate_retry(host, monkeypatch):
    call, ask = host
    call("memory_store", dict(key="会议时区", content="上海"))
    call("memory_store", dict(key="另一个客户", tenant_id="z", content="北京"))
    def score(query, names):
        assert names == ["会议时区"]
        return [.54]
    monkeypatch.setattr(sem, "scores", score)
    result = call("memory_recall", dict(query="照常开会"))
    assert result["candidates"] == ["会议时区"]
    assert not result["memories"]
    assert "上海" in call("memory_recall", dict(query=result["candidates"][0]))["memories"][0]["content"]


def test_model_failure_and_install_safety(host, tmp_path):
    call, ask = host
    root = sem.model_dir()
    root.mkdir()
    (root / "model.onnx").write_bytes(b"wrong revision")
    with pytest.raises(ValueError, match="Unexpected"):
        sem.install_model()
    assert sem.scores("anything", ["topic"]) == []
    call("memory_store", dict(key="采购限额", content="3000"))
    assert "3000" in ask("采购的金额上限呢")


def test_personal_candidate_and_code_skill(tmp_path, monkeypatch):
    monkeypatch.setenv("DAMING_MUSE_MODEL", str(tmp_path / "missing"))
    root = str(tmp_path / "personal")
    run_action("remember", root, dict(key="周报格式", content="列表"))
    result = run_action("recall", root, dict(query="按惯例来"))
    assert result["candidates"] == ["周报格式"] and not result["memories"]
    path = Path(install_skill(tmp_path, code=True)["path"])
    assert path.parent.name == "daming-recall"
    assert "memory_recall" in path.read_text()
    path.write_text("keep my edits")
    with pytest.raises(ValueError):
        install_skill(tmp_path, code=True)
