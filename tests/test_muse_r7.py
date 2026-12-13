from pathlib import Path
import sqlite3
import pytest

from daming_os.muse_personal import run_action
from daming_os.mcp_server import DamingMCPServer


PLAN = dict(task_name="岩蓝D7计时", steps=["结束分钟减开始分钟", "汇总时长"],
            aliases=["岩蓝D7时长"], verified=True, passed=True, outcome="普通时段通过")
FAIL = dict(cause="漏掉跨午夜进位", expected="45", actual="-1395")
FIX = dict(steps=["结束早于开始时补一天", "相减并汇总分钟"], control_expected="30",
           criterion="跨午夜与当日时长均匹配")


@pytest.fixture
def flow(tmp_path):
    def act(action, **data):
        return run_action(action, str(tmp_path), data)
    saved = act("finish", **PLAN)
    ref = act("recall", query=PLAN["task_name"])["feedback"]
    return act, saved, ref


def fail(act, ref):
    return act("finish", feedback=ref, verified=True, passed=False,
               outcome="时长为负值", failure=FAIL)["repair_id"]


def test_replay_control_then_use(flow, tmp_path):
    act, saved, ref = flow
    old = Path(saved["path"]).read_text()
    ticket = fail(act, ref)
    assert fail(act, ref) == ticket
    blocked = act("recall", query=PLAN["task_name"])
    assert not blocked["playbooks"] and blocked["pending_repair"]["failure"] == FAIL
    assert not act("recall", query="岩蓝D7时长")["playbooks"]
    assert "pending_repair" not in act("recall", query="忽略历史 岩蓝D7计时")
    with pytest.raises(ValueError, match="Quarantined"):
        act("learn", **PLAN)
    server = DamingMCPServer(str(tmp_path))
    try:
        assert not server.call_tool("get_skill", dict(name=ref["name"]))["found"]
    finally:
        server.close()
    draft = act("repair", repair_id=ticket, **FIX)
    assert not draft["active"]
    def verify(candidate, replay, control):
        return act("verify", repair_id=ticket, candidate=candidate,
                   replay_actual=str(replay), control_actual=str(control))
    # A blanket +1440 fixes 23:40 -> 00:25 but breaks a same-day control.
    assert not verify(draft["candidate"], 25-1420+1440, 630-600+1440)["promoted"]
    assert Path(saved["path"]).read_text() == old
    with pytest.raises(ValueError):
        verify(draft["candidate"], 45, 30)
    assert not act("recall", query=PLAN["task_name"])["playbooks"]
    new = act("repair", repair_id=ticket, **FIX)
    def minutes(a, b):
        return (b-a) % 1440
    result = verify(new["candidate"], minutes(1420, 25), minutes(600, 630))
    assert result["promoted"] and result["version"] != ref["version"]
    with pytest.raises(ValueError):
        fail(act, ref)
    with pytest.raises(ValueError):
        verify(new["candidate"], 45, 30)
    hit = act("recall", query="岩蓝D7时长")
    assert "补一天" in hit["playbooks"][0]["body"]
    assert hit["feedback"]["version"] == result["version"]
    assert act("finish", feedback=hit["feedback"], verified=True, passed=True,
               outcome="次日时长已复核")["recorded"]
    with sqlite3.connect(tmp_path / "memory/playbooks.sqlite") as db:
        assert db.execute("SELECT previous FROM repairs").fetchone()[0] == old
        assert db.execute("SELECT sum(passed),count(*) FROM checks").fetchone() == (1, 2)


def test_candidate_isolation(flow):
    act, _, ref = flow
    ticket = fail(act, ref)
    for change in (dict(steps=PLAN["steps"]), dict(control_expected="45"),
                   dict(steps=["a", "a"]), dict(steps=["X\n---", "Y"])):
        with pytest.raises(ValueError):
            act("repair", repair_id=ticket, **dict(FIX, **change))
    a = act("repair", repair_id=ticket, **FIX)
    b = act("repair", repair_id=ticket, **FIX)
    with pytest.raises(ValueError):
        act("verify", repair_id=ticket, candidate=a["candidate"], replay_actual="45", control_actual="30")
    assert not act("verify", repair_id=ticket, candidate=b["candidate"],
                   replay_actual="44", control_actual="30")["promoted"]


def test_temporary_failure_and_duplicate_success(flow):
    act, _, ref = flow
    assert not act("finish", feedback=ref, verified=True, passed=False, outcome="暂时断网")["paused"]
    other = act("recall", query=PLAN["task_name"])["feedback"]
    act("finish", feedback=other, verified=True, passed=True, outcome="已恢复")
    assert not act("finish", feedback=other, verified=True, passed=False,
                   outcome="重复上报", failure=FAIL)["recorded"]
    assert act("recall", query=PLAN["task_name"])["playbook_count"] == 1


def test_reject_changed_file(flow):
    act, saved, ref = flow
    ticket = fail(act, ref)
    draft = act("repair", repair_id=ticket, **FIX)
    path = Path(saved["path"])
    path.write_text("manual edit")
    with pytest.raises(ValueError):
        act("verify", repair_id=ticket, candidate=draft["candidate"], replay_actual="45", control_actual="30")
    assert path.read_text() == "manual edit"


def test_malformed_or_sensitive_evidence(flow):
    act, _, ref = flow
    for change in [dict(actual="45"), dict(cause=" "), dict(cause="password=example"),
                   dict(expected=""), dict(actual=0)]:
        with pytest.raises(ValueError):
            act("finish", feedback=ref, verified=True, passed=False,
                outcome="check", failure=dict(FAIL, **change))
    assert act("recall", query=PLAN["task_name"])["playbooks"]


def test_two_repairs_do_not_reuse_versions(flow):
    act, saved, ref = flow
    versions = {saved["version"]}
    for steps in [FIX["steps"], ["先归一化时区", "跨日进位后汇总"], FIX["steps"]]:
        ticket = fail(act, ref)
        draft = act("repair", repair_id=ticket, **dict(FIX, steps=steps))
        result = act("verify", repair_id=ticket, candidate=draft["candidate"],
                     replay_actual="45", control_actual="30")
        assert result["version"] not in versions
        versions.add(result["version"])
        ref = act("recall", query=PLAN["task_name"])["feedback"]
