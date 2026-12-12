"""180 logical days of writes and reopens. No wall-clock or scheduler simulation."""
import json
from pathlib import Path
import tempfile
from daming_os.mcp_server import DamingMCPServer
from daming_os.muse_hooks import run_hook_event


def replay(root):
    checks = corrections = pauses = recovered = feedback = failures = 0
    checkpoints = []
    for day in range(180):
        sid = f"day-{day}"
        server = DamingMCPServer(root, default_agent_id="muse")
        call = server.call_tool
        try:
            if day % 10 == 0:
                value = f"revision-{day:03d}"
                call("memory_store", dict(key="核验要求", content=value, session_id=sid, aliases=["质检约定"]))
                corrections += 1
            if day % 30 in (0, 16):
                call("distill_playbook", dict(task_name="库存核对", steps=["按批号去重", "汇总库存"],
                                              verified=True, outcome=f"验收通过 {day}"))
            call("memory_store", dict(content=f"收货单 INV{day:04d} 实收 {day+100} 份", session_id=sid))
            books = call("memory_recall", dict(query="库存核对"))["playbooks"]
            if day % 30 == 15:
                assert not books
                pauses += 1
            else:
                assert books
                if day % 30 == 16:
                    recovered += 1
                book = books[0]
                passed = day % 30 not in (13, 14)
                args = {"name": book["name"], "version": book["version"], "passed": passed, "run_id": sid}
                assert call("playbook_result", args)["recorded"]
                assert not call("playbook_result", args)["recorded"]
                failures += int(not passed)
                feedback += 1
        finally:
            server.close()
        def ask(query):
            return run_hook_event(root, "UserPromptSubmit", dict(prompt=query, agent_id="muse",
                session_id=f"new-{day}")).get("hookSpecificOutput", {}).get("additionalContext", "")
        text = ask("质检约定")
        assert value in text and text.count("revision-") == 1, (day, text)
        old = day // 3
        assert f"实收 {old+100} 份" in ask(f"INV{old:04d}")
        assert not ask("制作生日贺卡")
        checks += 3
        if day % 30 == 29:
            checkpoints.append({"day": day+1, "bytes": sum(f.stat().st_size for f in Path(root).rglob("*") if f.is_file())})
    return dict(days=180, checks=checks, preference_writes=corrections, feedback=feedback,
                duplicate_reports_ignored=feedback, scripted_failures=failures, pauses=pauses,
                reverified=recovered, checkpoints=checkpoints)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        print(json.dumps(replay(tmp), indent=2))
