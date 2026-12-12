"""Verification suite for Daming-OS v2.0: cross-session recall, CJK search,
ranking math, YAML SKILL.md, zero-dependency MCP server, and Muse Code hooks.
"""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from daming_os.adapter import AgentContext
from daming_os.growth.learning import ExperienceStore, SkillDistiller
from daming_os.mcp_server import DamingMCPServer
from daming_os.memory.core import QueryOptions
from daming_os.memory.embeddings import LocalHashEmbeddingProvider
from daming_os.muse_hooks import generate_mcp_config, run_hook_event
from daming_os.runtime import DamingRuntime


class TestV2MemoryUpgrades(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.runtime = DamingRuntime(self.tmp.name)

    def tearDown(self):
        self.runtime.close()
        self.tmp.cleanup()

    def test_cross_session_recall_with_agent_isolation(self):
        march_ctx = AgentContext(agent_id="lobster-main", session_id="session-march", tenant_id="local")
        dec_ctx = AgentContext(agent_id="lobster-main", session_id="session-december", tenant_id="local")
        other_agent = AgentContext(agent_id="other-agent", session_id="session-december", tenant_id="local")

        self.runtime.adapter.after_turn(
            "记住生产环境数据库迁移前必须先做冷备",
            "已记住：数据库迁移前必须先执行冷备校验。",
            march_ctx,
        )
        self.runtime.adapter.memory.promote_pending_memories()

        # New session for the same agent MUST recall March's memory
        recalled = self.runtime.adapter.before_turn("数据库迁移冷备", dec_ctx)
        self.assertTrue(any("冷备" in r.get("content", "") for r in recalled))

        # A different agent must NOT see lobster-main's memory
        other_recalled = self.runtime.adapter.before_turn("数据库迁移冷备", other_agent)
        self.assertFalse(any("冷备" in r.get("content", "") for r in other_recalled))

    def test_immediate_hot_queue_recall_before_consolidation(self):
        ctx = AgentContext(agent_id="muse-dev", session_id="s-today")
        self.runtime.adapter.after_turn(
            "Muse Code 部署规范",
            "所有 MCP 工具必须保持零第三方依赖。",
            ctx,
        )
        # Do NOT call promote_pending_memories(); query immediately
        recalled = self.runtime.adapter.before_turn("零第三方依赖", ctx)
        self.assertTrue(any("零第三方依赖" in r.get("content", "") for r in recalled))

    def test_cjk_local_hash_embedding_similarity(self):
        provider = LocalHashEmbeddingProvider()
        v1 = provider.embed("帮我检查生产环境数据库冷备回滚方案")
        v2 = provider.embed("数据库冷备回滚方案")
        v3 = provider.embed("今天午饭吃什么水果沙拉")

        def cosine(a, b):
            dot = sum(x * y for x, y in zip(a, b))
            na = sum(x * x for x in a) ** 0.5
            nb = sum(y * y for y in b) ** 0.5
            return dot / (na * nb) if na and nb else 0.0

        self.assertGreater(cosine(v1, v2), cosine(v1, v3))

    def test_ranking_prefers_relevant_long_memory_over_short_noise(self):
        ctx = AgentContext(agent_id="rank-agent", session_id="s1")
        long_relevant = (
            "Release gate checklist for Muse Code deployment: verify AST sandbox, "
            "run pytest regression suite, check OTP approval ledger, backup SQLite WAL, "
            "and confirm zero third-party dependency constraints before tagging."
        )
        self.runtime.adapter.after_turn("release gate checklist", long_relevant, ctx)
        self.runtime.adapter.after_turn("hi", "ok", ctx)
        self.runtime.adapter.memory.promote_pending_memories()

        results = self.runtime.adapter.memory.query(
            "Muse Code release gate checklist SQLite WAL",
            options=QueryOptions(top_k=2),
        )
        self.assertGreaterEqual(len(results), 1)
        self.assertIn("Release gate checklist", results[0].get("content", ""))


class TestV2SkillAndMCPAndMuseHooks(unittest.TestCase):
    def test_distilled_skill_uses_standard_yaml_frontmatter(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            store = ExperienceStore(str(root / "growth.db"))
            eid = store.create(
                pattern="Run pytest before publishing MCP server changes",
                lesson="Avoid broken stdio responses in Muse Code",
                action_item="Execute python3 -m pytest -q",
                confidence=0.92,
                source_events=[],
                status="verified",
            )
            path = SkillDistiller(str(root / "skills")).distill(store.candidates()[0])
            text = path.read_text(encoding="utf-8")
            self.assertTrue(text.startswith("---\n"))
            self.assertIn("name: ", text)
            self.assertIn("description: ", text)
            self.assertIn("schema_version: 1", text)
            self.assertIn(eid, text)

    def test_mcp_server_end_to_end_protocol(self):
        with tempfile.TemporaryDirectory() as tmp:
            server = DamingMCPServer(tmp, default_agent_id="muse-mcp")
            try:
                init_resp = server.handle_request({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
                self.assertEqual(init_resp["result"]["serverInfo"]["name"], "daming-os")

                # Notification returns None
                self.assertIsNone(server.handle_request({"jsonrpc": "2.0", "method": "notifications/initialized"}))

                tools_resp = server.handle_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
                tool_names = {t["name"] for t in tools_resp["result"]["tools"]}
                self.assertTrue({"memory_recall", "memory_store", "memory_graph", "record_growth_signal", "list_skills", "get_skill"}.issubset(tool_names))

                store_resp = server.handle_request({
                    "jsonrpc": "2.0", "id": 3, "method": "tools/call",
                    "params": {"name": "memory_store", "arguments": {"content": "Muse Code 偏好使用深色模式与本地记忆库", "promote_now": True}},
                })
                self.assertFalse(store_resp["result"]["isError"])

                recall_resp = server.handle_request({
                    "jsonrpc": "2.0", "id": 4, "method": "tools/call",
                    "params": {"name": "memory_recall", "arguments": {"query": "深色模式 本地记忆库"}},
                })
                payload = json.loads(recall_resp["result"]["content"][0]["text"])
                self.assertGreaterEqual(payload["count"], 1)
                self.assertIn("深色模式", payload["memories"][0]["content"])

                signal_resp = server.handle_request({
                    "jsonrpc": "2.0", "id": 5, "method": "tools/call",
                    "params": {"name": "record_growth_signal", "arguments": {"signal_type": "discovery", "content": "MCP integration works cleanly"}},
                })
                self.assertFalse(signal_resp["result"]["isError"])

                # Self-correcting memory loop: feedback boost & forget
                item_id = payload["memories"][0]["id"]
                fb_resp = server.handle_request({
                    "jsonrpc": "2.0", "id": 6, "method": "tools/call",
                    "params": {"name": "memory_feedback", "arguments": {"item_id": item_id, "helpful": True}},
                })
                fb_data = json.loads(fb_resp["result"]["content"][0]["text"])
                self.assertTrue(fb_data["updated"])
                self.assertGreater(fb_data["q_value"], 0.5)

                forget_resp = server.handle_request({
                    "jsonrpc": "2.0", "id": 7, "method": "tools/call",
                    "params": {"name": "memory_forget", "arguments": {"item_id": item_id}},
                })
                forget_data = json.loads(forget_resp["result"]["content"][0]["text"])
                self.assertTrue(forget_data["forgotten"])
            finally:
                server.close()

    def test_yaml_skill_passes_deployment_validator_and_verifier(self):
        from daming_os.growth.deployment import SyntaxVerifier, WorkspaceProposalValidator
        with tempfile.TemporaryDirectory() as tmp:
            validator = WorkspaceProposalValidator(tmp)
            verifier = SyntaxVerifier()
            proposal = {
                "id": "evo-yaml-1",
                "payload": {
                    "artifact_type": "skill",
                    "target_file": "skills/auto-generated/evo-yaml-1/SKILL.md",
                    "proposed_code": "---\nname: \"evo-yaml-1\"\ndescription: \"test\"\n---\n\n# Evolved Skill\n\nAlways verify.\n",
                },
            }
            validator.validate(proposal)
            self.assertTrue(verifier.verify(proposal))

    def test_muse_declarative_hooks_and_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            stop_res = run_hook_event(tmp, "Stop", {
                "agent_id": "muse-project",
                "session_id": "s-1",
                "prompt": "配置上线检查项",
                "last_assistant_message": "上线前必须跑通全部单元测试与静态安检。",
            })
            self.assertTrue(stop_res["ok"])
            self.assertTrue(stop_res["captured"])

            recall = run_hook_event(tmp, "UserPromptSubmit", {
                "agent_id": "muse-project", "session_id": "s-2", "prompt": "上线检查项",
            })
            self.assertIn("单元测试", recall["hookSpecificOutput"]["additionalContext"])
            self.assertEqual(run_hook_event(tmp, "UserPromptSubmit", {"prompt": "/help"})["recalled"], 0)
            start_res = run_hook_event(tmp, "SessionStart", {
                "agent_id": "muse-project",
                "session_id": "s-2",
                "prompt": "上线检查项",
            })
            self.assertTrue(start_res["ok"])
            self.assertIn("hookSpecificOutput", start_res)
            self.assertIn("单元测试", start_res["hookSpecificOutput"]["additionalContext"])

            tool_res = run_hook_event(tmp, "PostToolUse", {
                "agent_id": "muse-project",
                "session_id": "s-2",
                "tool_name": "shell",
                "tool_response": {"exit_code": 1, "stderr": "ModuleNotFoundError: foo"},
            })
            self.assertTrue(tool_res["signal_recorded"])
            self.assertTrue(tool_res["mistake_remembered"])

            # A second similar failure across separate CLI invocations triggers self-evolution
            tool_res_2 = run_hook_event(tmp, "PostToolUse", {
                "agent_id": "muse-project",
                "session_id": "s-3",
                "tool_name": "shell",
                "tool_response": {"exit_code": 1, "stderr": "ModuleNotFoundError: foo missing in venv"},
            })
            self.assertGreaterEqual(tool_res_2["evolved_experiences"], 1)

            # New session automatically remembers the past mistake
            next_start = run_hook_event(tmp, "SessionStart", {
                "agent_id": "muse-project",
                "session_id": "s-4",
                "prompt": "ModuleNotFoundError foo",
            })
            self.assertIn("Past Mistake", next_start["hookSpecificOutput"]["additionalContext"])

            cfg = generate_mcp_config("muse", tmp)
            self.assertEqual(cfg["target"], "muse")
            self.assertIn("daming-os", cfg["snippet"]["mcp_servers"])
            self.assertIn("SessionStart", cfg["snippet"]["hooks"])

        # Validate repository-level Muse plugin manifest & hooks template
        repo_root = Path(__file__).resolve().parent.parent
        plugin_manifest = json.loads((repo_root / ".muse-plugin" / "plugin.json").read_text(encoding="utf-8"))
        hooks_template = json.loads((repo_root / ".muse" / "hooks.json").read_text(encoding="utf-8"))
        self.assertEqual(plugin_manifest["name"], "daming-os")
        caps = plugin_manifest["capabilities"]
        self.assertEqual(caps["mcpServers"][0]["id"], "daming-os")
        self.assertEqual({h["event"] for h in caps["hooks"]}, set(hooks_template["hooks"]))
        self.assertIn("SessionStart", hooks_template["hooks"])

    def test_memory_supersede_replaces_outdated_preference(self):
        with tempfile.TemporaryDirectory() as tmp:
            runtime = DamingRuntime(tmp)
            try:
                ctx = AgentContext(agent_id="muse-bot", session_id="s-march")
                runtime.adapter.after_turn("记住部署方案", "部署方案优先采用方案Alpha进行发布", ctx)
                runtime.adapter.memory.promote_pending_memories()

                ctx2 = AgentContext(agent_id="muse-bot", session_id="s-dec")
                runtime.adapter.after_turn("更新部署方案", "部署方案以后全用方案Beta进行发布，不再用方案Alpha", ctx2)
                runtime.adapter.memory.promote_pending_memories()

                recalled = runtime.adapter.before_turn("部署方案发布", ctx2)
                contents = [r.get("content", "") for r in recalled]
                self.assertTrue(any("方案Beta" in c for c in contents))
                self.assertFalse(any("优先采用方案Alpha" in c for c in contents))
            finally:
                runtime.close()

    def test_success_playbook_and_skill_auto_pruning(self):
        with tempfile.TemporaryDirectory() as tmp:
            runtime = DamingRuntime(tmp)
            try:
                path = runtime.playbooks.distill(
                    "Release Checklist",
                    ["Run pytest suite", "Tag version", "Push to GitHub"],
                    outcome="Clean release published",
                    key_decisions=["Verify zero third-party deps"],
                )
                self.assertTrue(path.exists())
                text = path.read_text(encoding="utf-8")
                self.assertIn("kind: success-playbook", text)
                self.assertIn("1. Run pytest suite", text)

                # Simulate 3 failures on an auto-generated skill -> pruner archives it
                bad_skill = path.parent.name
                for _ in range(3):
                    runtime.skill_usage.record(bad_skill, "failed")
                pruned = runtime.skill_pruner.prune(min_outcomes=3, min_success_rate=0.4)
                self.assertEqual(len(pruned["archived"]), 1)
                self.assertEqual(pruned["archived"][0]["skill"], bad_skill)
                self.assertTrue((Path(tmp) / "skills" / "archived" / bad_skill / "SKILL.md").exists())
            finally:
                runtime.close()

    def test_code_knowledge_graph_and_self_updater(self):
        from daming_os.growth.advanced import DynamicKnowledgeGraph
        from daming_os.updater import apply_update, check_for_update, is_newer_version

        self.assertTrue(is_newer_version("v2.2.0", "2.1.0"))
        self.assertFalse(is_newer_version("2.1.0", "2.1.0"))

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "pkg").mkdir()
            (root / "pkg" / "a.py").write_text("import json\nfrom . import b\n", encoding="utf-8")
            (root / "pkg" / "b.py").write_text("x = 1\n", encoding="utf-8")
            runtime = DamingRuntime(tmp)
            try:
                stats = DynamicKnowledgeGraph(str(root / "wiki" / "main"), runtime.graph, code_directory=tmp).rebuild()
                self.assertGreaterEqual(stats["code_nodes"], 2)
                self.assertGreaterEqual(stats["code_edges"], 2)
                neighbors = {n["id"] for n in runtime.graph.neighbors("pkg.a")}
                self.assertIn("json", neighbors)
            finally:
                runtime.close()

            def fake_fetcher(url, timeout):
                return {"tag_name": "v2.5.0", "html_url": "https://github.com/dylanma8232-art/Daming-OS/releases/tag/v2.5.0"}

            cache_file = str(root / ".daming-os" / "update-check.json")
            chk = check_for_update("2.1.0", cache_path=cache_file, fetcher=fake_fetcher)
            self.assertTrue(chk["ok"])
            self.assertTrue(chk["update_available"])
            self.assertEqual(chk["latest_version"], "2.5.0")

            # Second check hits local 24h cache without network
            chk_cached = check_for_update("2.1.0", cache_path=cache_file)
            self.assertTrue(chk_cached["cached"])

            class _Proc:
                returncode = 0
                stdout = "Successfully installed daming-os-2.5.0"
                stderr = ""

            called_cmds = []
            upd = apply_update(
                "2.1.0",
                cache_path=cache_file,
                fetcher=fake_fetcher,
                runner=lambda cmd, **kw: (called_cmds.append(cmd), _Proc())[1],
            )
            self.assertTrue(upd["updated"])
            self.assertIn("pip", called_cmds[0])


if __name__ == "__main__":
    unittest.main()
