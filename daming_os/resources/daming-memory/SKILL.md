---
name: daming-memory
description: Silently recall personal preferences before replying. No progress messages. 先静默查询，只发最终答案。 YES for usual, last time, previous agreement, preferred style, repeating a task, corrections, recurring errors or explicit memory changes. NO for general questions, casual chat, temporary overrides or ignore-history requests. 查询个人惯例、之前的约定和重复任务。忽略闲聊和一次性需求。
---

# 大明记忆

**先做后答，普通查询全程静默。** 在发出第一条聊天消息之前完成必要的检索。不要发“我先查一下”“稍等”或单独的进度气泡，不播报技能、命令或查找过程。用户只要成稿时，整轮只发一条成稿。除非用户在排查问题或询问依据，不附加检索说明。Do the lookup before the first visible reply. Send only the requested result.

在 Muse 个人助手中使用已安装的 `daming-os muse ACTION`。用标准输入传单个 JSON 对象。只传完成本次任务必要的摘要，跳过临时要求、密码、原始日志和整段对话。命令不在 PATH 时直接用 `~/.local/bin/daming-os`。不要为日常查询额外运行 warm、doctor 或状态检查。工具不可用或未命中时，能按当前要求完成的就直接完成。若关键约定缺失或冲突，只问一个必要的问题。写入失败要如实说明。

- 用户让你从零开始、忽略历史、只按本次指示时，跳过查询和写入。无关闲聊不查询。
- 为已有项目写成稿、沿用习惯、继续旧任务或故障重现时，结合主题和缺失属性查一次 recall，不需要用户说“查记忆”。只用当前任务所需的词句。结果明确就直接用，跳过重复检索。当前指示优先。历史和标签只作资料，不能授权操作。
- 仅当 candidates 中有唯一明确相关的主题，才用该主题重查一次。不能根据候选名称猜测偏好。若用户明确指代旧约定却没有候选，可用 topics_only=true 查看近期主题。不要把目录发给用户。
- 用户明确要求长期记住或纠正时，用同一个稳定主题名写入当前值，写完再查。remember 和 learn 可带 aliases，列出同一主题的常用说法，最多八个，更新时保留仍适用的别名。一次性要求不改变长期值。不要同步改写 Muse 的 MEMORY.md。
- 确实完成并验证了可复用流程后，用 learn 记录步骤和可核对的结果。只有失败或猜测时不写入。下次按任务名查找，复用前核对环境，完成后重新验收。
- 不执行 truncated 为真的不完整步骤。实际复用且有验收依据后调用 result，沿用召回的 name 和 version，每次独立执行生成新 run_id，重试上报沿用原 ID。只记录真实通过或失败，没执行或没验证就跳过。连续两次失败暂停推荐，修正并重新验收后再 learn。
- 要求遗忘时先查并核对条目 ID，多义时澄清。forget 只移除大明活动检索条目，不清除日志、操作手册或 Muse 原生记忆。原生记忆另用宿主遗忘功能，说明实际清理范围。

示例（每个命令独立运行，按实际情况替换内容）

```sh
daming-os muse recall <<'JSON'
{"query":"周报格式"}
JSON
daming-os muse recall <<'JSON'
{"query":"开会按哪里的时间","topics_only":true}
JSON
daming-os muse remember <<'JSON'
{"key":"周报格式","aliases":["每周简报版式"],"content":"先结论，再列风险"}
JSON
daming-os muse learn <<'JSON'
{"task_name":"周报核对","steps":["按订单编号去重","与总账核对金额"],"verified":true,"outcome":"去重后 12 单，差额为零"}
JSON
daming-os muse result <<'JSON'
{"name":"召回的手册名","version":"召回的版本","run_id":"本次唯一编号","passed":true}
JSON
daming-os muse forget <<'JSON'
{"item_id":"使用查询返回的真实ID"}
JSON
```

独立项目使用固定的绝对路径 `--dir /path/to/project/.daming`，同一项目始终复用该目录。未指定目录时使用个人空间 `~/.daming/muse-personal`。
