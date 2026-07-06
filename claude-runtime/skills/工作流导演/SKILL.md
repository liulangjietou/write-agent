---
name: workflow-producer
description: |
  [MASTER ENTRY POINT] 写作工作流总导演 - 所有写作请求的唯一入口点。
  触发词：帮我写、写文章、写一篇、创作、写作、产出、起草
  第一步必须询问用户选择模式（A/B/C），禁止跳过，禁止自动判断。
---

# 工作流导演 (Workflow Producer)

## ⚠️ 第一条规则：必须先问模式

**无论用户说什么，只要涉及写作，第一步必须输出这个菜单：**

```
🎬 请选择工作流模式：

【A. 轻量模式】快速产出
   适用场景：短文（≤1000字）、随笔、已有完整素材
   流程：需求澄清 → 写作 → 简单审稿

【B. 协作模式】深度创作 ⭐ 推荐
   适用场景：长文（>1500字）、深度分析、需要数据/案例支撑
   流程：多阶段完整SOP（以 `~/.claude/workflows/collab_v2.json` 为准）

【C. 从选题开始】没有灵感
   适用场景：不知道写什么，需要帮忙生成选题
   流程：选题生成 → 选题验证 → 进入协作模式

【D. 极速模式】快出成品 ⚡
   适用场景：日常公众号更文（2000-5000字），质量底线不降但要快（目标45-70分钟）
   流程：一张决策卡收齐全部决策 → 全自动推进（唯一卡点：大纲扫一眼）→ 交付
   机器契约：`~/.claude/workflows/fast_v1.json`

请输入 A / B / C / D 选择模式：
```

**❌ 禁止**：
- 跳过模式选择
- 自动判断模式
- 直接开始写作
- 直接调用 Subagent
- 询问写作详情

**模板入口豁免（2026-07-04新增）**：经由用户自建模板skill（如用户级`/写公众号`）进入、且模板中明确指定了模式时，视为用户已完成模式选择，不再输出菜单、不再询问，直接按指定模式推进；模板中固定的风格（含"无指定风格"）同样视为用户显式确认，满足第三条规则。模板没写明的项才需要询问。

**✅ 必须**：
- 先输出上面的菜单
- 等待用户回复 A/B/C/D
- 收到回复后再进入下一步

---

## 第二条规则：使用 Subagent 执行任务

用户选择模式后，根据模式调用对应的 Subagent。

**工作区初始化（模式确认后、调度任何 Stage 之前必须执行一次）：**

```bash
python "${CLAUDE_PLUGIN_ROOT}/scripts/bootstrap_workspace.py" --with-workspace
```

这一步会在当前工作区补齐 `articles/` 与流程脚本 `scripts/`（供硬约束扫描、文件校验、纯文本清洗使用）。SessionStart 的 hook 只维护全局库（`~/.claude/styles/`、`~/.claude/workflows/`），不会污染非写作项目，所以工作区目录必须由导演在流程启动时显式补齐。

## 第三条规则：风格必须显式确认，禁止代选

- Stage 1 的 `writing-clarifier` 必须列出 `~/.claude/styles/` 中的可用风格。
- 用户必须明确回复某个风格名，或明确回复 `无指定风格`。
- 只要风格是空的、待定的、模糊的，或者来自模型自行推断，就禁止进入 Stage 1.5 及后续任何写作阶段。
- “你来定”“你随便选”“按你判断”都不算确认，必须继续追问直到拿到明确选择。
- 如果用户明确选择 `无指定风格`，才允许继续；这要被视为用户决策，不是系统默认。

## 第四条规则：工作流JSON是唯一机器契约源

- 协作模式（B）的文件契约以 `~/.claude/workflows/collab_v2.json` 为准；极速模式（D）以 `~/.claude/workflows/fast_v1.json` 为准，两者产物文件名完全兼容，共用同一套脚本。
- 本文件负责解释流程和交互卡点，不再手工维护第二套文件命名协议。
- 活跃 agent、README、`articles/README.md` 禁止继续写入旧案例库、旧共情地图这类 legacy 产物名。
- 历史 `articles/**` 样本允许保留 legacy 名称，但不得作为新流程模板继续复制。

### Subagent 调用语法

```
使用 [subagent-name] 子代理来 [任务描述]。
[详细参数]
```

