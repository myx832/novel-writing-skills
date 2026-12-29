---
name: novel-workbench-ultra
description: 融合 GitHub 主流开源 AI 小说工作台优点并深度重构的自进化网文工作台总控技能（v2.0）。包含【深度生成 × 中度拆解 × 表层表达】三层引擎、【遇盲必搜 → 平台拆书 → 写完反哺】主动学习闭环、支撑 300 万字+ 的本地 SQLite FTS5 十二维超持久记忆引擎（memory_engine.py）、番茄 L3/L4/L5 脑洞与成瘾闭环、9 大主流模型专属调教与异构路由、三层去 AI + 活人感 12 法则、全维雷达 脚本（novel_radar.py）及自进化引擎（evolve_skill.py）。
---

# 终极自进化 AI 小说工作台技能（novel-workbench-ultra v2.0）

> **v2.0 核心重构说明（治本，不治标）**：
> v1.0 只做透了“表层词句、平面台账和轻量记录”。v2.0 彻底补齐三大命脉：
> 1. **深度生成 → 中度拆解 → 表层表达** 三层引擎（先长灵魂和 7 拍结构，最后才打磨词句）；
> 2. **遇盲必搜 → 平台拆书/差评避雷 → 写完验证 → 沉淀进 `knowledge_base.jsonl`** 的主动搜学进化闭环；
> 3. **支撑 300 万–1,000 万字** 的本地 SQLite + FTS5 `trigram` **十二维超持久记忆与动态装配引擎**（`scripts/memory_engine.py`）。

---

## 一、 最高裁决顺序（冲突时按此执行）

1. **当前用户指令** 与 **目标作品自身的 `AGENTS.md` / 宪章 / 已锁设定**（绝不越权覆盖已有独立项目的本地规则）。
2. **已定稿正文里的既成事实（L0 SQLite / 定稿文件）** > 双时态事实表 > 摘要 > 大纲计划 > 角色误信/猜测。
3. **三层诊断铁律**：一章不好看，先查**深层**（Want/Need/Lie/Wound、涌现冲突、读者心智），再查**中层**（7 拍力学、信息差、情绪波峰），最后才改**表层**（词句、段长、禁词）。
4. **第 0 条滑读铁律**：躺床单手刷手机，任何一句让人停下来费脑、回读第二遍或闻出“AI 在走流程”的句子，都是废句。

> **协作定位**：可独立运作，也可作为总控路由协同仓库既有专项技能（`webnovel-craft-master`、`novel-state-manager`、`webnovel-plot-auditor`、`webnovel-anti-ai-craft`、`fanqie-suspense-playbook`、`pan-east-asia-horror-craft`、`chinese-novelist`、`fanqie-serial-workflow`、`fanqie-novel-publisher`）。

---

## 二、 模块路由表（双轨 Token 预算 · 按需加载）

| 你现在要做什么 | 必读核心模块 | 配套引擎/模板 |
| :--- | :--- | :--- |
| **写不好/像拼积木/想把骨头写狠** | [三层引擎：深度生成×中度拆解×表层表达](references/07-three-layer-generation.md) | [单章施工卡](templates/chapter-design-card.md) |
| **遇不懂行业/卡桥段/开新书查风向与差评** | [遇盲必搜 · 平台拆书 · 写完反哺协议](references/08-research-learn-evolve.md) | `scripts/evolve_skill.py search-kb / log-research` |
| **长篇连载（50万–300万字+）防失忆/查因果波及** | [300万字+ 十二维超持久记忆架构](references/09-mega-memory-architecture.md) | `scripts/memory_engine.py` |
| **开新书/造高概念脑洞/冲番茄 L4–L5** | [番茄 L3–L5 标准、脑洞引擎与成瘾闭环](references/02-fanqie-l3-l5-craft.md) | [冻结上下文包](templates/context-pack-template.md) |
| **切模型/调 Prompt/异构分工审稿** | [9 大主流模型专属调教与异构路由](references/03-model-optimization-profiles.md) | `scripts/evolve_skill.py export-digest` |
| **去 AI 味 / 除 AI 感 / 破套路 / 活人感** | [三层去 AI 工程与活人感 12 法则](references/04-anti-ai-and-living-human.md) | `scripts/novel_radar.py` |
| **多代理最小权限对抗审稿** | [四层记忆与多角色流水线](references/05-memory-and-multi-agent.md) | [对抗审稿委托模板](templates/adversarial-review-prompt.md) |
| **复盘进化 / 规则升格与淘汰** | [自进化引擎协议](references/06-self-evolution-protocol.md) | `scripts/evolve_skill.py` |
| **了解开源工作台借鉴与取舍** | [GitHub 工作台优缺点融合矩阵](references/01-github-workbench-synthesis.md) | — |

---

## 三、 标准生产闭环（七步闭环 · 含搜学与 300 万字记忆引擎）

