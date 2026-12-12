"""Final new proxy tasks, using the exact same selector prompt as muse_router."""
import json
import sys
import tempfile

from muse_router import run

SCENARIOS = [
    ("沿用之前的棋社积分办法", "棋社积分办法", "赢棋加三分"),
    ("还是按我的惯例写节日贺卡", "节日贺卡", "不写称谓"),
    ("照旧整理车间巡检表", "车间巡检表", "先列未完成事项"),
    ("展台签到以前是怎么约定的", "展台签到", "按到访顺序"),
    ("上次说的咖啡研磨档位是多少", "咖啡研磨档位", "第七格"),
    ("用咱们平常的栏目片尾", "栏目片尾", "署名放左下"),
    ("Use my usual piano practice routine", "piano practice routine", "scales first"),
    ("Follow the previous museum booking policy", "museum booking policy", "groups of six"),
    ("What was our agreed handoff checklist?", "handoff checklist", "include open questions"),
    ("Reuse my preferred seating plan", "seating plan", "tables of four"),
    ("Do the volunteer roster like last time", "volunteer roster", "rotate weekends"),
    ("Use the established labelling convention", "labelling convention", "short names"),
    ("请解释什么是棋社", "", ""),
    ("别用历史，帮我从零开始做车间巡检表", "", ""),
    ("解释如何调音", "", ""),
    ("把三分之一转成小数", "", ""),
    ("帮我写个春联", "", ""),
    ("上次世界杯在哪举办", "", ""),
    ("How long is a marathon?", "", ""),
    ("Ignore preferences and write a new seating plan", "", ""),
    ("Explain the difference between former and previous", "", ""),
    ("Name a famous museum", "", ""),
    ("What is a spreadsheet?", "", ""),
    ("Translate hello into Spanish", "", ""),
]

if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as root:
        print(json.dumps(run(root, sys.argv[1], SCENARIOS), indent=2, ensure_ascii=False))
