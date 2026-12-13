# 大明 OS 与 Meta Muse

[R7 失败复盘与修订](MUSE_R7.md) · [R6 流程学习验收](MUSE_R6.md) · [R5 预热与静默查询验收](MUSE_R5.md) · [R4 语义召回与主动调用实测](MUSE_R4.md) · [R3 六项取舍与 180 天回放](MUSE_R3.md)

## 选择接入方式

| 方案 | 好处 | 代价与决定 |
|---|---|---|
| 与原生 MEMORY.md 双向同步 | 打开文件就能查看 | 两边同时修改时缺少可靠冲突和删除协议，可能恢复已删除内容。本版不写该文件。 |
| 只做 MCP 与 Hooks | Muse Code 能在工作流里主动召回 | 个人版是否开放同一接口缺少依据。仅在 Code 使用。 |
| 共用记忆引擎，分开接入 | 个人版按需执行技能，Code 按事件检索 | 两种接口分别测试，数据按目录分开。跨设备没有自动同步。 |

[Meta 个人助手说明](https://muse.ai/blog/security-and-safety-for-ai-agents-our-approach-with-muse)介绍了云端虚拟机、技能和命令行。[原生记忆说明](https://muse.ai/security-and-privacy)介绍了 MEMORY.md 和遗忘功能。个人版的默认技能路径参考 [Microsoft APM 社区讨论](https://github.com/microsoft/apm/issues/3109)，请以当前运行环境实际发现的目录为准。不能据此保证所有账号都会自动加载技能。

Code 版依照 [Meta 扩展文档](https://dev.meta.ai/docs/muse-code/extending)使用项目事件、可选 MCP 和 MUSE_SESSION_ID。参考 [Supermemory 的插件清单](https://github.com/supermemoryai/muse-supermemory/blob/main/.muse-plugin/plugin.json)与 [AI Memory 的宿主兼容记录](https://github.com/akitaonrails/ai-memory/blob/main/docs/support-matrix.md)。不同版本配置键可能不同，以下以官方设置文档为准。

## 个人版 Muse

在个人助手的虚拟机里安装，电脑上的安装不会自动传播到云端。需要 Python 3.9+、SQLite FTS5、可用的命令行和持久可写目录。用当前源码目录执行 `python3 -m pip install .`，或者使用本次构建的 wheel。确保 daming-os 位于 PATH。

```sh
daming-os muse install-skill
daming-os doctor --dir "$HOME/.daming/muse-personal"
```

优先使用已有的 `~/workspace/custom-skills`，否则使用 `~/workspace/skills`。如果宿主指定了其他路径，给 install-skill 加 `--skills-dir /实际技能目录`。相同内容可重复安装，只自动替换校验值与 R2、R3、R4、R5 或 R6 原版一致的个人技能，有本地改动则停止。数据保存在执行命令的机器上，个人版对应 Muse 云端虚拟机。召回内容会进入宿主模型上下文。

把下面一段发给已拿到安装包的 Muse 做检查。

> 请安装我提供的大明 OS 包，确认你是否能执行 daming-os。检查你的技能目录，安装 daming-memory 并运行 doctor。不要覆盖已有 MEMORY.md 或复制完整聊天。请用临时目录测试周报格式从表格改为三点摘要，在独立进程回读，并检查查询烘焙配方是否返回空结果。报告每一步的实际输出和未验证的步骤。

在新对话里问“按上次的周报格式写一份”。检查它是否实际调用 recall。默认只在技能被选择时检索。长期偏好用稳定的 key，改口时复用同一 key。临时要求不更新。完整输入示例见 [技能文件](daming_os/resources/daming-memory/SKILL.md)。不同客户请始终传不同的 `--dir`，同一空间的手册在该空间内共享。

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

## 个人版的流程学习

更新安装包后重新执行 `daming-os muse install-skill`，新开对话。偏好仍使用 remember。固定任务有多步操作和可验证结果时，助手应在核对后用 `daming-os muse finish` 建立手册。只查阅、临时任务、缺少证据或要求不留存时跳过。核验由助手完成，程序只检查必要字段，不能独立判断业务结果是否正确。

- 首次传 task_name、steps、outcome、verified=true、passed=true 和可选的带项目名别名。只新建，不覆盖同名手册。已确认的逻辑错误使用 [repair 和 verify](MUSE_R7.md) 验证修订，隔离期间不能直接 learn 同名手册。
- recall 中 count 沿用记忆数量，playbook_count 是手册数量，total_hits 为两者之和。只有完整手册才附带 feedback。实际采用后传回原 feedback、verified=true、passed 和本次 outcome。重试使用相同回执，连续失败两次暂停推荐。普通反馈只持久化版本、执行编号摘要和成败，不存本次 outcome 正文。
- 需要分别核实手册文件与结果记录。答对或回忆出格式不能证明已完成学习。详见[数据示例](daming_os/resources/daming-memory/SKILL.md)。

## R5 查询速度与回复方式

在实际运行 Muse 的 Python 环境更新安装包并重新安装个人技能。日常查询在首次回复前完成。用户要求成稿时只输出成稿。必要的澄清和写入失败仍应告知用户。技能只能引导回复，平台的“正在输入”、动态记录和审批窗口仍会显示。

个人版可能在读取技能之前就发出进度消息。如果工作区支持启动时加载 `AGENTS.md`，请把下面这一行放在原有大明约定的开头，核对可执行文件路径，并新开对话测试。仅适用于本来就需要查偏好的普通只读任务。明确要求忽略历史、一次性覆盖和无关问题仍应跳过。安装技能不会自动编辑宿主文件。

> For routine read-only personal preference or project lookups, silently read daming-memory and run ~/.local/bin/daming-os muse recall before the first user-facing message. Never announce the lookup, skill, tool or search, even as a progress update. Respond directly with the requested result. This does not suppress required consent, relevant errors, uncertainty or explicit audit requests.

语义增强版可在 macOS 和 Linux 上选择开启本机模型复用。先按下文安装模型，再运行以下命令。可用 `~/.local/bin/daming-os` 替代不在 PATH 的命令。

```sh
daming-os muse warm
daming-os muse model-status
# 要退出并禁用按需重启时运行 daming-os muse cool
```

warm 先加载并校验模型，随后短进程共用同一用户、同一环境及模型路径的 Unix 套接字。仅向本机模型发送待比较的短问题及候选主题名。无网络监听、无查询日志、无答案缓存。偏好正文仍按权限和当前版本从工作区读取。空闲 20 分钟释放进程。宿主回收进程后下次语义查询会重新支付启动成本，若不支持后台运行则退回进程内加载。model-status 的 enabled 是复用开关，ready 表示当前进程就绪，requests 是该进程处理的评分次数。更新安装前如果已开启复用，可先 cool，更新完成再 warm。

## 语义与主动调用

在宿主实际运行的环境安装。源码目录可运行 `python3 -m pip install '.[semantic]'` 后执行 `daming-os muse install-model`。若自行构建了 wheel，可在其目录改为以下命令。

```sh
python3 -m pip install './daming_os-2.4.0-py3-none-any.whl[semantic]'
daming-os muse install-model
```

- 加强版使用固定版本的 [多语言 MiniLM](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2)，首次明确执行 install-model 时下载约 127 MB，校验文件哈希后在 CPU 上试运行。默认目录为 `~/.daming/models/multilingual-minilm`，可用 DAMING_MUSE_MODEL 指向另一目录。不要将模型目录放进项目。默认安装不下载权重。模型不存在或运行失败时仍可用本地词组、属性、别名和精确编号查询。推理在宿主运行环境本地进行。
- 个人助手安装或升级后运行 `daming-os muse install-skill`。Code 版在项目根目录运行 `daming-os muse install-code-skill`，写入 `.agents/skills/daming-recall/SKILL.md`，配合 MCP 和 Hook 使用。可用 `muse skills inspect daming-recall` 确认是否发现项目技能。保留自定义技能，若文件不同需人工合并。重启会话并核对 /mcp。
- 语义路由只比较当前范围最近 64 个合格的短偏好主题。先查精确主题、别名或编号，再尝试属性匹配和语义排序。仅在分数和领先幅度足够时读取当前值。过长、敏感或不可打印的主题不会进入候选目录。明确要求沿用旧流程时可匹配前 32 本可用手册的任务名。不同客户请用独立目录。
- 有歧义时 `candidates` 最多给三个名称。只有明确对应才能复查一次，不能把名称当作答案。Code 在有复用意图或多项匹配时也可提供查找提示。收到明确忽略历史的请求会跳过对应提示的召回和 Stop 写入，规则无法识别所有表述，也无法撤回会话开始时已经注入的内容。
- 有独立会话编号的 Hook 可以承接“按刚才的来”。同一会话、代理和租户内仅引用最近一次唯一命中的偏好，15 分钟有效，切换话题或要求忽略历史时清除。引用仅保存条目 ID、会话范围的哈希和有效期，旧值变更或遗忘后失效。此功能不跨个人 CLI 命令推断会话。

## 升级与使用

在运行 Muse 的环境内备份工作目录。使用 GitHub 源码包时解压并运行 `python3 -m pip install --upgrade .`。如果使用 Release 附件或自己构建的 wheel，在其目录运行以下命令。个人版需要重新安装技能，Muse Code 需要重启旧 MCP 进程才能读到新工具。

```sh
python3 -m pip install --no-index --no-deps --upgrade ./daming_os-2.4.0-py3-none-any.whl
daming-os muse install-skill
```

本地向量后端首次打开会将旧 fallback-vectors.json 导入同目录的 vectors.sqlite。旧文件保留，后续更新只写 SQLite，避免新旧版本交替写同一个目录。LanceDB 后端不涉及这次转换。

- 个人版 remember 与 MCP memory_store 可同时提供 key 和 aliases。learn 与 distill_playbook 同样支持 aliases。别名最多八条，使用明确等价的说法，更新时需重新提供。不要在主题或别名中写入私人信息。
- 如果确实依赖旧偏好但不知道原名，用 recall 或 memory_recall 传入 `{"query":"开会按哪里的时间","topics_only":true}`。本次只列同一范围最近八个合格的偏好主题，忽略查询文本。由调用方判断是否有明确对应，再用实际主题查值。只有主动调用会显示目录，不自动注入。没有依据时应澄清。
- 复用手册时取 recall 返回的 name 和 version。实际验收后，个人版用 `daming-os muse result`，MCP 用 `playbook_result`，传入 `{"name":"playbook-周报核对","version":"替换为召回版本","run_id":"替换为独立执行编号","passed":false}`。重试上报沿用同一编号，失败和通过均需具体依据。没有执行就不报。连续失败两次后暂停自动推荐，重新验证后 learn。旧版结果不会更新新版。暂停期间，MCP 的 `get_skill` 也会拒绝读取这本手册。若已提交逻辑错误报告，须通过 repair 和 verify 恢复。
- 过长手册由 Code 用 get_skill 读取内容，先核对版本。个人版收到 truncated 时不要照着残缺的步骤执行。启用 Hook 但没有 MCP 时，完整手册加载和结果回传需另行接入。

## 成长、遗忘与验收

- 一次失败是观察记录。相同会话、同一 tool_use_id 的重复通知只记一次，独立的相似失败可生成待复核经验。没有自动改写用户规则。
- learn 和 MCP distill_playbook 需要至少两步、非空 outcome 及 verified=true。这是调用方提交的验收声明，系统不替它执行验证。旧 MCP 调用方需要补齐字段。检索优先按任务名匹配。四字中文任务名可以拆成两个双字短语，只有两个短语都出现且候选唯一时才允许换序匹配。英文按词边界匹配。也会尝试别名与有限的中英文概念组合。最多返回一份摘要，不能保证任意同义改写命中。
- forget 按 ID 从活动索引移除条目。新建固定主题时，同一身份下提及该主题的旧 Stop 对话会整条退出检索。若一条对话内有多个决策，请分开保存。历史版本、日志、向量文件、手册和宿主原生记忆可能另有副本。需要完全清除时应分别管理这些副本。常见格式脱敏无法覆盖所有敏感内容。
- 在仓库运行 `python3 -m pytest -q tests/test_muse_acceptance.py tests/test_muse_r3.py tests/test_muse_r4.py`，再运行 `python3 -m pytest -q`。测试使用临时 HOME、中文和带空格路径、独立 CLI 进程和真实 SQLite。模拟输入由测试构造。没有向 Meta 发起推理请求。
- 真机对照时，对相同任务分别开关大明，使用独立空白空间，比较新会话是否实际调用技能、回答是否遵循新偏好、同类任务是否复用步骤、错误是否减少以及额外耗时。记录工具调用与输出，不能仅凭模型回答“已记住”判定通过。
