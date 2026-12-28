import json
import os
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from daming_os import muse_semantic as sem, muse_worker as worker
from daming_os.muse_personal import install_skill
from daming_os.muse_hooks import run_hook_event


def test_actual_skill_directory_when_present(tmp_path):
    custom = tmp_path / "workspace/custom-skills"
    custom.mkdir(parents=True)
    output = subprocess.check_output(
        [sys.executable, "-m", "daming_os.cli", "muse", "install-skill"],
        text=True, env={**os.environ, "HOME": str(tmp_path)})
    path = Path(json.loads(output)["path"])
    assert path == custom.resolve() / "daming-memory/SKILL.md"
    assert "静默" not in path.read_text()
    assert not install_skill(custom, workspace=json.loads(output)["workspace"])["created"]
    path.write_text("user changes")
    with pytest.raises(ValueError):
        install_skill(custom)
    assert path.read_text() == "user changes"


def test_skip_unwanted_query_and_capture(tmp_path):
    for event in ("Stop", "UserPromptSubmit"):
        result = run_hook_event(str(tmp_path), event, dict(prompt="这次不参考历史", output="临时答复"))
        assert not result.get("captured") and not result.get("hookSpecificOutput")


def test_unavailable_worker_keeps_semantic_route(monkeypatch, tmp_path):
    monkeypatch.setenv("DAMING_MUSE_MODEL", str(tmp_path))
    (tmp_path / "model.onnx").touch()
    (tmp_path / worker.MARKER).touch()
    def unavailable(*args):
        raise TimeoutError()
    monkeypatch.setattr(worker, "endpoint", unavailable)
    monkeypatch.setattr(sem, "local_scores", lambda *args: [.76])
    assert sem.scores("today", ["schedule"]) == [.76]


@pytest.mark.skipif(os.name != "posix", reason="Unix sockets")
def test_worker_reuse_state_and_shutdown(tmp_path, monkeypatch):
    monkeypatch.setenv("DAMING_MUSE_MODEL", str(tmp_path))
    for name in sem.FILES:
        (tmp_path / name).touch()
    assert not worker.control("model-status")["enabled"]
    assert worker.shared_scores(tmp_path, "query", ["topic"]) is None
    ready = threading.Event()
    real_bind = worker.socket.socket.listen
    def listen(sock, size):
        real_bind(sock, size)
        ready.set()
    monkeypatch.setattr(worker.socket.socket, "listen", listen)
    monkeypatch.setattr(sem, "_encoder", lambda _: lambda texts: [])
    monkeypatch.setattr(sem, "local_scores", lambda root, query, topics: [.75] * len(topics))
    monkeypatch.setattr(worker, "IDLE", 2)
    thread = threading.Thread(target=worker.serve, daemon=True)
    thread.start()
    assert ready.wait(3)
    try:
        assert worker.control("warm")["enabled"]
        assert worker.shared_scores(tmp_path, "a", ["a", "b"]) == [.75, .75]
        assert worker.shared_scores(tmp_path, "b", ["a"]) == [.75]
        assert worker.control("model-status")["requests"] == 2
        assert worker.endpoint(tmp_path).parent.stat().st_mode & 0o077 == 0
    finally:
        assert not worker.control("cool")["enabled"]
        thread.join(3)
    assert not thread.is_alive()
    assert not worker.endpoint(tmp_path).exists()


@pytest.mark.skipif(os.name != "posix", reason="Unix sockets")
def test_restart_after_idle(tmp_path, monkeypatch):
    (tmp_path / worker.MARKER).touch()
    calls = []
    def start(path, payload):
        calls.append(payload)
        return [.8]
    monkeypatch.setattr(worker, "_start", start)
    assert worker.shared_scores(tmp_path, "query", ["topic"]) == [.8]
    assert calls == [{"op":"score", "query":"query", "topics":["topic"]}]
