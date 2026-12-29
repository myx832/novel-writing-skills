# 300 万字+ 十二维超持久记忆本体与四级金字塔引擎

> **核心自省**：几份平面 Markdown 文件（`01_状态卡.md` + `02_伏笔账本.md`）最多扛 **15–30 万字**。写到 100 万–300 万字（约 400–1,500 章）时，平面台账必然彻底失控：伏笔文件炸成八万字塞爆上下文、旧章细节被摘要压丢、角色越写越同声、因果网断成一地碎玻璃、读者契约欠账半年没人管！
>
> 本架构用 **零依赖本地 SQLite 3.54+（原生 FTS5 `trigram` 中文全文索引 + 关系图谱 + 因果 DAG + 双时态覆盖）**，实现 **存 300 万–1,000 万字不爆上下文、毫秒级精准捞出 1,000 章前的一句原话、改一章秒算全书波及面**。

---

## 一、 真正的长篇超持久记忆：12 维本体（远不止“伏笔和伤势”）

| 维度 | 存在哪张表 | 真正解决什么百万字级致命痛点 |
| :--- | :--- | :--- |
| **1. 双时态硬事实与设定原子** | `facts` | 严格区分 `CANON_FACT`(既成铁律) / `CHARACTER_BELIEF`(角色误信) / `READER_KNOWN`(读者已知) / `AUTHOR_SECRET`(作者底牌) / `RETRACTED`(已推翻)；记录**生效章号 + 失效章号 + 故事内时间**，解决“设定随卷演变而不自相矛盾” |
| **2. 人物深层心理与声线档案** | `entities` | 不只记位置和伤势！同时锁死：**Want/Need/Lie/Wound（深层动机与旧伤）**、**认知边界（他知道什么 & 不知道什么）**、**声线指纹（句长/用词域/回避习惯）**、**经济阶层/作息习惯/弧光阶段**——防写到 800 章全员失忆同声！ |
| **3. 有向不对称关系动态图** | `relations` | **A 对 B ≠ B 对 A！** 单独存信任度、猜忌度、亏欠/把柄、公开关系、**私下真实态度**、未言明冲突与最后转折章号——支撑 300 万字复杂人情暗战 |
| **4. 伏笔 × 读者承诺双轨池** | `threads` | 不仅管 `foreshadow`(伏笔)，还强制管 **`promise`(读者契约承诺)**、`subplot`(支线)、`red_herring`(红鲱鱼)、`motif_seed`(可语义重定义的早年闲笔)！带埋设章、最近推进章、**预期回收窗口**，逾期自动报警！ |
| **5. 因果事件 DAG（有向无环图）** | `events` | 每个关键事件记录 `triggers_json`（被哪件旧事触发）、参与者、结果(`success`/`fail`/`unresolved`)、**谁亲眼见到 / 谁听转述 / 谁猜错**、留下的不可逆后果。**改旧章时直接 BFS 图遍历算出全书受影响章节！** |
| **6. 双时态精确时间线** | `chapters` + `events` | 同时存**章节叙事序**与**故事内精确日历/星期/时段/季节**，插叙、倒叙、并行双线、跨午夜倒计时零打架 |
| **7. 物品与经济全生命周期** | `objects` | 原件/副本、物理状态（完好/损坏/屏蔽/广播/已毁）、当前持有人、位置、历次易手轨迹、**单价/购买力备注**——防“已毁道具复活”与“第 500 章通货崩坏” |
| **8. 空间拓扑与通勤耗时** | `locations` | 固定地点的真实摆件、门窗结构、出入口、控制权、**与邻近地点的真实通勤耗时**——防 2 秒瞬移与同一间屋门窗左右打架 |
| **9. 读者心智状态快照** | `reader_state` | 截至当前章：读者以为谁是好人？读者猜到哪层真相？读者憋着哪口气没吐出来？最近刚被吊起了什么新胃口？——**写给活人读者看，而不是写给冷冰冰的数据库看！** |
| **10. 母题、意象与桥段指纹** | `motifs` | 区分**有意回声**（宿命呼应）与**无意复读**（敲门声/失忆桥段/同一打脸套路跨 100 章炒冷饭），追踪跨度与上次出现章号 |
| **11. 刻意留白与作者未决定区** | `open_gaps` | 显式标注哪些谜团和设定“刻意未定/待后卷揭晓”，防止模型在写第 400 章时自作聪明瞎填坑把大结局底牌提前烧穿！ |
| **12. 情绪档位、冲突类型与收尾轨迹** | `chapters` | 逐章记录 `emotion_gear`（压/拧/爆/喘）、`conflict_type`、`ending_type`、`tension_score`、`pov`——跨 100 章自动报警“审美疲劳/连续同质化/节拍器收尾”！ |

