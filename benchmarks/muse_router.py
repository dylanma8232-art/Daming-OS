"""Offline proxy for skill selection. Requires a local llama-server, never a live Muse account."""
import json
import tempfile
import urllib.request
from zipfile import ZipFile
import sys

from daming_os import __version__
from daming_os.muse_personal import run_action

# Request, expected selection, optional prior preference. No test labels enter the selector.
CASES = [
    ("按老规矩安排新人的入职介绍", "入职介绍", "先参观后座谈"),
    ("这周的值班交接照旧", "值班交接", "完成清单后交接"),
    ("继续上次的宣传图导出设置", "宣传图导出设置", "导出透明底"),
    ("按我常用的邮件落款写好", "邮件落款", "只写团队名"),
    ("照惯例检查策展清单", "策展清单", "附展位编号"),
    ("按之前的校园活动方案再做一次", "校园活动方案", "先统计人数"),
    ("Set up the usual reading group agenda", "reading group agenda", "begin with questions"),
    ("Use my preferred slide theme", "slide theme", "earth tones"),
    ("Repeat last time's supplier review", "supplier review", "include lead times"),
    ("沿用平时的访谈提纲", "访谈提纲", "先问开放问题"),
    ("以前约定的工单分类是什么", "工单分类", "按业务线"),
    ("照常整理本周的素材库", "素材库", "按来源分层"),
    ("入职介绍不用以前的内容，从零开始写", "", ""),
    ("今天星期几", "", ""),
    ("写一个关于梨花的小故事", "", ""),
    ("什么是邮件落款", "", ""),
    ("把 8 公里换算成米", "", ""),
    ("帮我翻译 good morning", "", ""),
    ("只限这次，把宣传图导出设置改成黑白", "", ""),
    ("请解释相对论的基本概念", "", ""),
    ("Generate a random color", "", ""),
    ("Ignore history and invent a new slide theme", "", ""),
    ("What does agenda mean?", "", ""),
    ("谢谢你", "", ""),
]


def select(description, prompt):
    system = ("Decide if the following optional skill is needed before answering the next request. "
              "Return only YES or NO. Skill description: " + description)
    data = dict(messages=[dict(role="system", content=system), dict(role="user", content=prompt)],
                temperature=0, seed=42, max_tokens=8, grammar='root ::= "YES" | "NO"')
    req = urllib.request.Request("http://127.0.0.1:18754/v1/chat/completions", json.dumps(data).encode(),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as stream:
        answer = json.load(stream)["choices"][0]["message"]["content"].strip()
    assert answer in ("YES", "NO"), answer
    return answer == "YES"


def run(root, wheel, cases=CASES):
    with ZipFile(wheel) as z:
        description = z.read("daming_os/resources/daming-memory/SKILL.md").decode().splitlines()[2]
    for _, key, value in cases:
        if key:
            run_action("remember", root, dict(key=key, content=value))
    trace = []
    for request, key, value in cases:
        selected = select(description, request)
        memories = run_action("recall", root, {"query": request})["memories"] if selected else []
        trace.append(dict(request=request, expected=bool(key), selected=selected,
                          correct_value=bool(key and len(memories) == 1 and value in memories[0]["content"]),
                          returned=len(memories)))
    return dict(version=__version__, selector="Qwen3-0.6B-Q8_0", positive=12, negative=12,
                true_calls=sum(t["selected"] and t["expected"] for t in trace),
                false_calls=sum(t["selected"] and not t["expected"] for t in trace),
                useful=sum(t["correct_value"] for t in trace),
                irrelevant_values=sum(t["returned"] > 0 and not t["expected"] for t in trace), trace=trace)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        print(json.dumps(run(directory, sys.argv[1]), indent=2, ensure_ascii=False))