### Step 0：模型校准 & 主动搜学触发判定
1. 识别执笔模型，加载 [模型专属调教](references/03-model-optimization-profiles.md) 的对应补丁 + `evolve_skill.py export-digest --model <模型> --genre <题材>`。
2. **检查 6 大搜学触发条件**（详看 [08-research-learn-evolve.md](references/08-research-learn-evolve.md)）：
   - 开新书/定题材 → 查近 7–30 天榜单风向与**书评区差评毒点**；
   - 涉及不熟行业/地域/民俗/理化 → 先 `evolve_skill.py search-kb`，本地无货立刻联网搜一手规程/一线帖子；
   - 具体桥段卡壳 → 去对应平台拆解同类高分片段的**中层骨架与信息差**（严禁抄壳抄句！）。
   - 无联网能力时诚实标注限制，严禁编造实时榜单。

### Step 1：300 万字记忆库精准装配（Pre-Flight Memory Recall）
单书已建 `novel_memory.db` 时，直接秒级动态召回（预算受控，哪怕全书 300 万字也稳在黄金注意力区）：
```bash
python3 <SKILL_DIR>/scripts/memory_engine.py assemble-context \
  --db <本书目录>/data/novel_memory.db --chapter <X> \
  --entities "角色A,角色B" --location "地点" --keywords "远古伏笔关键词" --budget-chars 6000
```
自动装配：L3 大卷圣经 + L2 近期弧摘要 + L1 最近 5 章节奏/收尾轨与最近 3 章差量 + 上一章末尾原文 + 读者心智快照 + 出场角色深层心理/声线/认知边界 + 有向不对称关系网 + 空间摆件与通勤 + 物品物理状态 + 活跃/逾期伏笔承诺 + 刻意留白禁区 + **FTS5 跨卷原文精确召回**。

*(若是轻短篇或未建库的旧项目，则按 [冻结上下文包模板](templates/context-pack-template.md) 人工组装。)*

### Step 2：深层 × 中度施工（严禁跳级直接写！）
按 [三层创作引擎](references/07-three-layer-generation.md) 推进：
1. **深度核反应**：确认出场各人此刻的 `Want/Need/Lie/Wound` 与私心；确认外部仗与内部仗；枪毙第一反应平庸走法。
2. **中度 7 拍拆解**：关键重场走完 `处境挂钩 → 显性目的 → 阻力对撞 → 升级试探 → 误判/两难 → 不可逆极性翻转 → 残响接力钩`；**入口和出口极性相同的废戏直接砍掉**。
3. **检查防节拍器**：对照记忆库输出的前 5 章节奏，禁止连续 3 章同收尾、连续 5 章同情绪档位。

### Step 3：表层执笔（活人感 + 滑读律 + 80/20 冰山）
- 开篇贴脸进戏，禁日历报时与天气抒情；
- 搜来的专业知识 80% 锁后台防穿帮，最多 20% 化作自然细节与行话；
- 动作写清结果画面即止，删光微操说明书和敲黑板解说；
- **刻意制造长短句起伏**，手机一屏清爽呼吸。

### Step 4：全维雷达 + 异构对抗盲读（双轨门禁）
1. 运行量化雷达：
   ```bash
   python3 <SKILL_DIR>/scripts/novel_radar.py <草稿路径> --model <模型名>
   ```
2. 派发四视角对抗审稿（优先异构家族模型 / `novel-reader-review`）：毒舌黑粉盲读、AI 味与套路猎手、带反微操紧箍咒的穿帮守卫、番茄 L4+ 责编。
3. 被指出“像在走流程/好猜/角色假”时，**必须回中层或深层重做**，严禁只换同义词交差！

### Step 5：确认入典 & 十二维原子回写
1. 通过门禁（或作者拍板）后晋升正式章节，绝对保护手写内容不被覆盖。
2. 运行 `memory_engine.py` 原子入库：`ingest-chapter` + 更新变化了的 `entities/facts/relations/threads/events/objects/reader_state/motifs`；每 10–20 章滚存一条 `L2` 弧摘要，每卷滚存一条 `L3` 大卷圣经；定期跑 `memory_engine.py audit`。
3. 需修改已定稿旧章时，先跑 `memory_engine.py impact --event-id <ID>` 做 **BFS 因果波及面分析**！

### Step 6：双向进化反哺（让技能真正越用越强）
1. **缺陷/套路/模型进化**：
   - `evolve_skill.py record`（聚类同类根因，满 `hits>=2` 提示 `promote`）
   - `evolve_skill.py add-pattern`（新抓到的 AI 味立即入动态词库，雷达即刻拦截）
   - `evolve_skill.py score-model`（累积各模型真实战绩）
2. **搜学知识沉淀**：
   - 凡经外部检索+正文实测有效的行业常识、桥段骨架与读者避雷，立即 `evolve_skill.py log-research --verified` 写入 `memory/knowledge_base.jsonl`，下次直接召回复用！
3. **周期体检**：每 3–5 章跑 `evolve_skill.py status` 与 `memory_engine.py audit`，清理过时规则与误报词。

---

## 四、 同步与权限边界

- 将本目录完整复制到你的 Agent 技能目录即可（如 `~/.claude/skills/`、`~/.codex/skills/`、`~/.gemini/config/skills/` 或项目 `.agents/skills/`），保持相对路径完整。
- 单书 SQLite 数据库 `data/novel_memory.db` **永远跟书走、严格隔离**，严禁多书混库或把单书剧透污染进通用技能。
- 审查任务只出报告不擅改正文；创作/改稿任务一次做到位并如实区分「实测验证」「审稿判断」「未联网限制」。
