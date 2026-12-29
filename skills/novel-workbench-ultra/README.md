# novel-workbench-ultra v2.0

融合 GitHub 主流开源 AI 小说工作台优点并深度重构的自进化中文长篇网文创作总控技能。

## 核心能力

- **三层创作引擎**：深度生成（人物 Want/Need/Lie/Wound、世界规则二阶涌现、读者心智模型）× 中度拆解（场景 7 拍力学、10 类跨题材骨架、5 层爆款逆向拆解）× 表层表达（活人感 12 法则、80/20 冰山藏账、手机竖屏滑读节奏）。
- **遇盲必搜 → 拆书避雷 → 写完反哺**：6 大搜学硬触发条件 + 可检索本地知识库（`memory/knowledge_base.jsonl`）。
- **300 万字+ 十二维超持久记忆引擎**（`scripts/memory_engine.py`）：零第三方依赖，基于 Python 3.9+ 内置 SQLite + **FTS5 `trigram`** 中文全文索引，支持因果 DAG BFS 影响面分析、12 维体检与预算受控动态上下文装配。
- **9 大主流模型专属调教与异构路由**：Claude / Gemini / GPT / DeepSeek / Kimi / Qwen / GLM / Grok / 本地 Ollama。
- **三层去 AI 雷达**（`scripts/novel_radar.py`）：AI 味 / AI 感 / AI 套路 / 句长爆发力 CV / 模型盲区 / 动态词库自动加载。
- **自进化引擎**（`scripts/evolve_skill.py`）：`candidate → cluster → active → retired` + 搜学知识沉淀 + 模型实测评分 + Token 预算受控补丁导出。

## 快速上手（仅需 Python 3.9+ 标准库）

```bash
python3 scripts/evolve_skill.py status
python3 scripts/novel_radar.py 章节.txt --model claude
python3 scripts/memory_engine.py init --db data/novel_memory.db --title "书名"
python3 scripts/memory_engine.py assemble-context --db data/novel_memory.db --chapter 13 --entities "主角,配角" --keywords "伏笔词"
```

> 单书 SQLite 数据库 `data/novel_memory.db` 请随书独立存放，勿提交公开仓库，勿多书混库。
