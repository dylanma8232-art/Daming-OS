"""Run a synthetic packing regression using a fresh installed CLI per action."""
import json
import subprocess
import sys
import tempfile


def run():
    with tempfile.TemporaryDirectory() as root:
        def invoke(action, **args):
            cmd = [sys.executable, "-m", "daming_os.cli", "muse", action, "--dir", root]
            return json.loads(subprocess.check_output(cmd, input=json.dumps(args), text=True, timeout=30))

        def recall():
            return invoke("recall", query="灯塔S6打包")

        old = invoke("finish", task_name="灯塔S6打包", steps=["按每箱六件整除", "核对装箱数"],
                     outcome="12件两箱", verified=True, passed=True)
        failure = invoke("finish", feedback=recall()["feedback"], verified=True, passed=False,
                         outcome="13件只分了2箱", failure=dict(actual=str(13 // 6), expected="3", cause="整除丢掉余件"))
        ticket = failure["repair_id"]
        assert recall()["playbook_count"] == 0
        for fixed in (False, True):
            def boxes(n):
                return (n + 5) // 6 if fixed else n // 6 + 1

            draft = invoke("repair", repair_id=ticket,
                           steps=["每六件一箱", "不满六件另开箱" if fixed else "每次多开一箱"],
                           criterion="容纳所有物品且无空箱", control_expected="2")
            assert not draft["active"]
            result = invoke("verify", repair_id=ticket, candidate=draft["candidate"],
                            replay_actual=str(boxes(13)), control_actual=str(boxes(12)))
            assert result["promoted"] == fixed
            assert recall()["playbook_count"] == int(fixed)

        latest = recall()
        assert latest["feedback"]["version"] != old["version"]
        assert "不满六件" in latest["playbooks"][0]["body"]
        assert boxes(25) == 5
        feedback = invoke("finish", feedback=latest["feedback"], verified=True,
                          passed=True, outcome="25件五箱，无空箱")
        assert feedback["recorded"]
        return dict(bad_candidate_rejected=True, corrected_promoted=True, new_run_boxes=boxes(25),
                    feedback_recorded=feedback["recorded"])


if __name__ == "__main__":
    print(json.dumps(run()))
