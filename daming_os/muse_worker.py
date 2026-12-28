"""Opt-in, local-only model reuse for short-lived personal Muse CLI processes."""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time

from .muse_semantic import REVISION, model_dir

IDLE = 1200
LIMIT = 65536
MARKER = ".reuse-v1"


def endpoint(root):
    # Short path for AF_UNIX on macOS. Isolate different venvs, model revisions and users.
    key = json.dumps([str(root.resolve()), sys.prefix, REVISION, 1])
    name = hashlib.sha256(key.encode()).hexdigest()[:18]
    folder = Path("/tmp") / f"daming-{os.getuid()}-{name}"
    folder.mkdir(mode=0o700, exist_ok=True)
    info = folder.lstat()
    if folder.is_symlink() or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise OSError("Private model directory required")
    return folder / "model.sock"


def _signature(root):
    from .muse_semantic import FILES
    return [(s.st_ino, s.st_size, s.st_mtime_ns) for s in ((root / f).stat() for f in FILES)]


def _receive(conn):
    with conn.makefile("rb") as reader:
        line = reader.readline(LIMIT + 1)
        if not line or len(line) > LIMIT:
            raise ValueError("Missing or oversized reply")
        return json.loads(line)


def _send(conn, data):
    raw = json.dumps(data, ensure_ascii=False, allow_nan=False).encode() + b"\n"
    if len(raw) > LIMIT:
        raise ValueError("Oversized input")
    conn.sendall(raw)


def _request(path, payload, timeout):
    # A stopped worker has no endpoint. Avoid a prohibited connect on restricted hosts.
    if not path.exists():
        raise FileNotFoundError(path)
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as conn:
        conn.settimeout(timeout)
        conn.connect(str(path))
        _send(conn, payload)
        return _receive(conn)


@contextmanager
def _lock(path):
    import fcntl
    with path.open("a") as file:
        fcntl.flock(file, fcntl.LOCK_EX)
        yield


def _start(path, payload):
    with _lock(path.with_suffix(".startup")):
        try:
            return _request(path, payload, 2)
        except (FileNotFoundError, ConnectionRefusedError):
            pass
        proc = subprocess.Popen(
            [sys.executable, "-m", "daming_os.muse_worker"],
            start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, close_fds=True)
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                raise OSError("Model process exited during startup")
            try:
                return _request(path, payload, 3)
            except (FileNotFoundError, ConnectionRefusedError):
                time.sleep(.05)
        raise TimeoutError("Model startup exceeded 10 seconds")


def shared_scores(root, query, topics):
    if os.name != "posix" or not (root / MARKER).is_file():
        return None
    try:
        path = endpoint(root)
        payload = {"op": "score", "query": query[:512], "topics": topics}
        try:
            result = _request(path, payload, 2)
        except (FileNotFoundError, ConnectionRefusedError):
            result = _start(path, payload)
        if isinstance(result, list) and len(result) == len(topics):
            return result
    except (OSError, ValueError):
        pass
    return None


def control(action):
    if os.name != "posix":
        raise ValueError("Model reuse requires a local Unix socket")
    root = model_dir()
    marker = root / MARKER
    path = endpoint(root)
    if action == "cool":
        marker.unlink(missing_ok=True)
    try:
        info = _request(path, {"op": action}, 2)
    except (FileNotFoundError, ConnectionRefusedError):
        if action != "warm":
            return {"ready": False, "enabled": marker.is_file()}
        _signature(root)
        info = _start(path, {"op": "warm"})
    if action == "warm":
        if not info.get("ready"):
            raise RuntimeError("Check the installed model and semantic dependencies")
        marker.touch(mode=0o600)
    return {**info, "enabled": marker.is_file()}


def serve():
    from .muse_semantic import _encoder, local_scores
    root = model_dir()
    path = endpoint(root)
    signature = _signature(root)
    _encoder(root)(["warmup"])
    with _lock(path.with_suffix(".owner")), socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as server:
        path.unlink(missing_ok=True)
        server.bind(str(path))
        try:
            server.listen(8)
            server.settimeout(IDLE)
            requests = 0
            while True:
                try:
                    conn, _ = server.accept()
                except socket.timeout:
                    break
                with conn:
                    conn.settimeout(2)
                    try:
                        msg = _receive(conn)
                        if not isinstance(msg, dict):
                            continue
                        op = msg.get("op")
                        if op == "cool" or _signature(root) != signature:
                            _send(conn, {"ready": False})
                            break
                        if op in ("warm", "model-status"):
                            _send(conn, {"ready": True, "requests": requests, "idle_seconds": IDLE})
                        elif op == "score":
                            query, topics = msg.get("query"), msg.get("topics")
                            if (not isinstance(query, str) or len(query) > 512
                                    or not isinstance(topics, list) or len(topics) > 64
                                    or not all(isinstance(t, str) and len(t) <= 100 for t in topics)):
                                continue
                            _send(conn, local_scores(root, query, topics))
                            requests += 1
                    except (OSError, ValueError, TypeError):
                        continue
        finally:
            path.unlink(missing_ok=True)


if __name__ == "__main__":
    serve()
