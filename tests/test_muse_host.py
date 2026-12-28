import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from daming_os.muse_personal import install_skill, run_action


def cli(home, *args, ok=True, **payload):
    result = subprocess.run([sys.executable, "-m", "daming_os.cli", *args],
                            input=json.dumps(payload), text=True, capture_output=True,
                            env={**os.environ, "HOME": str(home), "PATH": "/nonexistent"})
    assert (result.returncode == 0) == ok, result.stderr + result.stdout
    return json.loads(result.stdout) if ok else result.stderr + result.stdout


def test_explicit_trigger_and_feedback(tmp_path):
    for code in (True, False):
        text = Path(install_skill(tmp_path, code=code)["path"]).read_text()
        assert "静默" not in text and "silently" not in text.lower()
        assert "仅" in text.splitlines()[2]
        assert ("explicit confirmation" in text and "success and failure" in text
                if code else all(x in text for x in ("原生记忆是正本", "成功和失败", "明确确认", "立即隔离")))


def test_install_and_profile_switch(tmp_path):
    home = tmp_path / "first home"
    other = tmp_path / "second"
    installed = cli(home, "muse", "install-skill")
    root = Path(installed["workspace"])
    assert installed["doctor"]["ok"] and not installed["on_path"]
    ops = installed["doctor"]["operations"]
    assert "No recorded" in ops["usage_notice"]
    assert set(ops["maintenance_never_run"]) == {"daily-maintenance", "weekly-governance"}
    assert "--dir" in cli(other, "muse", "recall", query="南园月结", ok=False)
    assert not (other / ".daming").exists()
    saved = cli(home, "muse", "remember", key="南园月结", content="复核")
    assert saved["verified"]
    script = Path(installed["path"]).read_text().split("```sh\n")[1].split("```")[0]
    reply = subprocess.check_output(["/bin/sh", "-c", script], text=True,
                                    env={**os.environ, "HOME": str(other), "PATH": "/nonexistent"})
    assert json.loads(reply)["count"] == 1
    assert cli(home, "--read-only", "muse", "recall", query="南园月结")["count"] == 1
    cli(home, "muse", "finish", verified=True, passed=False, outcome="failed")
    ops = cli(home, "doctor", "--dir", str(root))["operations"]
    assert ops["cli_calls_7d"] == {"recall": 1, "finish": 1}
    assert ops["total_bytes"] > 0 and "memory/memory_meta.db" in ops["bytes"]
    assert not list(root.rglob("vectors.sqlite"))


@pytest.mark.parametrize("args", [("muse", "install-model"), ("muse", "--dir", "/tmp", "warm"),
                                  ("update", "--force")])
def test_confirmation(tmp_path, args):
    assert "--confirm" in cli(tmp_path, *args, ok=False)


@pytest.mark.parametrize("args", [("muse", "remember"), ("muse", "finish"), ("muse", "install-skill"),
                                  ("muse", "install-model", "--confirm"), ("update", "--confirm")])
def test_readonly(tmp_path, monkeypatch, args):
    monkeypatch.setenv("DAMING_READ_ONLY", "1")
    assert "read-only" in cli(tmp_path, *args, ok=False)
    assert not list(tmp_path.iterdir())


def test_roundtrip_limit_aliases_and_cleanup(tmp_path):
    def call(action, **data):
        return run_action(action, str(tmp_path), data)
    value = "甲" * 11995 + "尾"
    saved = call("remember", key="存档", content=value, aliases=["核对原稿"])
    assert saved["verified"] and saved["stored_chars"] == 12000
    with pytest.raises(ValueError, match="12000"):
        call("remember", key="存档", content=value + "乙")
    hit = call("recall", query="存档")
    assert hit["truncated"] and "12000" in hit["warning"]
    assert call("recall", query="存档", max_chars=12000)["memories"][0]["content"].endswith("尾")
    with pytest.raises(ValueError, match="max_chars"):
        call("recall", query="存档", max_chars=12001)
    call("remember", key="存档", content="独特正文", aliases=["新称呼"])
    for q in ["核对原稿", "新称呼"]:
        assert call("recall", query=q)["count"] == 1
    assert call("recall", query="独特正文", search_content=True)["count"] == 1
    final = call("remember", key="存档", content="更新", replace_aliases=True)
    assert not call("recall", query="核对原稿")["count"]
    assert not call("recall", query="独特正文", search_content=True)["count"]
    result = call("forget", item_id=final["item_id"], purge_session=True)
    assert {"preference wiki page", "session journal", "hot files"} <= set(result["removed"])
    assert "Muse native memory" in result["retained"]
    assert not list(tmp_path.rglob(final["item_id"] + ".md"))
    assert not call("recall", query="存档")["count"]


def test_catalog_and_natural_queries(tmp_path, monkeypatch):
    monkeypatch.setenv("DAMING_MUSE_MODEL", str(tmp_path / "absent"))
    def call(action, **data):
        return run_action(action, str(tmp_path), data)
    saved = call("finish", task_name="南园外部顾问独立检查安装验收", verified=True, passed=True,
                 steps=["核对" * 600, "复算"], outcome="通过")
    assert call("catalog")["playbooks"][0]["name"] == saved["skill"]
    queries = ["外部顾问", "独立检查", "安装验收", "请顾问来验收", "检查安装", "南园的验收",
               "请外部人员检查", "独立复核", "第三方评估", "installation review"]
    replies = [call("recall", query=q) for q in queries]
    assert sum(bool(r.get("playbook_candidates")) for r in replies) == 8
    assert not any(r["playbooks"] for r in replies)
    query = "南园外部顾问独立检查安装验收"
    assert call("recall", query=query)["truncated"]
    assert "feedback" in call("recall", query=query, full_playbook=True)
    ref = call("recall", query=query, max_chars=12000)["feedback"]
    call("finish", feedback=ref, verified=True, passed=False, outcome="差异",
         failure=dict(cause="缺少复核", expected="对", actual="错"))
    assert not call("catalog")["playbooks"]
    assert not call("recall", query="外部顾问")["playbook_candidates"]


def test_documented_host_contract():
    root = Path(__file__).resolve().parents[1]
    for name in ("README.md", "README.zh-CN.md", "README_EN.md", "MUSE.md"):
        text = (root / name).read_text()
        for token in ("DAMING_READ_ONLY", "PEP 668", "muse catalog", "agy", "full_playbook",
                      "purge_session", "replace_aliases", "update --confirm", "finish"):
            assert token in text
        assert "silently read" not in text and "永不失忆" not in text
