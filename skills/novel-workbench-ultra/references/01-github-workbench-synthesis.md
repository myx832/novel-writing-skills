# GitHub 开源 AI 小说工作台优缺点拆解与终极融合矩阵

> 说明：以下项目均来自 2026 年 12 月公开检索核实的真实 GitHub 仓库特性摘要，不包含任何虚构仓库或未核实数据。我们不盲目照搬任一项目的全部臃肿设计，而是**取长补短，提炼出对写作质量、长线稳态与可进化性影响最大的核心机制**。

---

## 一、 开源项目优点 × 短板对照表

| 项目 | 核心亮点（我们吸收什么） | 常见短板（我们怎么补齐/进化） |
| :--- | :--- | :--- |
| **`zhehenmiao/fanqie-novel-studio`** | 番茄专属定位、Local-first 数据隔离、四层防吃书记忆、活人感雷达、双 Agent 最小权限、人工确认门禁（HITL）、网感/Meme 联动 | 偏桌面端固定 UI 工作流；缺少按不同大模型特性差异化调教与自动进化闭环 → **补齐 9 模型专属档案 + `evolve_skill.py`** |
| **`zenstory-ai/zenstory` & `oh-story`** | 模块化技能路由（扫榜/拆文/长短篇/去 AI `/story-deslop`）、作者记忆画像（`author_memory`）、双轨 Token 预算管理 | 容易停留在规则堆叠，缺少对抗式毒舌盲读和句长爆发力（Burstiness）量化检测 → **补齐 `novel_radar.py` + 四视角对抗审稿** |
| **`lingfengQAQ/webnovel-writer`** | 百万字防遗忘/防幻觉/断更无损恢复、Runtime Contract 写前契约、确定性质量门禁（未过阈值禁入库） | 对文学/商业“脑洞吸引度、成瘾钩子”的正面构造方法相对偏工程化 → **补齐脑洞锻造法与番茄 L3–L5 情绪多巴胺曲线** |
| **`CalWade/novelforge`** | 磁盘即记忆（Filesystem-as-Memory）、三层账本（Status Card + Hook Keeper + Resource Ledger）、半对抗辩论审稿（`AISlopGuard` + `CharacterGuard`） | 英文通用语境设计，缺少中文网文竖屏滑读节奏、中式潜台词及番茄/起点差异 → **全面本土化为中文网文三层去 AI + 活人感 12 法则** |
| **`xiamuceer-j/MuMuAINovel`** | 多模型切换（OpenAI/Claude/Gemini/DeepSeek 等）、人物关系图谱、伏笔追踪、力量/等级体系、多维量化评分、MCP 扩展 | 多模型只是“换 API 接口”，没有为每个模型定制反通病 Prompt 与异构分工路由 → **升级为 9 模型特性档案 + 跨模型异构流水线** |
| **`ExplosiveCoderflome/AI-Novel-Writing-Assistant`** | 自动导演规划托管、改动先预览、绝对保护作者手写内容不被覆盖 | 托管感过强时容易产出“工整平庸的及格线爽文” → **加入“反平庸枪毙法”：写前先否决第一反应套路** |
| **`linnnn89/novel-agent-workbench`** | Draft-to-Canon 物理隔离门禁（草稿确认后才晋升正典）、审稿与改写分离 | 缺乏跨章错误自动聚类和规则反哺进化 → **补齐 `candidate → active → retired` 自进化生命周期** |
| **`HuangLeijiana/novel-agent`** | 全链路专业角色分工（话题/架构/角色/规划/执笔/编辑/连续性/读者模拟器/审稿/精炼/记忆/主控） | 12 角色全开在日常写作中 Token 浪费且拖慢节奏 → **收敛为“写手 1 + 门禁 4 + 按需专家 3”的轻量高能编队** |
| **`Jackeyhate9/StoryMemory-Studio` & `YangLiu68/NovelForge`** | 结构化事实提取、证据锚点、时间线冲突与穿帮自动审计 | 过度审计有时会把小说逼成“动作分解说明书” → **引入本仓库 `pan-east-asia-horror-craft` v3.0 反微操铁律，只查毁逻辑大穿帮** |
| **`yilujian/easy-writing` & `ATboy-web/AI_NovelWriter` & `Nigh/show-me-the-story` & `KazKozDev/NovelGenerator` & `xiaofeng-928/chinese-longnovel-skill`** | 本地纯文本/SQLite 自由度、世界线分支、轻量 `SKILL.md` 插件生态、因果规划与场景交接、`MEMORY.md` 双层记忆 | 缺少统一的量化质检脚本、动态黑名单库与长期实测模型评分 → **全部整合进 `memory/` + `scripts/` 零依赖工具包** |

---

## 二、 我们新增的四项“降维打击级”原创升级

这四项是绝大部分现有 GitHub 开源工作台仍未做透的盲区：

1. **Per-Model 专属反通病调教 + 异构对抗路由**
   - 告别“同一份万金油 Prompt 喂给所有模型”。Claude 的冷感、Gemini 的上帝视角发癫、GPT 的爹味说教、DeepSeek 的申论匠气、Qwen 的播音腔、Kimi 的长文回声、GLM 的干瘪报告体、Grok 的玩梗失焦、本地小模型的复读崩格式——**逐一精准下药**，并把不同模型分配给它最擅长的工位。
2. **三层去 AI × 正向“活人感”工程**
   - 市面上 90% 的 `/deslop` 只会删禁用词（只治表层 AI 味）。本技能同时剿灭 **AI 味（词句）、AI 感（节拍器/算命先生/全员同声/按需开关设定）、AI 套路（陈年网文模板+默认反转）**，并用 **12 条正向活人感构造法** 把角色写得有私心、有瑕疵、有呼吸。
3. **第 0 条滑读律 × 番茄 L3–L5 脑洞与成瘾引擎**
   - 专门解决了“为了过穿帮审计把小说写成拧瓶盖说明书”的次生灾害！先保证单手刷手机顺滑发瘾，再守住硬逻辑大底线。
4. **真正的自进化闭环（零外部框架依赖）**
   - 不再是静态 Markdown 死文档。通过 `evolve_skill.py` + `evolution_ledger.jsonl` + `anti_patterns_dynamic.json` + `model_scores.json`，实现**真实踩坑→聚类→候选验证→升格入库→动态脚本拦截→过时规则淘汰**，并且自带 Token 预算控制，越进化越精准、绝不越来越臃肿。

---

## 三、 本工作台的“极简最强”文件哲学

- **Filesystem-as-Memory**：所有记忆、台账、进化规则均采用人类可直接阅读与 `git diff` 审计的 Markdown / JSON / JSONL，不锁死任何黑盒云端数据库。
- **零重型依赖**：核心质检脚本 `novel_radar.py` 与进化脚本 `evolve_skill.py` 仅用 Python 3 标准库，无论你在 Antigravity、Claude Code、Codex、Cursor 还是纯终端环境都能直接跑。
- **绝对隔离**：每个小说项目各自维护书级台账（`AGENTS.md` / 状态卡 / 伏笔池），通用技能只沉淀**可跨书迁移的规律**，绝不串书污染。