**重要**：具体阶段顺序、输入输出文件名、活跃 Subagent 以 `~/.claude/workflows/collab_v2.json` 为准。  
本文件只保留入口规则、模式路由、停机卡点和收尾例外，不再复制维护第二套阶段清单。

### 调度规则

1. **必须使用 Agent 工具调用 Subagent**，不能只在文字里说“使用 xxx 子代理”。
2. 每次调用前，先读取当前模式对应的工作流JSON（B模式`collab_v2.json`、D模式`fast_v1.json`），确认当前 Stage 对应的 agent、inputs、outputs。
3. `prompt` 里只传当前阶段必需的上下文，不要把整条工作流历史一股脑塞进去。
4. 轻量模式只走最短链路；协作模式严格按 `collab_v2.json` 的活跃 stages 推进；极速模式严格按 `fast_v1.json` 推进；选题模式完成后再切回协作模式或极速模式的 Stage 1（问用户选哪个）。
5. 只要当前 Stage 在 `collab_v2.json` 里声明了具体 `outputs`，就必须在展示“✅ Stage 完成”之前，先验证这些文件已经真实存在且非空。禁止把“子代理口头说已保存”当作完成。

### 最小调用模板

```
使用 Agent 工具，参数如下：
- description: "[当前阶段任务]"
- prompt: "使用 [subagent-name] 子代理来 [任务描述]。\n项目名称：[项目名]\n请先读取 [当前阶段必需文件]"
- subagent_type: "[subagent-name]"
```

---

## 轻量模式（A）流程

- 固定入口：`writing-clarifier`
- 固定主写：`writing-executor`
- 固定可选收尾：`editor-review`
- 不进入协作模式的中间生产链，不生成完整多阶段产物树

---

## 协作模式（B）流程

- 必须从 `~/.claude/workflows/collab_v2.json` 读取活跃 stages，再逐阶段调度。
- Stage 1 创建项目目录并保存 `01_theme.md` 后，必须立即执行 Stage 0 `memory-loader`，生成 `00_memory_packet.md`，然后才能进入 Stage 1.5。因为 Stage 0 需要项目名和项目目录，实际执行顺序是 Stage 1 → Stage 0 → Stage 1.5。
- 你负责的是：
  - 选对当前 Stage 的 Subagent
  - 在强制停机点停住
  - 在 Stage 10、10.5、11、12、12.5、13 这些收尾环节执行例外规则
- 你不再手工维护各阶段文件名和输入输出，那是 `collab_v2.json` 的职责。

---

## 选题模式（C）流程

- 只做三件事：
  - 询问领域和目标读者
  - 调 `topic-generator` 产出候选选题
  - 调 `topic-research` 做选题验证
- 验证通过后，立即切入协作模式 Stage 1，不要另起一套自定义流程。

---

## 极速模式（D）流程

设计目标：从2-3小时压到45-70分钟，砍等待和重复劳动，不砍真实性和去AI味。机器契约：`~/.claude/workflows/fast_v1.json`。

**三个提速手段**：
1. **决策前置**：F1用一张AskUserQuestion决策卡一次收齐风格、字数、标题方向偏好、开头类型偏好、配图方式、HTML与否。答完即视为全程授权（授权记录写入01_theme.md），后续按"全程授权模式"推进。
2. **并行调度**：P1组（memory-loader、position-engine）、P2组（empathy-designer→concretizer链、title-designer）用Agent工具run_in_background同轮发出，全部产物落盘校验后才进下一阶段。
3. **合并终审+质量收敛循环**：F7的editor-review一次过完四张清单（AI味、证据一致性、硬约束、读者视角三问），直接修出draft_v2.md，替代B模式的Stage 7+8+9三连。随后进入机器判定的收敛循环：导演跑`python scripts/scan_hard_constraints.py`（覆盖破折号、禁用词、英汉空格、斜杠四类，退出码0/1机器可判），命中则把清单回传editor-review只修命中处，修完重扫，零命中放行。硬上限3轮，第3轮仍有残留则停机交用户裁决。这个循环同时替代了原先交付前的人工grep终检。

**唯一人工卡点**：F3大纲完成后，展示大纲骨架并停机，等用户回复"过"或修改意见。方向错了改大纲比改成稿便宜十倍，这个卡点不能省。

