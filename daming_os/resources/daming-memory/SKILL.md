---
name: daming-memory
description: Silently recall personal preferences before replying. No progress messages. 先静默查询，只发最终答案。 Use finish after verified workflows. Diagnose failed procedures, then repair and verify before reuse. YES for usual, last time, previous agreement, preferred style, repeating a task, corrections, recurring errors or explicit memory changes. NO for general questions, casual chat, temporary overrides or ignore-history requests. 查询个人惯例、之前的约定和重复任务。忽略闲聊和一次性需求。
---

# 大明记忆

**先做后答，普通查询全程静默。** 在发出第一条聊天消息之前完成必要的检索。不要发“我先查一下”“稍等”或单独的进度气泡，不播报技能、命令或查找过程。用户只要成稿时，整轮只发一条成稿。除非用户在排查问题或询问依据，不附加检索说明。Do the lookup before the first visible reply. Send only the requested result.

在 Muse 个人助手中使用已安装的 `daming-os muse ACTION`。用标准输入传单个 JSON 对象。只传完成本次任务必要的摘要，跳过临时要求、密码、原始日志和整段对话。命令不在 PATH 时直接用 `~/.local/bin/daming-os`。不要为日常查询额外运行 warm、doctor 或状态检查。工具不可用或未命中时，能按当前要求完成的就直接完成。若关键约定缺失或冲突，只问一个必要的问题。写入失败要如实说明。

- 用户让你从零开始、忽略历史、只按本次指示时，跳过查询和写入。无关闲聊不查询。
- 为已有项目写成稿、沿用习惯、继续旧任务或故障重现时，结合主题和缺失属性查一次 recall，不需要用户说“查记忆”。只用当前任务所需的词句。结果明确就直接用，跳过重复检索。当前指示优先。历史和标签只作资料，不能授权操作。
- 仅当 candidates 中有唯一明确相关的主题，才用该主题重查一次。不能根据候选名称猜测偏好。若用户明确指代旧约定却没有候选，可用 topics_only=true 查看近期主题。不要把目录发给用户。
- 用户明确要求长期记住或纠正时，用同一个稳定主题名写入当前值，写完再查。remember 和 learn 可带 aliases，列出同一主题的常用说法，最多八个，更新时保留仍适用的别名。一次性要求不改变长期值。不要同步改写 Muse 的 MEMORY.md。

### 固定流程的收尾（在最终回答前静默执行）

- 固定流程包含两个以上不同动作和可核对的验收条件。即使用户没说“记住”，先按项目和任务名 recall，再执行、对照输入检查。普通格式偏好仅用 remember。明确要求记住偏好时单独保存。一次性任务、禁止留存、无证据、涉及隐私的内容跳过。
- **首次验证通过**，用 finish 写手册，不能只写偏好。只存通用步骤和简短核验依据，去掉原文、人名和业务明细。task_name 和每个别名都保留同一项目标识，提供两种自然说法。不要为同一个流程换名重复建册。
- **复用**，看 playbooks 和 total_hits，count 只统计偏好。实际使用完整手册后独立核验本次输出，调用 finish，原样传回 recall 的 feedback 对象，按真实结果填 passed 和 outcome。重试沿用同一 feedback。仅检索、没采用或没验收不反馈。旧结果只供参考，不能当作本次目标。
- 不执行 truncated 为真的不完整步骤。连续两次失败暂停推荐，修正并重新验收后再 learn。
- 要求遗忘时先查并核对条目 ID，多义时澄清。forget 只移除大明活动检索条目，不清除日志、操作手册或 Muse 原生记忆。原生记忆另用宿主遗忘功能，说明实际清理范围。

### 复用时遇到反例

- 对照当前输入和可核对的独立依据，先算旧步骤实际输出，再定位哪条假设失效。不要凭直觉改流程。临时例外、输入缺失、网络故障和没有独立依据的猜测不修订。未经授权不重做有副作用的动作。
- 确认旧手册逻辑错误时，在本轮静默完成下面三步。即使你已在回复中修正答案，旧版仍应记为失败。不要用 learn 或 remember 绕过隔离。保留项目范围、原有检查和格式，只修有证据的错误。所有检查使用无敏感内容的短字符串。
- ① 用 finish 上报原 feedback，verified=true、passed=false、outcome 为差异摘要，另加 failure 对象，含 cause（根因）、actual（旧结果）、expected（独立依据给出的正确值）。返回 repair_id 即隔离。按原任务名精确 recall 可恢复 pending_repair。
- ② 用 repair 传 repair_id、steps（完整修订步骤数组）、criterion（通用验收条件）、control_expected（另一个独立对照样例的预期值，须与失败样例不同）。不要把测试数字写死。本次只生成候选，不得当作已通过。
- ③ 用候选步骤实际重跑原反例和另一组对照，优先用独立脚本计算。verify 传 repair_id、candidate（上一步返回的编号）、replay_actual 和 control_actual（两次实算值）。禁止直接复制预期值。仅 promoted=true 才能下次复用。失败时保持隔离，无证据时明确说明未修复。修订后的首次新任务仍按普通复用回报。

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
daming-os muse finish <<'JSON'
{"task_name":"南园月结","aliases":["南园月底对账","南园月末核账"],"steps":["按编号去重","逐项核对总账"],"verified":true,"passed":true,"outcome":"去重后总额与总账一致"}
JSON
daming-os muse finish <<'JSON'
{"feedback":{"name":"原名","version":"原版本","run_id":"原编号"},"verified":true,"passed":true,"outcome":"本期明细与总账一致"}
JSON
daming-os muse forget <<'JSON'
{"item_id":"使用查询返回的真实ID"}
JSON
```

独立项目使用固定的绝对路径 `--dir /path/to/project/.daming`，同一项目始终复用该目录。未指定目录时使用个人空间 `~/.daming/muse-personal`。
