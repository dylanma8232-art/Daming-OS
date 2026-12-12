"""Post-freeze scenario set. No aliases, one relevant value per positive, none per negative."""
import json
import tempfile

from daming_os import __version__
from daming_os.mcp_server import DamingMCPServer
from daming_os.muse_hooks import run_hook_event

cases = [
    ("会议时区", ["下周的会议时区用哪个", "开会按哪里的时间"], "会议地点改了吗"),
    ("截图命名", ["截图的命名规则", "给屏幕快照取名"], "怎样截图"),
    ("版本发布", ["版本发布前按惯例做什么", "新版本上线注意什么"], "版本号从哪看"),
    ("客户报告", ["客户报告按惯例给谁", "给客户写报表用什么方式"], "客户报告模板打不开"),
    ("采购限额", ["采购限额是多少", "采购的金额上限呢"], "采购联系人是谁"),
    ("文档归档", ["按上次的文档归档规则处理", "材料存到哪"], "将文档翻译成英文"),
    ("backup schedule", ["show my backup schedule", "when do we back up files"], "restore a backup"),
    ("design review", ["prepare the design review", "how do we evaluate mockups"], "design a review page"),
]


def run(root):
    server = DamingMCPServer(root, default_agent_id="muse")
    try:
        for i, (key, _, _) in enumerate(cases):
            server.call_tool("memory_store", dict(key=key, content=f"VAL{i:03d}"))
    finally:
        server.close()
    traces = []
    for i, (_, positive, negative) in enumerate(cases):
        for kind, prompt in zip(("direct", "paraphrase", "negative"), positive + [negative]):
            response = run_hook_event(root, "UserPromptSubmit", dict(agent_id="muse", prompt=prompt))
            text = response.get("hookSpecificOutput", {}).get("additionalContext", "")
            actual = [j for j in range(len(cases)) if f"VAL{j:03d}" in text]
            ok = not text if kind == "negative" else actual == [i]
            traces.append(dict(kind=kind, prompt=prompt, actual=actual, ok=ok))
    return dict(version=__version__, passed={kind: sum(t["ok"] for t in traces if t["kind"] == kind)
                                            for kind in ("direct", "paraphrase", "negative")}, traces=traces)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        print(json.dumps(run(tmp), ensure_ascii=False, indent=2))
