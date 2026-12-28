# 大明 OS 与 Meta Muse

个人版 Muse 用大明补充纠错、手册版本和复用反馈。当前指示优先，Muse 原生记忆是正本。冲突时说明差异，弃用大明旧值，不复制日常事实。仅在用户明确点名大明或要求按老规矩复用指定手册时调用。普通任务跳过，未调用就不会注入或记录。写入前展示目标、内容摘要和影响，等用户确认。验收者在原任务线程报告成功或失败，附 finish 回执或说明未获授权。确认手册逻辑错误后，经确认立即上报 failure 隔离，再用 repair 和 verify 复验。

## 接入方式

在 Muse 虚拟机的源码根目录执行以下整段。需要 Python 3.9+、venv、SQLite FTS5、持久可写 HOME 和可获取的构建依赖。隔离安装适用于 PEP 668。

```sh
python3 -m venv "$HOME/.venvs/daming" &&
"$HOME/.venvs/daming/bin/python" -m pip install --no-deps . &&
"$HOME/.venvs/daming/bin/daming-os" muse install-skill
```

查看 doctor.ok、workspace、path 和 on_path。PATH 为空或指向旧版时用上面的绝对命令，或先执行 `source "$HOME/.venvs/daming/bin/activate"`。安装器优先选已有的 `~/workspace/custom-skills`，否则用 `~/workspace/skills`。重启会话，确认技能可见，按安装后的示例查询。升级前备份，重装包与技能，移除旧启动约定中要求每轮查库或自动写入的规则。自改技能需人工合并。已有库在安装和后续调用时都加 `--dir /绝对路径`，否则取当前 HOME 下的 `~/.daming/muse-personal`。普通操作遇未初始化库会拒绝。不同客户分库，召回内容会进入宿主上下文。

- `daming-os muse catalog` 列可用手册。recall 未命中时可返回词片段候选，先核对项目再用完整任务名查询。无语义模型时同义改写、跨语言无保证。传 `search_content:true` 可按字面搜索当前偏好正文，最多十条，不查冷归档。
- remember 单条含键与分隔符最多 12000 字符，超限需分块，用不同键并核对 verified。更新默认合并别名，`replace_aliases:true` 显式替换。recall 默认偏好 2400、手册 1000 字符。见 truncated 时用 `max_chars:12000` 重查，手册可用 `full_playbook:true` 取全文，不执行残缺步骤。
- forget 按 item_id 移除活动条目和对应偏好 Wiki 页。可选 `purge_session:true` 尝试删除专属会话日志与热文件。核对 removed 和 retained，历史版本、其他日志、手册、向量、备份和宿主记忆需另管。
- 个人 CLI 按需运行。维护需手动执行 maintain 或另配宿主调度。doctor 按库报告体积、未运行的维护和近七天 CLI recall/finish 调用，含测试与重试。个人版不再为新偏好生成哈希向量，旧文件保留。
- `DAMING_READ_ONLY=1` 或全局 `--read-only` 仅允许 status 和个人 recall 的当前偏好查询，不计数。此开关限 CLI。下载模型 `muse install-model --confirm`、预热 `muse warm --confirm`、升级 `update --confirm` 均须单独授权。可选语义依赖在虚拟环境安装 `python -m pip install '.[semantic]'`。用 model-status 查看、cool 关闭复用。
- 个人技能不跨宿主登记，旁聊、定时任务需分别核实。Muse Code 可用 `daming-os muse install-code-skill`，项目 MCP 与自动 Hooks 需[单独配置](MUSE.md)，Stop 可能保存对话。OpenClaw、Claude Code、Codex 各用 `daming-os mcp-config --target openclaw` 并按需换成 claude-code 或 codex。agy 未验证。

---

安装到其他技能目录可用 `--skills-dir /实际技能目录`。首次建册用 finish 提交 task_name、steps、outcome、verified=true、passed=true，可附 aliases。仅查阅、缺少证据或禁止留存时跳过。count 只统计记忆，total_hits 包括手册。连续两次失败暂停推荐。

## Muse Code

在目标项目根目录执行以下命令。确保大明已安装在运行命令的 Python 环境中。

```sh
daming-os init --integration muse --dir ./.daming
daming-os doctor --dir ./.daming
daming-os mcp-config --target muse --dir ./.daming
```

