"""R4 unseen tasks. Compare installed wheels in separate processes and temporary workspaces."""
import collections
import json
import statistics
import tempfile
import time

from daming_os import __version__
from daming_os.mcp_server import DamingMCPServer
from daming_os.muse_hooks import run_hook_event

# No aliases. Each row has a paraphrase, a cross-language probe and a topical distractor.
CASES = [
    ("播客更新频率", "隔多久出一期播客？", "How often do new podcast episodes come out?", "播客片头音乐换了吗"),
    ("相册存放位置", "照片集一般放在哪个文件夹", "Where are the photo albums stored?", "相册封面换成蓝色"),
    ("字幕语言", "视频配哪种语种的字幕", "What language should the subtitles be in?", "字幕延迟了两秒"),
    ("展览开幕时间", "画展什么时候开幕", "When does the exhibition open?", "展览场地地址是什么"),
    ("印刷预算", "印刷最多能花多少钱", "How much can we spend on printing?", "印刷需要几天"),
    ("课程通知渠道", "上课通知通过什么途径发", "How do we send course announcements?", "课程通知几点发出"),
    ("newsletter layout", "how should I format our newsletter?", "电子简讯怎么排版", "cancel a newsletter subscription"),
    ("warehouse contact", "who do I talk to at the warehouse?", "仓库那边该找谁", "where is the warehouse"),
    ("录音文件命名", "音频文件取名有什么习惯", "How do we name audio recordings?", "录音文件降噪处理"),
    ("租车费用上限", "租辆车最多能花多少", "What is the car rental budget?", "租车要什么证件"),
    ("图书捐赠地址", "捐书应该寄到哪", "Where do I send donated books?", "图书捐赠截止时间"),
    ("monthly billing date", "when is our monthly payment due?", "每月哪天扣款", "how much is my monthly bill"),
]
MARK = "R4VALUE"


def run(root):
    current = {}
    timings = []
    counts = collections.Counter()
    traces = []
    def put(i, day):
        value = f"{MARK}{i:02d}_{day:03d}"
        current[i] = value
        server = DamingMCPServer(root, default_agent_id="muse")
        try:
            server.call_tool("memory_store", dict(key=CASES[i][0], content=value, session_id=f"write{day}"))
        finally:
            server.close()

    def probe(kind, prompt, session, expected=None, **extra):
        start = time.perf_counter()
        result = run_hook_event(root, "UserPromptSubmit", dict(agent_id="muse", session_id=session,
                                                               prompt=prompt, **extra))
        timings.append((time.perf_counter() - start) * 1000)
        text = result.get("hookSpecificOutput", {}).get("additionalContext", "")
        ok = not text if expected is None else expected in text and text.count(MARK) == 1
        counts[kind + "_total"] += 1
        counts[kind + "_passed"] += int(ok)
        if expected and MARK in text and not ok:
            counts["wrong_or_extra_value"] += 1
        if kind.startswith("new_"):
            traces.append(dict(kind=kind, prompt=prompt, ok=ok, returned=text))
        return text

    for i in range(len(CASES)):
        put(i, 0)
    for i, (key, para, cross, distractor) in enumerate(CASES):
        for kind, query in (("direct", key), ("paraphrase", para), ("cross", cross), ("negative", distractor)):
            probe("new_" + kind, query, "probe", None if kind == "negative" else current[i])

    for day in range(1, 366):
        i = (day * 7) % len(CASES)
        key, para, cross, distractor = CASES[i]
        session = f"day{day}"
        if day % 7 == 0:
            put(i, day)
            counts["updates"] += 1
        probe("latest", key, session, current[i])
        probe("followup", "按刚才的来", session, current[i])
        probe("isolation", "按刚才的来", session+"-new")
        if day % 5 == 0:
            probe("override", "不要查历史，" + key, session)
        if day % 10 == 0:
            probe("tenant", key, session, tenant_id="separate")
        if day % 2 == 0:
            # Cycle through all 24 task/language pairs independent of the update cadence.
            j = (day // 2 - 1) % len(CASES)
            language = 1 + ((day // 2 - 1) // len(CASES)) % 2
            probe("rotating", CASES[j][language], session, current[j])
    return dict(version=__version__, days=365, counts=counts, probes=len(timings),
                median_ms=round(statistics.median(timings), 2), traces=traces)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as root:
        print(json.dumps(run(root), ensure_ascii=False, indent=2))
