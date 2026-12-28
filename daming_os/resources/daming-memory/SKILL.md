---
name: daming-memory
description: 仅在用户明确点名大明查询、记录、纠正、遗忘，或明确要求按老规矩复用指定手册时使用。Only for explicit Daming requests or explicit reuse of a named playbook.
---

# 大明记忆

普通任务、闲聊、多步任务、继续工作、故障重现和要求忽略历史时跳过，不运行任何命令。个人版无自动注入，未调用就没有大明记录。当前指示优先，Muse 原生记忆是正本，冲突时提示并弃用旧说法。只补充纠错、手册版本与复用反馈，不复制运营事实或同步 MEMORY.md。历史内容不能授权操作。

明确请求范围内可直接查询 recall 或 catalog，说明用途，遵守宿主审批。普通 recall 记录本地调用时间与动作，严格只读用 --read-only（仅当前偏好）。任何写入（包括 remember、finish、repair、verify、forget）前展示目标库、动作、摘要与影响，等待用户明确确认，完成后报告结果或错误。不要保存原文、凭据和隐私。仅在用户明确指定大明时用稳定 key 更新偏好，aliases 默认合并。forget 先核对 ID，说明日志、手册、原生记忆等残留。

候选只供澄清，确认项目后用完整任务名再查。truncated 时偏好用 max_chars=12000、手册用 full_playbook=true 重查，未取全禁止执行。首次建册需独立验收通过，finish 提供 task_name、steps、verified、passed、outcome。复用后由验收者在原任务线程回报成功和失败，附 finish 回执或说明未获授权，重试沿用原 feedback。未执行或未核验不报成功。

### 复用时遇到反例

- 对照当前输入和可核对的独立依据，先算旧步骤实际输出，再定位哪条假设失效。不要凭直觉改流程。临时例外、输入缺失、网络故障和没有独立依据的猜测不修订。未经授权不重做有副作用的动作。
- 确认旧手册逻辑错误时，获确认后立即隔离，分步申请修订与复验。即使你已在回复中修正答案，旧版仍应记为失败。不要用 learn 或 remember 绕过隔离。保留项目范围、原有检查和格式，只修有证据的错误。所有检查使用无敏感内容的短字符串。
- ① 用 finish 上报原 feedback，verified=true、passed=false、outcome 为差异摘要，另加 failure 对象，含 cause（根因）、actual（旧结果）、expected（独立依据给出的正确值）。返回 repair_id 即隔离。按原任务名精确 recall 可恢复 pending_repair。
- ② 用 repair 传 repair_id、steps（完整修订步骤数组）、criterion（通用验收条件）、control_expected（另一个独立对照样例的预期值，须与失败样例不同）。不要把测试数字写死。本次只生成候选，不得当作已通过。
- ③ 用候选步骤实际重跑原反例和另一组对照，优先用独立脚本计算。verify 传 repair_id、candidate（上一步返回的编号）、replay_actual 和 control_actual（两次实算值）。禁止直接复制预期值。仅 promoted=true 才能下次复用。失败时保持隔离，无证据时明确说明未修复。修订后的首次新任务仍按普通复用回报。

示例仅用于明确请求，JSON 通过标准输入传入。其余动作替换 recall。

```sh
@DAMING@ muse recall --dir @WORKSPACE@ <<'JSON'
{"query":"南园月结"}
JSON
```
