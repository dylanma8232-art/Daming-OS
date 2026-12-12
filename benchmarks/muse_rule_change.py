"""Matched deterministic workers. New rule treats separate lines of one order as distinct."""
import json
import tempfile
from daming_os.mcp_server import DamingMCPServer
from daming_os import __version__


def run(root, report):
    errors, advice, trace = 0, 0, []
    for n in range(24):
        server = DamingMCPServer(root, default_agent_id="muse")
        call = server.call_tool
        try:
            if n in (0, 16):
                # Human-verified replacements arrive at the same point in both arms.
                key = "单号" if n == 0 else "明细编号"
                call("distill_playbook", dict(task_name="账款汇总", steps=["按"+key+"去重", "合计金额"],
                                              outcome="与总账一致", verified=True))
            book = call("memory_recall", dict(query="账款汇总"))["playbooks"]
            amount = n + 10
            if n < 8:
                rows, expected = [("A", "x", amount), ("A", "x", amount)], amount
            elif n < 16:
                rows, expected = [("A", "x", amount), ("A", "y", 5)], amount + 5
            else:
                rows, expected = [("A", "x", amount), ("A", "y", 5), ("A", "x", amount)], amount + 5
            if book:
                field = 0 if "按单号去重" in book[0]["body"] else 1
                calculated = sum({r[field]: r[2] for r in rows}.values())
                advice += 1
            else:
                calculated = sum(r[2] for r in rows)
            passed = calculated == expected
            if book and report and "version" in book[0]:
                call("playbook_result", dict(name=book[0]["name"], version=book[0]["version"],
                                             run_id=str(n), passed=passed))
            errors += not passed
            trace.append("pass" if passed and book else "fallback" if passed else "fail")
        finally:
            server.close()
    return {"errors": errors, "suggestions": advice, "trace": trace}


with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
    print(json.dumps(dict(version=__version__, without_feedback=run(a, False), feedback=run(b, True)), indent=2))