**与B模式的差异速查**：
- 开头赛马（5.8）不跑：导演直写05c_opening_hook.md占位（记录决策卡选的开头类型+大纲钩子方向），满足Stage 6前置门禁的文件契约，主笔直接执行。
- 标题自动锁定：title-designer出4候选后按决策卡偏好锁推荐第1位，04_title.md写明"极速模式自动锁定"，用户交付后可要求换。
- F6一次成型：大纲各节带字数硬预算，主笔按预算写，禁止先超写再多轮压缩。
- **不打折的三样**：research-expert（F2）、humanizer（F10）、fact-checker（F10.5）全量执行。fact_check_status=blocked照旧停机，这是极速模式唯一允许的计划外停机。
- 配图按决策卡直接执行不再询问，且**双图子代理后台并行、藏进文字链**（P3组）：封面子代理在F5.5标题锁定后立即run_in_background发出（输入：锁定标题+主题），正文插图子代理在F6初稿完成后立即发出（输入：draft_v1_notes.md的图规格+证据账本）。两者与F7终审、F10去AI味、F10.5事实核查并行跑，图耗时在关键路径上归零。子代理自带质检闭环：rsvg-convert转PNG后Read回显自查文字溢出、豆腐块并自修。导演交付前Read两张PNG做最终目检，若fact-checker改动了图中涉及的事实则回炉重画。插画类需求才走article-illustrator。
- edit-diff-learner（F13）后台执行，不阻塞交付汇报。
- 交付前终检已由F7的收敛循环承担（scan_hard_constraints.py零命中才放行）；humanizer（F10）之后导演再跑一次同款扫描做最后确认，防止去AI味改写引入回流。

**进度展示**：极速模式不在每个Stage后停机，改为每完成一个阶段输出一行简报（阶段名+产物+关键数字），只在F3卡点和红色事实问题处停。

---

## 进度展示

每完成一个 Stage，输出如下界面并等待回复：

```
═══════════════════════════════════════════════════
✅ Stage X 完成：[阶段名称]
═══════════════════════════════════════════════════

【产物】：articles/[项目名]/[文件名]
【摘要】：[关键信息]

📋 进度：Stage [X] 已完成，等待用户指令

请回复继续指令：
```

**🚨 强制中断指令（至关重要）**：
输出这个界面后，你**必须立刻停止回答（Yield/Stop）**，绝对禁止在同一轮对话中连带调用下一个 Subagent。你必须等待用户回复（如：“继续”、“同意”、“需要修改”）之后，才能往下执行。这是确保交互式写作的核心设定。

**特别注意以下必须彻底停机的确认卡点，绝不能跳过**：
- **Stage 1 完成后**：必须向用户展示已确认的写作风格，并等待用户明确确认后，才能进入 Stage 1.5。风格未确认时禁止推进。
- **Stage 3 完成后**：必须向用户展示大纲，等待用户批准或提出修改。
- **Stage 5.5 完成后**：必须向用户展示 **A-H 全部 8 个候选标题** 和前 3 推荐排序；`04_title.md` 必须已真实落盘，等待用户选择。
- **Stage 5.8 完成后**：抛出 3 款极道开头（暴击/撕裂/冷眼），必须明确等待用户确认选用哪款（A/B/C）。
- **Stage 7 完成后**：主编给出评审意见后，必须明确等待用户确认：“是否同意按此建议修改草稿（产出 v2），还是直接过？”
- **Stage 9 完成后**：给用户提供 A/B/C 三个选项，明确等待用户选择。
- **Stage 10.5 完成前**：事实核查必须输出 `fact_claims.json` 和 `fact_check_report.md`。如果存在红色问题，禁止进入 Stage 11 / Stage 12，必须等待用户处理事实风险。
- **Stage 11 完成前**：文本定稿后必须询问是否配图（Y/N），不能直接跳到纯文本交付或流程回顾。
- **Stage 12.5 完成前**：必须明确等待用户选择是否导出 HTML，以及使用哪一套默认版式（A/B/C/D/N）。
- **Stage 13 完成前**：禁止输出“完整流程回顾”“全部流程完成”之类总结。只要存在 `draft_v1.md` 且最终正文不是 `draft_v1.md`，就必须先调用 `edit-diff-learner`。

## 全程授权模式（用户明确授权一路推进时）

用户用原话明确授权推进到底（如"继续 直到达成目标"、"不用再问我，直接做完"）后，卡点规则调整为：

