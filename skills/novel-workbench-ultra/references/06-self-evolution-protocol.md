# 自进化引擎协议（Self-Evolution Protocol）

> 灵感来源：2025–2026 Agent Skill 自我进化范式（`Execute → Trace → Reflect → Mutate Markdown/Rules → Validate Gate`）与本仓库实战反哺闭环。
> 目标：**让这套技能不是越写越僵硬的死说明书，而是每写完几章、每抓到一个真实漏洞、每试过一个新模型，就变得更懂你、更狠辣、更精准——同时严防“越积越胖 / 单次噪音污染 / 跨书串味”。**

---

## 一、 进化飞轮（5 步闭环）

```text
写章/审稿/读者反馈
   ↓  (抓到真实缺陷、新AI味、高光好评或模型漂移)
[1] Record 采集（写入 evolution_ledger.jsonl / model_scores.json）
   ↓
[2] Cluster 聚类（脚本自动统计同类 root_cause 出现频次）
   ↓
[3] Validate 门禁（检查：是否可跨书迁移？是不是可检验动作而非空泛提醒？）
   ↓
[4] Promote 升格（candidate → active；新词/正则入 anti_patterns_dynamic.json，雷达即刻生效！）
   ↓
[5] Digest 裁剪 & Retire 淘汰（按模型+题材导出精简补丁，严守 Token 预算；误报/过时规则一键淘汰）
```

---

## 二、 规则生命周期与防污染安全锁

| 状态 | 含义 | 谁能写 | 是否自动注入写前补丁 |
| :--- | :--- | :--- | :--- |
| **`candidate`（候选）** | 刚发现 1 次的缺陷规律或新偏好 | 自动记录（`evolve_skill.py record`） | 否（仅在 `status` 中展示，同类满 ≥ 2 次时亮灯提示升格） |
| **`active`（正式生效）** | 跨 ≥ 2 处验证、或经作者显式确认的高价值通用规律 | 作者确认 / `promote` | **是**（按模型和题材精确匹配导出） |
| **`retired`（已淘汰）** | 导致过度防御（如微操说明书）、频繁误报或模型升级后已不再触发 | `retire` | 否（保留审计记录，防未来重复踩坑） |

### 四道硬安全锁（缺一不可）
1. **防跨书串味锁**：书内专有人物名、地名、世界观铁律、特定格式要求只写入该书自己的 `AGENTS.md` 或 `author_profile.md` 的书级备忘，**严禁**塞进通用 `evolution_ledger.jsonl` 或 `SKILL.md`！
2. **防空泛口号锁**：拒绝“以后写得更生动一点”“注意不要有AI味”这类废话规则。每条升格规则必须写成**可检验的具体动作**（例：“写前标注前 2 章收尾方式，连续 3 章禁止全用危机定格”）。
3. **防膨胀预算锁**：`export-digest` 默认限制注入字符预算（**最多 8 条 active 规则，总计 ≤ 900 字**），优先输出匹配当前 `--model`、`--genre` 且权重最高（`hits` 更多、更新时间更近）的规则；超过上限时提醒合并同类项或淘汰旧规则。
4. **防误杀回退锁**：`anti_patterns_dynamic.json` 中任何动态拦截词若在正常好文里连续触发误报，立即执行 `evolve_skill.py retire-pattern` 降权移除，绝不因为脚本误报逼作者改坏好句子！

---

## 三、 `evolve_skill.py` 全功能速查

```bash
# 查看进化总览（版本、候选/生效/淘汰规则数、待升格聚类提醒、动态词数、模型战绩）
python3 scripts/evolve_skill.py status

# 录入一次真实审稿/盲读/改稿发现（同类根因出现>=2次会自动提醒升格）
python3 scripts/evolve_skill.py record \
  --model gemini \
  --genre 都市脑洞 \
  --category ai_feel \
  --symptom "章尾突然切出上帝视角预告‘此刻他还不知道更大危机将至’" \
  --root-cause "未锁死限深视角且章尾模板化" \
  --rule "Gemini写章强制删去‘此刻谁也不知道/更大的危机正在逼近’类全知预告" \
  --source "书A第05章"

# 将已确认的候选规则升格为正式生效（支持传 rule_id）
python3 scripts/evolve_skill.py promote <RULE_ID>

# 淘汰过时/误报/过度防御的规则
python3 scripts/evolve_skill.py retire <RULE_ID> --reason "已改用新写法/误报率高"

# 添加新抓到的 AI 味词/套路正则（novel_radar.py 下次运行立即生效）
python3 scripts/evolve_skill.py add-pattern \
  --kind blacklist \
  --pattern "眼神中闪过一丝不易察觉" \
  --note "高频翻译腔贴纸" \
  --source "第03章盲读"

# 停用某条引起误报的动态拦截词
python3 scripts/evolve_skill.py retire-pattern "眼神中闪过一丝不易察觉" --reason "特定语境需保留"

# 记录模型实测表现得分（prose / outline / audit / deslop / brainhole）
python3 scripts/evolve_skill.py score-model \
  --model deepseek \
  --task prose \
  --score 8.6 \
  --note "市井对白很地道，注意压制四字形容词叠用"

# 导出当前模型+题材的精简进化补丁（直接粘贴给执笔模型！）
python3 scripts/evolve_skill.py export-digest --model deepseek --genre 都市悬疑 --limit 8

# 搜学闭环：写前查本地沉淀知识；搜完并验证有效后反哺入库！
python3 scripts/evolve_skill.py search-kb --query "急诊"
python3 scripts/evolve_skill.py log-research \
  --topic "急诊夜班抢救" --platform "知乎/一线规程" --domain "现代医疗" \
  --facts "按生命体征分级非先来后到" --pattern "吵闹排队骤切冷硬短句抢救" \
  --pitfalls "禁边抢救边深情聊天" --source "第04章实测" --verified
python3 scripts/evolve_skill.py retire-kb KB-003 --reason "政策变动已过期"
```

---

## 四、 什么时候触发自动进化复盘？

- **即时触发**：每当用户吐槽“这章 AI 味好重 / 读不下去 / 太套路 / 又穿帮了”，修完稿立刻 `record` 1 条真实缺陷 + 必要时 `add-pattern`。
- **定期触发**：每连续完成 **3–5 章** 或每完成 **1 卷/1 个大副本**，跑一次 `evolve_skill.py status`，检查：
  1. 有没有 `hits ≥ 2` 的高频候选规则该 `promote`？
  2. 哪类旧规则长期没用或害正文变僵硬了，该 `retire`？
  3. 哪个模型在本书实际表现最好，要不要调整“执笔 / 审稿”异构路由？
  4. `author_profile.md` 是否需要补录作者新确认的文风偏好（比如更偏快节奏还是冷白描、喜欢哪类收尾余韵）？

---

## 五、 可选：核心 `SKILL.md` 与参考文档的大版本迭代门槛

- 日常进化只写 `memory/`（`evolution_ledger.jsonl`、`anti_patterns_dynamic.json`、`model_scores.json`、`author_profile.md`），**零风险、可随时 diff 回滚**。
- 当 `memory/` 中积累了 ≥ 5 条跨书高价值 `active` 规律、或发现了明显更优的新模型特性/平台风向变化时，由主 Agent 向作者提议升级 `references/` 或 `SKILL.md` 核心正文，获批后升级版本号并同步三端。