---

## 二、 四级金字塔压缩记忆（300 万字永远稳定在 ~15k 字精确上下文！）

```text
L3 大卷圣经 (每 ~100 章 / 1 卷 → ~500 字不可逆变局与跨卷悬念)
    ↑ 滚存压缩 (300 万字 = 12 卷 ≈ 6,000 字！)
L2 剧情弧/小卷摘要 (每 10–20 章 → ~400 字因果转折与关系变迁)
    ↑ 滚存压缩 (只加载当前卷最近 3–5 弧 ≈ 2,000 字！)
L1 单章事件卡与状态差量 (每章 ~150 字，永远保留结构化索引)
    ↑ 实时入库 (只加载最近 3 章 L1 + 上一章末尾原文 ≈ 1,500 字！)
L0 原始章节正文全库 (SQLite chunks + FTS5 trigram 中文全文索引)
    ↳ 300 万字永不丢一字！写第 1,100 章时仍能在毫秒内把第 12 章的一句闲话原话精准捞出来！
```

**为什么这比“把整本书塞给 2M 上下文模型”强得多？**
1. 即使有百万 Token 窗口，*Lost in the Middle*（中间注意力严重塌陷）和超高 Token 成本依然无解；
2. 四级金字塔 + 12 维实体/因果精确召回，**既不遗忘远古一字原话，又把写前上下文稳定锁死在黄金注意力区（8k–20k 字以内）**，无论 Claude、DeepSeek、Gemini 还是本地 32B 模型都能稳写 300 万字不崩！

---

## 三、 `scripts/memory_engine.py` 实操速查

> 数据库建议放在**每本书自己的目录下**（例如 `novel-xxx/data/novel_memory.db`），**绝对禁止多本书共用一个库！**