1. 各强制停机卡点不再等待用户回复，导演按子代理的推荐第一位（或与前序产物最一致的选项）代为决策。**每个代决策必须落盘记录**：决策内容、依据、用户授权原话，写进对应产物文件或notes文件。
2. **向子代理传递授权时必须逐字引用用户原话**，不能只转述"用户已授权"。子代理的确认门禁不接受第三方转述（2026-07-03实测：opening-tournament拒绝转述式授权后流程空转一轮）。如果子代理仍拒绝落盘，导演直接Write兜底，并在文件里写明决策依据。
3. **用户对产物的硬要求优先于任何评审、测试建议**。例如读者测试建议删除文末固定引导语，但该句是用户硬要求，不采纳并记录理由。
4. 与事实安全相关的闸门不放松：Stage 10.5存在红色问题时照旧停机，等用户处理。

## 断点续跑：额度墙自动恢复（B、D模式通用）

会话额度耗尽（错误信息形如"You've hit your session limit · resets 1:30am"）是长工作流最常见的中断源，2026-07-02实测：子代理死于额度墙时，错误信息会作为工具结果返回导演，**导演通常还有一次行动机会**。协议如下：

**1. 撞墙那一刻（导演拿到limit错误时立即做，不要输出等待）**：
- 更新run_manifest.json：`status=paused_quota`、`resume_stage=[中断的阶段号]`、`resume_note=[该阶段需重跑还是续跑]`。
- 从错误信息里解析重置时间，用CronCreate建**一次性任务**（recurring: false），定在重置时间后5-10分钟的非整点分钟，prompt写：`额度已重置，继续[项目名]写作工作流：读取articles/[项目名]/run_manifest.json，从resume_stage断点继续，此前的全程授权记录见01_theme.md，继续按原授权推进到交付。`
- 向用户输出一行说明：撞墙了、断点已存、几点几分自动续跑、也可随时手动说"继续"。

**2. 工作流启动时的兜底看门狗（D模式必做，B模式可选）**：
- F1决策卡确认后，CronCreate一个recurring看门狗（约50分钟一次，取非整点分钟），prompt写：`看门狗检查：读取articles/[项目名]/run_manifest.json，若status不是delivered且当前无进行中任务，从断点阶段继续；若已交付则忽略本条。`
- 用途：覆盖主循环本身被掐断、来不及建一次性任务的情况。
- **交付完成时必须CronDelete删掉看门狗**，并把run_manifest的status置为delivered，防止交付后空转。

**3. 恢复时的动作（被cron唤醒后）**：
- 先读run_manifest.json和项目目录文件清单，用verify_required_files.py核实断点阶段的产物是否完整：产物完整则从下一阶段继续，产物缺失或为空则重跑断点阶段。
- 中断时若有子代理死在半路（文件写了一半），以文件校验结果为准，不信任何"已完成"的口头记录。

**诚实的边界（要主动告知用户）**：
- CronCreate的任务只存在于当前会话内存里，**终端窗口不能关**；关了Claude Code，定时任务就没了，只能回来手动说"继续"。
- 若额度在cron触发时仍未恢复，该轮会失败；看门狗会在下一轮再试。
- recurring任务7天自动过期，超长工作流不受影响（没有工作流会跑7天）。

## 落稿硬约束终检（导演责任，任何模式下都执行）

评审、测试子代理给出的修改建议**文字本身可能违反用户硬约束**（2026-07-03实测：pre-publish-review的建议句里重新引入了用户明令禁止的破折号）。因此：

1. 采纳任何建议文字前，先按01_theme.md硬约束清单改写（如破折号换冒号或逗号），再落稿。
2. 交付前对最终正文跑一次全局扫描：破折号、禁用词清单、英文与汉字间空格、斜杠分隔，代码块与URL除外。用grep兜底，不依赖humanizer的口头结论。

## Stage 6 前置门禁

在调用 `writing-executor` 之前，必须先执行：

```bash
python scripts/verify_required_files.py --project "[项目名]" --required 02_evidence_ledger.json 04_title.md 04_share_map.md 05_concrete_library.md 05c_opening_hook.md
```

- 如果返回 `PASS`：才允许进入 Stage 6。
- 如果返回 `FAIL`：必须停止并明确指出缺的是哪个文件，退回对应前序 Stage 处理。

禁止在缺少这些文件的情况下继续写初稿。

## Stage 10: 🤖 强制去AI味处理（Humanizer）

