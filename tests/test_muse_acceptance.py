"""Exercise the plugin across independent CLI processes without a Muse login."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class MuseAcceptance(unittest.TestCase):
    def test_cross_process_recall(self):
        root = Path(__file__).resolve().parents[1]
        manifest = json.loads((root / ".muse-plugin/plugin.json").read_text())
        commands = {h["event"]: h["command"] for h in manifest["capabilities"]["hooks"]}

        def run(directory, event, session, **data):
            args = commands[event][1:]
            args[args.index("./.daming")] = directory
            result = subprocess.check_output(
                [sys.executable, "-m", "daming_os.cli", *args], cwd=root,
                input=json.dumps(dict(data, session_id=session)), text=True, timeout=10)
            return json.loads(result)

        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            run(a, "Stop", "first", prompt="上线检查项", last_assistant_message="上线前必须执行验收测试")
            recall = run(a, "UserPromptSubmit", "second", prompt="上线检查项有哪些")
            self.assertIn("验收测试", recall["hookSpecificOutput"]["additionalContext"])
            for folder, query in [(a, "蛋糕烘焙配方"), (b, "上线检查项")]:
                self.assertEqual(run(folder, "UserPromptSubmit", "third", prompt=query)["recalled"], 0)
            for event, error in [("PostToolUse", "ModuleNotFoundError"), ("PostToolUseFailure", "BuildTimeout")]:
                run(a, event, "fourth", tool_name="shell", tool_response={"exit_code": 1, "stderr": error})
                lesson = run(a, "UserPromptSubmit", "fifth", prompt=error)
                self.assertIn(error, lesson["hookSpecificOutput"]["additionalContext"])


class SimulatedHost(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name).resolve()
        self.project = self.home / "甲 组" / "同名"
        self.other = self.home / "乙 组" / "同名"
        for directory in (self.project, self.other):
            directory.mkdir(parents=True)
        self.env = {"HOME": str(self.home), "PYTHONPATH": str(Path(__file__).resolve().parents[1]),
                    "MUSE_SESSION_ID": "simulated-session", "PYTHONUTF8": "1"}
        self.cli = [sys.executable, "-m", "daming_os.cli"]

    def invoke(self, command, stdin="", cwd=None, ok=True):
        result = subprocess.run(command, input=stdin, text=True, capture_output=True,
                                cwd=cwd or self.project, env=self.env, timeout=15)
        self.assertEqual(result.returncode == 0, ok, result.stderr + result.stdout[:200])
        return result.stdout

    def personal(self, action, ok=True, **payload):
        if action != "install-skill" and not (self.home / ".daming/muse-personal").exists():
            self.personal("install-skill")
        return json.loads(self.invoke(self.cli + ["muse", action], json.dumps(payload), ok=ok))

    def test_skill_install_no_host_memory_edits(self):
        native = self.home / "workspace" / "MEMORY.md"
        native.parent.mkdir()
        native.write_text("保留原生偏好")
        result = self.personal("install-skill")
        skill = self.home / "workspace/skills/daming-memory/SKILL.md"
        self.assertEqual(Path(result["path"]), skill)
        doctor = json.loads(self.invoke(self.cli + ["doctor", "--dir", result["workspace"]]))
        self.assertTrue(doctor["ok"])
        self.assertFalse(self.personal("install-skill")["created"])
        skill.write_text("local edits")
        self.personal("install-skill", ok=False)
        self.assertEqual(skill.read_text(), "local edits")
        self.assertEqual(native.read_text(), "保留原生偏好")

    def test_correction_reversion_and_forget(self):
        for value in ["表格", "分点", "表格"]:
            self.assertTrue(self.personal("remember", key="周报格式", content=value)["stored"])
            recall = self.personal("recall", query="周报格式")
            self.assertEqual([m["content"] for m in recall["memories"]], ["周报格式: " + value])
        self.assertTrue(self.personal("forget", item_id=recall["memories"][0]["id"])["forgotten"])
        self.assertEqual(self.personal("recall", query="周报格式")["count"], 0)

    def test_no_playbook_without_evidence_and_reuse(self):
        data = dict(task_name="周报核对", steps=["按编号去重", "核实总账"])
        self.personal("learn", verified=True, ok=False, **data)
        self.personal("learn", verified=False, outcome="核对失败", ok=False, **data)
        self.assertFalse(self.personal("recall", query="周报核对")["playbooks"])
        self.personal("learn", verified=True, outcome="差额为零", **data)
        book = self.personal("recall", query="再做一次周报核对")["playbooks"][0]
        self.assertIn("按编号去重", book["body"])
        self.assertIn("差额为零", book["body"])
        self.assertFalse(self.personal("recall", query="如何烤蛋糕")["playbooks"])

    def test_many_revisions_and_same_session_reversion(self):
        from daming_os.mcp_server import DamingMCPServer
        server = DamingMCPServer(str(self.project / ".daming"), default_agent_id="muse")
        self.addCleanup(server.close)
        for i in range(55):
            server.call_tool("memory_store", {"key": "周报格式", "content": str(i)})
        for expected in ["54", "0"]:
            if expected == "0":
                server.call_tool("memory_store", {"key": "周报格式", "content": expected})
            hits = server.call_tool("memory_recall", {"query": "周报格式"})["memories"]
            self.assertEqual([hit["content"] for hit in hits], ["周报格式: " + expected])

    def test_settings_stdio_hooks_and_project_boundary(self):
        import shlex
        config = json.loads(self.invoke(self.cli + ["mcp-config", "--target", "muse"]))["snippet"]
        server = config["mcp_servers"]["daming-os"]
        self.assertEqual(server["mode"], "optional")
        command = [server["command"], *server["args"]]
        def hook(event, cwd=None, **data):
            cmd = config["hooks"][event][0]["hooks"][0]["command"]
            return json.loads(self.invoke(shlex.split(cmd), json.dumps(data), cwd))

        def rpc(method, **params):
            return json.dumps(dict(jsonrpc="2.0", id=1, method=method, params=params)) + "\n"

        init = rpc("initialize", protocolVersion="2024-11-05")
        store = rpc("tools/call", name="memory_store", arguments={"key": "交付格式", "content": "PDF"})
        recall = rpc("tools/call", name="memory_recall",
                     arguments={"query": "交付格式", "session_id": "simulated-session"})
        replies = [json.loads(row)["result"] for row in self.invoke(command, init + store + recall).splitlines()]
        self.assertIn("tools", replies[0]["capabilities"])
        self.assertIn("PDF", replies[2]["content"][0]["text"])
        for event in ("SessionStart", "UserPromptSubmit"):
            result = hook(event, prompt="交付格式", session_id="another")
            context = result["hookSpecificOutput"]["additionalContext"]
            self.assertIn("PDF", context)
            self.assertLessEqual(len(context), 2400)
        self.assertFalse(hook("Stop", prompt="不应写入")["captured"])
        self.assertIn("skipped", hook("UserPromptSubmit", cwd=self.other, prompt="交付格式"))
        self.invoke(command, init, cwd=self.other, ok=False)
        self.assertFalse((self.other / ".daming").exists())

    def test_failure_redaction_and_no_automatic_success(self):
        from daming_os.muse_hooks import run_hook_event
        root = self.project / ".daming"
        marker = "ghp_" + "X" * 30
        run_hook_event(str(root), "PostToolUseFailure", {
            "tool_name": "shell", "error": "InvoiceMismatch " + marker})
        log = (root / "memory/event_logs.jsonl").read_text()
        self.assertIn("InvoiceMismatch", log)
        self.assertNotIn(marker, log)
        self.assertFalse(list(root.rglob("playbook-*/SKILL.md")))
        self.assertNotIn(marker, json.dumps(run_hook_event(str(root), "SessionStart")))

    def test_hook_storage_unavailable(self):
        broken = self.project / "unavailable"
        broken.write_text("not a directory")
        response = json.loads(self.invoke(self.cli + ["hook", "SessionStart", "--dir", str(broken)], "{}"))
        self.assertTrue(response["continue"])
        self.assertIn("systemMessage", response)

    def test_current_preference_wins_over_turn_history(self):
        from daming_os.muse_hooks import run_hook_event
        from daming_os.mcp_server import DamingMCPServer
        root = str(self.project / ".daming")
        run_hook_event(root, "Stop", {"prompt": "周报格式", "output": "长文", "agent_id": "muse"})
        server = DamingMCPServer(root, default_agent_id="muse")
        try:
            server.call_tool("memory_store", {"key": "周报格式", "content": "只要三条"})
        finally:
            server.close()
        self.assertFalse(run_hook_event(root, "Stop", {
            "agent_id": "muse", "prompt": "周报格式", "output": "好，改成三条"})["captured"])
        result = run_hook_event(root, "UserPromptSubmit", {"agent_id": "muse", "prompt": "我的周报格式"})
        text = result["hookSpecificOutput"]["additionalContext"]
        self.assertIn("只要三条", text)
        self.assertNotIn("长文", text)

    def test_duplicate_failure_does_not_count_as_repeated_mistake(self):
        from daming_os.muse_hooks import run_hook_event
        root = str(self.project / ".daming")
        event = dict(session_id="S", tool_use_id="call-1", tool_name="shell", error="InventoryMismatch")
        self.assertTrue(run_hook_event(root, "PostToolUse", event)["signal_recorded"])
        self.assertTrue(run_hook_event(root, "PostToolUseFailure", event)["duplicate"])
        event["tool_use_id"] = "call-2"
        repeated = run_hook_event(root, "PostToolUseFailure", event)
        self.assertGreaterEqual(repeated["evolved_experiences"], 1)

    def test_forget_during_vector_outage(self):
        from unittest.mock import patch
        from daming_os.mcp_server import DamingMCPServer
        server = DamingMCPServer(str(self.project / ".daming"), default_agent_id="muse")
        self.addCleanup(server.close)
        with patch("daming_os.memory.consolidator.upsert_memory", return_value=False):
            server.call_tool("memory_store", {"key": "发票样式", "content": "电子版"})
        result = server.call_tool("memory_recall", {"query": "发票样式"})
        server.call_tool("memory_forget", {"item_id": result["memories"][0]["id"]})
        server.runtime.adapter.memory.promote_pending_memories()
        self.assertEqual(server.call_tool("memory_recall", {"query": "发票样式"})["count"], 0)

    def test_startup_and_rephrasing_do_not_restore_stale_preferences(self):
        from daming_os.muse_hooks import run_hook_event
        from daming_os.mcp_server import DamingMCPServer
        root = str(self.project / ".daming")
        run_hook_event(root, "Stop", {"agent_id": "muse", "prompt": "周报格式", "output": "长文"})
        server = DamingMCPServer(root, default_agent_id="muse")
        try:
            server.call_tool("memory_store", {"key": "周报格式", "content": "三点摘要"})
        finally:
            server.close()
        for event, query in [("SessionStart", ""), ("UserPromptSubmit", "周报的格式是什么")]:
            result = run_hook_event(root, event, {"agent_id": "muse", "prompt": query})
            context = result["hookSpecificOutput"]["additionalContext"]
            self.assertIn("三点摘要", context)
            self.assertNotIn("长文", context)

    def test_reordered_task_and_negative_controls(self):
        self.personal("learn", task_name="周报核对", steps=["去重", "核对总账"],
                      verified=True, outcome="差额为零")
        self.assertTrue(self.personal("recall", query="帮我核对一下这周的周报")["playbooks"])
        for query in ("写一份周报", "月底核对工资", "周报格式是什么"):
            self.assertFalse(self.personal("recall", query=query)["playbooks"])

    def test_english_word_boundaries(self):
        self.personal("learn", task_name="art", steps=["草图", "上色"], verified=True, outcome="完成")
        self.assertFalse(self.personal("recall", query="start the report")["playbooks"])

    def test_forget_never_reactivates_previous_stop_transcript(self):
        from daming_os.muse_hooks import run_hook_event
        from daming_os.mcp_server import DamingMCPServer
        root = str(self.project / ".daming")
        for agent, topic, value in [("muse", "周报的格式", "长文"), ("muse", "发票样式", "纸质"),
                                    ("other", "周报格式", "表格")]:
            run_hook_event(root, "Stop", dict(agent_id=agent, prompt=topic, output=value))
        server = DamingMCPServer(root, default_agent_id="muse")
        self.addCleanup(server.close)
        server.call_tool("memory_store", {"key": "周报格式", "content": "三点摘要"})
        item = server.call_tool("memory_recall", {"query": "周报格式"})["memories"][0]
        self.assertTrue(server.call_tool("memory_forget", {"item_id": item["id"]})["forgotten"])
        self.assertEqual(server.call_tool("memory_recall", {"query": "周报格式"})["count"], 0)
        self.assertEqual(server.call_tool("memory_recall", {"query": "发票样式"})["count"], 1)
        other = server.call_tool("memory_recall", {"query": "周报格式", "agent_id": "other"})
        self.assertIn("表格", other["memories"][0]["content"])
