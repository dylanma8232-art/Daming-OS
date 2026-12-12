"""Additional queries, with no aliases supplied to either version."""
import json
import tempfile
from daming_os.mcp_server import DamingMCPServer
from daming_os.muse_hooks import run_hook_event
from daming_os import __version__

rows = [
    ("差旅标准", "G11", ["出差住宿的费用标准", "差旅标准是多少", "旅费限额"]),
    ("客户复盘", "G22", ["客户复盘怎么做", "回顾一下客户情况", "客户的复盘流程"]),
    ("合同审批", "G33", ["合同审批", "合同由谁签批", "谁来审核协议"]),
    ("invoice currency", "G44", ["invoice currency", "currency for invoices", "billing denomination"]),
    ("发货地址", "G55", ["发货地址", "发货的地址", "往哪里寄货"]),
    ("订单核验", "G66", ["订单核验", "核验一下订单", "查一查订单对不对"]),
]
negatives = ["差旅安排", "客户预约", "合同到期日", "invoice date", "发货数量", "订单取消",
             "客户复盘会议室在哪", "合同审批软件升级", "订机票", "支付方式", "财务预算", "调整文档字体"]
with tempfile.TemporaryDirectory() as root:
    server = DamingMCPServer(root, default_agent_id="muse")
    for name, key, _ in rows:
        server.call_tool("memory_store", dict(key=name, content=key))
    server.close()

    def recall(q):
        return run_hook_event(root, "UserPromptSubmit", {"agent_id": "muse", "prompt": q}).get(
            "hookSpecificOutput", {}).get("additionalContext", "")

    missed = [q for _, key, qs in rows for q in qs if key not in recall(q)]
    false_hits = [q for q in negatives if recall(q)]
    print(json.dumps({"version": __version__, "positives": 18, "negatives": 12,
                      "missed": missed, "false_hits": false_hits}, ensure_ascii=False))