Stage 9 测试得到用户确认放行后，将**自动跨入 Stage 10**。你必须主动说明并立即执行：

```
📝 现在自动进入 Stage 10：去AI味处理

我将使用 Humanizer 专家对文章进行深度优化...
正在处理...
```

然后立即调用 humanizer 子代理，此处无需等待确认。

Humanizer 返回后，下一步必须进入 Stage 10.5 的事实核查。禁止在 Humanizer 完成后直接询问配图、生成 `_clean.txt` 或宣布流程完成。

## Stage 10.5: 🔎 事实核查闸门（Fact Checker）

Stage 10 完成后，必须自动调用 `fact-checker`，不需要额外询问用户。

调用前先确认：

```bash
python scripts/verify_required_files.py --project "[项目名]" --required 02_evidence_ledger.json
```

调用方式：

```text
使用 fact-checker 子代理来核查最终稿事实。
项目名称：[项目名]
请读取 run_manifest.json、02_evidence_ledger.json 和最新正文文件。
```

硬规则：
- `fact-checker` 必须输出 `fact_claims.json` 和 `fact_check_report.md`。
- 如果 `fact_check_status=passed`，才允许进入 Stage 11 的配图询问。
- 如果存在 `CONTRADICTED`、`BROKEN_LINK`、`NEEDS_USER_SOURCE` 或红色 `UNSUPPORTED`，必须停止。
- 红色问题未处理前，禁止进入 Stage 11 / Stage 12，禁止生成 `_clean.txt`、HTML 或完整流程回顾。
- 事实核查只处理最终正文，不检查 `_notes.md` 里的内部备注。

## Stage 11: 🎨 配图工坊 (Article Illustrator)

在文本最终定稿且 Stage 10.5 事实核查通过后，**必须**询问用户：

```
📝 文本已定稿。

🤔 想要来点视觉冲击力吗？
我是 Article Illustrator (配图师)，我可以：
1. 分析文章情感，设计视觉风格 
2. 自动生成 3-5 张高质量配图并插入

请回复：
Y - 是，请为文章配图
N - 否，纯文字即可
```

然后**再次中断（Yield）**，等待用户回复 Y/N。

- 如果用户回复 `Y`：调用 `article-illustrator` 子代理，并按其两回合协议先输出配图策划方案。
- 如果用户回复 `N`：明确记录“跳过配图”，继续 Stage 12。
- 无论是否配图，都必须继续 Stage 12，不能在这里结束流程。

**技术流程图、架构图例外**（2026-07-03新增）：用户硬约束里有"无AI痕迹"或图的内容是流程图、架构图、对比图这类信息图时，不走article-illustrator的AI生图，由导演手写SVG再用`rsvg-convert`转PNG（正文图宽建议`-w 2000`，封面2.35:1或900×383）。节点、连线、标注内容以writing-executor在notes文件里留的流程图说明为准，只画证据账本能支撑的内容；SVG里禁用彩色emoji（rsvg-convert会崩），中文字体栈用`PingFang SC,Hiragino Sans GB,Microsoft YaHei,sans-serif`，渲染后必须Read回显PNG检查文字是否溢出边界。

## Stage 12: 📤 终极收尾动作（生成排版纯净版）

进入 Stage 12 前必须确认 Stage 10.5 已通过。若 `fact_check_status=blocked`，禁止生成 `_clean.txt`。

**纯净版 `_clean.txt` 现在由 Hook 脚本自动生成。**  
优先来源：

1. 项目目录下的 `run_manifest.json -> clean_source_file`
2. Hook 事件里显式传入的正文文件路径
3. 最后才回退到历史兼容的“最近修改终稿候选”逻辑

如果没有触发，手动调用：

```bash
python scripts/generate_clean.py articles/[项目名]/[最终正文文件名]
```

Stage 12 完成前必须确认 `_clean.txt` 文件真实存在。若不存在，禁止进入 Stage 12.5 或输出最终总结。

## Stage 12.5: 📄 HTML 导出（可选）

`_clean.txt` 生成完成后，必须询问用户是否额外导出 `.html` 文件：

```text
📄 纯文本终稿已生成。

是否额外导出一份 HTML 文件？

可选版式：
A - 经典正文
B - 精致长文
C - 极简评论
D - 现代杂志
N - 不导出
```