- 生成器只输出配置。把 snippet 合并到 config_path 指定的 settings.json，保留现有字段、服务器和其他 Hook。若已有 mcpServers，按当前版本向现有映射添加该服务器，别同时创建 mcp_servers 和 mcpServers。插件清单里的 capabilities.mcpServers 与 settings.json 是不同结构。
- 默认以数据目录的父目录为项目根。使用专属项目目录，避免使用主目录、公共上级或多个独立项目共享一个库。项目子目录共享本项目配置。生成器使用绝对路径，迁移机器或虚拟环境后需重新生成。其他项目里该服务器会退出，optional 模式允许宿主继续。
- 只启用一种 Hook 来源。已使用本仓库 .muse/hooks.json 时，避免再添加同一组用户级 Hook。插件模板使用相对路径，只适用于启动目录一致且能找到 daming-os 的环境。模拟验收以生成器为主。
- 在新会话运行 /mcp 检查服务器，用 memory_store 保存带 key 的显式偏好，换会话触发 UserPromptSubmit。无主题启动优先返回最近更新的显式偏好，最多返回两条，按提问最多三条记忆和一份手册，按估算 256 token 控制，最多 2400 字符，实际 token 数随分词器变化。Stop 有结果时可能保存输入和回答，敏感项目可移除 Stop。请将 .daming/ 加入项目的 .gitignore。
- 既有部署若使用自定义 agent_id，请保持 MCP 与 Hook 的身份一致。本版模板用 muse，旧身份没有自动迁移。压缩后若未收到携带上下文的事件，需主动调用 memory_recall。doctor 仅证明本地引擎健康。

## 个人版调用示例

在激活虚拟环境后，用安装回执里的绝对目录替换下方路径。只有用户明确指定大明且已确认写入范围时才运行写操作。每条命令接收一个 JSON 对象。

```sh
daming-os muse catalog --dir /path/to/library
echo '{"query":"南园月结"}' | daming-os muse recall --dir /path/to/library
echo '{"key":"南园复核","content":"先按编号去重","aliases":["南园查重"]}' | daming-os muse remember --dir /path/to/library
echo '{"query":"编号去重","search_content":true,"max_chars":12000}' | daming-os muse recall --dir /path/to/library
```

升级前核对技能目录和旧库路径。个人技能不安装 Code Hooks。历史 R3–R7 报告只描述当时版本。旧的全局启动规则需由用户自行撤下。流程反馈沿用 recall 返回的 feedback，verified=true，passed 按验收填写，outcome 写简短依据。逻辑错误另传 failure 的 cause、actual、expected。repair 提交候选，verify 用原反例和独立对照复算，只有 promoted=true 才恢复复用。

## 成长、遗忘与验收

- 一次失败是观察记录。相同会话、同一 tool_use_id 的重复通知只记一次，独立的相似失败可生成待复核经验。没有自动改写用户规则。
- learn 和 MCP distill_playbook 需要至少两步、非空 outcome 及 verified=true。这是调用方提交的验收声明，系统不替它执行验证。旧 MCP 调用方需要补齐字段。检索优先按任务名匹配。四字中文任务名可以拆成两个双字短语，只有两个短语都出现且候选唯一时才允许换序匹配。英文按词边界匹配。也会尝试别名与有限的中英文概念组合。最多返回一份摘要，不能保证任意同义改写命中。
- forget 按 ID 从活动索引移除条目。新建固定主题时，同一身份下提及该主题的旧 Stop 对话会整条退出检索。若一条对话内有多个决策，请分开保存。历史版本、日志、向量文件、手册和宿主原生记忆可能另有副本。需要完全清除时应分别管理这些副本。常见格式脱敏无法覆盖所有敏感内容。
- 在仓库运行 `python3 -m pytest -q tests/test_muse_acceptance.py tests/test_muse_r3.py tests/test_muse_r4.py`，再运行 `python3 -m pytest -q`。测试使用临时 HOME、中文和带空格路径、独立 CLI 进程和真实 SQLite。模拟输入由测试构造。没有向 Meta 发起推理请求。
- 真机对照时，对相同任务分别开关大明，使用独立空白空间，比较新会话是否实际调用技能、回答是否遵循新偏好、同类任务是否复用步骤、错误是否减少以及额外耗时。记录工具调用与输出，不能仅凭模型回答“已记住”判定通过。
