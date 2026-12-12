"""Regression checks for optional Muse recall and the local vector backend."""
import json
import sys

import pytest

from daming_os.memory.runtime import estimate_tokens
from daming_os.memory.warm import _upsert_local_fallback, vector_search
from daming_os.muse_hooks import run_hook_event
from daming_os.muse_learning import pack_context
from daming_os.muse_personal import run_action


def test_import_once_and_replace(tmp_path, monkeypatch):
    monkeypatch.setitem(sys.modules, "lancedb", None)
    path = tmp_path / "fallback-vectors.json"
    original = json.dumps([dict(item_id="A", vector=[1, 0]), dict(item_id="B", vector=[6, 8])])
    path.write_text(original)
    def search():
        return [hit["id"] for hit in vector_search("", [1, 0], str(tmp_path))]
    assert search() == ["A", "B"]
    assert _upsert_local_fallback("A", "", [0, 1], str(tmp_path), None)
    assert search() == ["B"]
    assert path.read_text() == original


def test_feedback_across_reopens(tmp_path):
    def act(action, **data):
        return run_action(action, str(tmp_path), data)
    plan = dict(task_name="核对金额", steps=["对账", "核查差异"], verified=True,
                outcome="金额相符", aliases=["账目校验"])
    act("learn", **plan)
    book = act("recall", query="账目校验")["playbooks"][0]
    old = dict(name=book["name"], version=book["version"])
    def feedback(run, passed=False):
        return act("result", **old, passed=passed, run_id=run)
    assert feedback("a")["consecutive_failures"] == 1
    assert not feedback("a")["recorded"]
    assert feedback("b", True)["consecutive_failures"] == 0
    assert not feedback("c")["paused"]
    assert feedback("d")["paused"]
    assert not act("recall", query="核对金额")["playbooks"]
    act("learn", **dict(plan, steps=["按明细对账", "核查差异"]))
    assert act("recall", query="核对金额")["playbooks"][0]["version"] != old["version"]
    with pytest.raises(ValueError, match="Stale"):
        feedback("e")


@pytest.mark.parametrize("prompt,output", [
    ("不要保存这个要求", "以后用邮件"),
    ("检查库存", "收到！"), ("只限这次", "把文件发给客户"),
    ("Do not save", "Use short reports"), ("打印", "打印"),
])
def test_stop_skips(tmp_path, prompt, output):
    assert not run_hook_event(str(tmp_path), "Stop", dict(prompt=prompt, output=output))["captured"]


def test_alias_correction_and_validation(tmp_path):
    def save(value, aliases):
        return run_action("remember", str(tmp_path), dict(key="格式要求", content=value, aliases=aliases))
    with pytest.raises(ValueError):
        save("表格", "公司惯例")
    for value in ("表格", "两段文字"):
        save(value, ["公司惯例"])
    hits = run_action("recall", str(tmp_path), dict(query="按公司惯例"))["memories"]
    assert [hit["content"] for hit in hits] == ["格式要求: 两段文字"]


def test_hook_scope_and_failure_lesson(tmp_path):
    def hook(event, **kwargs):
        return run_hook_event(str(tmp_path), event, dict(agent_id="muse", **kwargs))
    hook("PostToolUseFailure", tenant_id="finance", error="upstream timeout", tool_name="export")
    for prompt in ("upstream timeout", ""):
        assert "hookSpecificOutput" not in hook("SessionStart", prompt=prompt)
    assert "timeout" in hook("UserPromptSubmit", tenant_id="finance", prompt="upstream timeout")[
        "hookSpecificOutput"]["additionalContext"]


def test_injection_budget():
    book = dict(name="playbook-a", version="v1", body="非常长的步骤" * 200)
    text = pack_context([dict(content="重点" * 1000)] * 3, [book])
    assert estimate_tokens(text) <= 256
    assert "get_skill" in text and "非常长" not in text and "重点" in text


def test_opt_in_topic_directory(tmp_path):
    from daming_os.mcp_server import DamingMCPServer
    server = DamingMCPServer(str(tmp_path), default_agent_id="muse-personal")
    try:
        for i in range(10):
            server.call_tool("memory_store", dict(key=f"主题{i}", content="无关内容"))
        server.call_tool("memory_store", dict(key="客户约定", content="不能混用", tenant_id="t"))
        server.call_tool("memory_store", dict(key="项目规则", content="不能混用", agent_id="other"))
    finally:
        server.close()
    def recall(**data):
        return run_action("recall", str(tmp_path), data)
    run_action("remember", str(tmp_path), dict(key="会议时区", content="上海时间"))
    ask = "开会按哪里的时间"
    assert "topics" not in recall(query=ask)
    directory = recall(query=ask, topics_only=True)
    assert directory == {"topics": ["会议时区"] + [f"主题{i}" for i in range(9, 2, -1)]}
    memory = recall(query=directory["topics"][0])["memories"][0]
    assert "上海时间" in memory["content"]
    run_action("forget", str(tmp_path), dict(item_id=memory["id"]))
    assert "会议时区" not in recall(query=ask, topics_only=True)["topics"]