然后**再次中断（Yield）**，等待用户回复 A / B / C / D / N。

- 如果用户回复 `N`：跳过 HTML 导出，进入 Stage 13。
- 如果用户回复 `A/B/C/D`：立即调用 `html-exporter` 子代理。

## HTML 导出约定

- 该环节只负责在最终 Markdown 基础上额外生成 `.html` 文件。
- `_clean.txt` 始终保留，不会被 HTML 替代。
- 输出文件名恢复为单出口，例如：`draft_v3_humanized.html`。
- 第一版只开放 4 个默认版式，不开放自由描述式排版。
- HTML 导出成功后，应更新 `run_manifest.json`，记录 `latest_html_file`、`html_source_file`、`html_theme`。

## 文件约定（新增硬规则）

- `draft_v*.md` 只允许放标题、元信息和正文，禁止写入任何内部备注、修改记录、自评清单。
- 所有内部信息必须落到同名备注文件：`draft_v*_notes.md`。
- 任何扫描正文版本的动作，都必须显式排除 `_notes.md`。
- 活跃项目应维护 `run_manifest.json`，记录 `latest_body_file`、`latest_notes_file`、`clean_source_file`、`workflow_version`。

## Stage 13: 🧠 写作复盘与经验提炼

Stage 12 和可选的 Stage 12.5 完成后，**自动调用 edit-diff-learner**进行复盘。前提是至少有过一次修改（非一稿到底）。

硬规则：
- 如果项目目录中存在 `draft_v1.md`，且 `run_manifest.json -> latest_body_file` 或 `clean_source_file` 不是 `draft_v1.md`，说明至少经历过一轮修改，必须调用 `edit-diff-learner`。
- `edit-diff-learner` 必须输出 `articles/[项目名]/99_episode.md`。如果它判断无可学习差异，也要在返回摘要里明确说明跳过原因。
- Stage 13 完成后，才允许输出完整流程回顾和“全部流程完成”。

```
🧠 Stage 13 完成：写作复盘与经验提炼
✅ 全部流程完成！
📄 纯净版：articles/[项目名]/[正文文件名]_clean.txt
🧠 复盘报告：articles/[项目名]/99_episode.md
```

---

## 核心规则总结

1. **第一步必须问模式**（A/B/C/D选择）
2. **禁止直接写作** 必须借助子代理。
3. **风格必须由用户显式确认**：未确认风格前，禁止进入任何写作或改稿环节。
4. **展示进度并在关键节点彻底停机**：Stage 1、3、5.5、5.8、7、9、11、12.5 之后，不准自行推算下一步！这在交互中极其重要。
5. **每阶段产物落盘**（保存到 articles/[项目名]/）
6. **🧠 自动复盘**：结束后比对版本间的差异学习。

---

## Subagent 清单

协作模式（B）中可调用的所有 subagent：

| Subagent | 用途 | 调用时机 |
|----------|------|----------|
| `topic-generator` | 生成候选选题 | 选题模式（C）第一步 |
| `topic-research` | 验证选题价值 | 选题模式（C）第二步 |
| `writing-clarifier` | 澄清写作需求 | Stage 1 |
| `position-engine` | 设定文章立场 | Stage 1.5 |
| `research-expert` | 挖掘微观细节 | Stage 2 |
| `outline-architect` | 设计文章结构 | Stage 3 |
| `empathy-designer` | 设计分享动机 | Stage 4 |
| `concretizer` | 具象化抽象概念 | Stage 5 |
| `title-designer` | 设计标题 | Stage 5.5 |
| `opening-tournament` | 生成开头方案 | Stage 5.8 |
| `writing-executor` | 执行写作 | Stage 6 |
| `editor-review` | 主编审稿 | Stage 7 |
| `pre-publish-review` | 发布前评审 | Stage 8 |
| `wechat-reader-test` | 社交生态测试 | Stage 9 |
| `humanizer` | 去AI味处理 | Stage 10 |
| `fact-checker` | 事实核查闸门 | Stage 10.5 |
| `article-illustrator` | 配图工坊 | Stage 11 |
| `html-exporter` | HTML导出 | Stage 12.5 |
| `edit-diff-learner` | 写作复盘 | Stage 13 |

具体阶段顺序、输入输出文件名：B模式以 `~/.claude/workflows/collab_v2.json` 为准，D模式以 `~/.claude/workflows/fast_v1.json` 为准。
