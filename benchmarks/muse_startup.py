"""Cold and warm wall time using a separate Python CLI process per call."""
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time

from daming_os.muse_semantic import model_dir, FILES


def run():
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, DAMING_MUSE_MODEL=tmp)
        for name in FILES:
            (Path(tmp) / name).symlink_to((model_dir() / name).resolve(strict=True))

        def invoke(action, **data):
            start = time.monotonic()
            output = subprocess.check_output(
                [sys.executable, "-m", "daming_os.cli", "muse", action, "--dir", tmp],
                text=True, input=json.dumps(data), env=env, timeout=30)
            return json.loads(output), round(1000 * (time.monotonic() - start), 1)

        def query(expected):
            response, ms = invoke("recall", query="How often do new podcast episodes come out?")
            assert len(response["memories"]) == 1, response
            hit = response["memories"][0]
            assert hit["source"] == "semantic" and hit["content"].endswith(expected), hit
            return ms

        invoke("remember", key="播客更新频率", content="每八天一次")
        cold = [query("每八天一次") for _ in range(3)]
        try:
            info, preload = invoke("warm")
            assert info["ready"]
            warm = [query("每八天一次") for _ in range(7)]
            invoke("remember", key="播客更新频率", content="每五天一次")
            revised = query("每五天一次")
            status, _ = invoke("model-status")
            assert status["requests"] >= 8, status
            return dict(cold_ms=cold, preload_ms=preload, warm_ms=warm, latest_ms=revised,
                        cold_median_ms=statistics.median(cold), warm_median_ms=statistics.median(warm),
                        requests=status["requests"])
        finally:
            invoke("cool")


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, indent=2))
