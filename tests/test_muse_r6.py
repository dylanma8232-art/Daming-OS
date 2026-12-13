import pytest

from daming_os.muse_personal import run_action


@pytest.fixture
def act(tmp_path):
    def call(action, **data):
        return run_action(action, str(tmp_path), data)
    return call


PLAN = dict(task_name="青湖排班", aliases=["青湖轮班检查"], steps=["逐日核对班次", "标记空班"],
            verified=True, passed=True, outcome="七日班次均覆盖")


def test_verified_feedback_and_pause(act):
    saved = act("finish", **PLAN)
    assert saved["distilled"]
    hit = act("recall", query="帮忙做青湖轮班检查")
    assert hit["count"] == 0 and hit["total_hits"] == hit["playbook_count"] == 1
    assert "标记空班" in hit["playbooks"][0]["body"]
    assert not act("recall", query="白湖轮班检查")["total_hits"]
    ref = hit["feedback"]
    assert ref["version"] == saved["version"]

    def report(feedback, passed):
        return act("finish", feedback=feedback, verified=True, passed=passed,
                   outcome="班次完整" if passed else "周三空班")

    assert report(ref, True)["recorded"]
    assert not report(ref, True)["recorded"]
    for expected in (1, 2):
        new = act("recall", query=PLAN["task_name"])["feedback"]
        assert report(new, False)["consecutive_failures"] == expected
    assert act("finish", **PLAN)["preserved"]
    assert "feedback" not in act("recall", query=PLAN["task_name"])
    act("learn", **dict(PLAN, steps=["检查日期", "逐日核对"]))
    with pytest.raises(ValueError, match="Stale"):
        report(ref, True)


def test_preference_not_a_procedure(act):
    act("remember", key="青湖排班", content="按日期排序")
    assert "feedback" not in act("recall", query=PLAN["task_name"])
    assert not act("finish", **dict(PLAN, passed=False))["distilled"]
    for change in (dict(verified=False), dict(passed="true"), dict(outcome=" "),
                   dict(steps=["核对", " 核对"]), dict(feedback={})):
        with pytest.raises(ValueError):
            act("finish", **dict(PLAN, **change))
    assert not act("recall", query=PLAN["task_name"])["playbooks"]


def test_no_feedback_for_truncation_or_opt_out(act):
    act("finish", **dict(PLAN, steps=["核对" * 600, "汇总"]))
    hit = act("recall", query=PLAN["task_name"])
    assert hit["playbooks"][0]["truncated"] and "feedback" not in hit
    assert not act("recall", query="不参考历史，青湖排班")["total_hits"]