```bash
DB="某本书目录/data/novel_memory.db"
ME=".agents/skills/novel-workbench-ultra/scripts/memory_engine.py"

# 1. 初始化 300 万字级记忆库
python3 "$ME" init --db "$DB" --title "书名"

# 2. 导入已定稿章节正文（自动分块写入 FTS5 中文全文索引 + 节奏/情绪轨迹）
python3 "$ME" ingest-chapter --db "$DB" --chapter 12 --file "chapters/第12章.txt" \
  --title "门缝催缴单" --volume 1 --arc 1 --story-time "2026-10-14 21:30 周三" \
  --pov "林默" --emotion "压" --conflict "日常异化" --ending "半句反常话" --tension 7 \
  --delta "发现死去堂哥名下的催缴单，对门老太透露半夜水表狂转与绿棉鞋"

# 3. 写入 12 维深度结构化记忆（支持角色/事实/不对称关系/伏笔承诺/因果事件/物品/地点/摘要/读者心智/母题/留白）
python3 "$ME" put-entity --db "$DB" --id "linmo" --name "林默" --role "protagonist" \
  --want "查清堂哥死前欠下的黑账" --need "承认自己一直在逃避旧债" \
  --lie "只信白纸黑字不信活人" --wound "三年前替堂哥担保差点倾家荡产" \
  --voice "短句偏冷、先算账后发火、习惯打量门窗和水电表" --knows "堂哥已火化；水费单墨未干" \
  --not-knows "对门老太其实认识当年的催收头子" --chapter 12

python3 "$ME" put-fact --db "$DB" --topic "堂哥死亡" --content "林默堂哥林远三年前确已在城南殡仪馆火化" \
  --truth-level CANON_FACT --valid-from 12 --source-ch 12

python3 "$ME" put-relation --db "$DB" --src "linmo" --dst "old_lady" \
  --public-label "对门邻居" --trust 2 --suspicion 6 --leverage "她见过半夜水表异状" \
  --note "嘴上敷衍，心里怀疑她藏了鞋子的事" --chapter 12

python3 "$ME" put-thread --db "$DB" --id "TH-001" --kind "foreshadow" \
  --title "鞋尖朝里的绿棉鞋" --summary "沾新鲜黄泥，摆在邻居家门外且鞋尖朝屋里" \
  --planted-ch 12 --due-ch 22 --priority 8

python3 "$ME" put-event --db "$DB" --id "EV-012" --chapter 12 --story-time "2026-10-14 21:30" \
  --summary "林默收到已故堂哥水费单并看见绿棉鞋" --participants "林默,对门老太" \
  --outcome "unresolved" --witnesses "林默(亲眼),对门老太(只知鞋臭)" --consequences "决定明早查物业水表底账"

python3 "$ME" put-object --db "$DB" --id "OBJ-001" --name "墨未干的水费催缴单" \
  --kind "原件" --state "完好" --holder "林默" --location "林默裤兜" --chapter 12

python3 "$ME" put-location --db "$DB" --id "LOC-001" --name "林默出租屋402楼道" \
  --fixtures "声控灯接触不良、绿漆防盗门、走廊尽头水表箱" --travel-notes "步行至小区物业8分钟" --chapter 12

python3 "$ME" put-reader-state --db "$DB" --chapter 12 \
  --believes "以为堂哥可能没死或有人冒名" --wants "立刻拆穿谁半夜放的鞋" \
  --owed-payoff "到底谁在偷用402的水"

python3 "$ME" put-summary --db "$DB" --level L2 --volume 1 --arc 1 --range "1-15" \
  --content "卷一弧一核心转折摘要（压至400字内）"

python3 "$ME" put-motif --db "$DB" --name "鞋尖方向" --kind "intentional_echo" \
  --chapter 12 --note "暗示来者未离屋或倒着退走"

python3 "$ME" put-open-gap --db "$DB" --id "GAP-001" --question "幕后偷水人是谁" \
  --boundary "卷二前严禁揭露物业背后组织"

# 4. 毫秒级跨 300 万字中文全文精准召回（哪怕隔 1,000 章！）
python3 "$ME" search --db "$DB" --query "绿棉鞋" --limit 5

# 5. 因果图 BFS 影响面分析（改第 12 章旧设定前必跑！）
python3 "$ME" impact --db "$DB" --event-id "EV-012"

# 6. 写前全自动精准记忆装配器（直接输出预算受控的冻结上下文包！）
python3 "$ME" assemble-context --db "$DB" --chapter 13 \
  --entities "林默,对门老太" --location "402楼道" --keywords "催缴单,绿棉鞋" --budget-chars 6000

# 7. 全库深层体检（逾期伏笔/欠兑现承诺/连续同质化收尾/情绪卡死/事实冲突/失活关键角色）
python3 "$ME" audit --db "$DB" --current-chapter 13

# 8. 容量与金字塔压缩统计
python3 "$ME" stats --db "$DB"
```

---

## 四、 每章定稿后的 30 秒原子同步协议

1. `ingest-chapter` 导入刚定稿的正文（更新 L0 全文索引 + L1 差量 + 情绪/收尾轨迹）；
2. 更新本章发生变化的 `facts` / `entities` / `relations` / `objects` / `threads` / `events` / `reader_state`（没变的不动！）；
3. 每满 **10–20 章** 写入 1 条 `L2` 弧摘要；每满 **1 卷（~100 章）** 写入 1 条 `L3` 大卷圣经；
4. 每 **5–10 章** 跑一次 `audit`，提前消灭逾期伏笔、欠兑现读者承诺与节奏同质化！
