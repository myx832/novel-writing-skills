# 中文小说创作 Skills

本地技能与谷歌盘工作流的公开合集。正文、专属大纲、私人链接、登录资料和单书案例底稿不随仓库分发。

## 拾页 · 私人小说工坊

[打开工作台说明](studio/README.md) · 在仓库根目录运行 `python3 -B studio/studio.py`。输入关键词或阅读愿望直接生成大纲，也能先比较三个方向。1.2 支持双遍审美评审、情节对照、匿名版本盲选、可撤回的单书偏好与模型公开样本盲评。技法可选，评审不会直接改稿。支持分岗位模型、正文候选、审稿、可停用的本书反馈以及每书独立的 SQLite 记忆库。另可构建 macOS 应用。

## 先看一次实战

[虚构样章：原稿 → 审稿 → 改稿](examples/revision-walkthrough.md)。看一场悬疑戏怎么改，再选需要的 Skill。

## 怎么用

先读创作与编辑入口。按任务整目录复制所需 Skill，保持引用相对路径。已有小说遵循自己的叙述风格、正文事实与授权范围。

- [创作与编辑入口](skills/webnovel-craft-master/SKILL.md)
- [拾页工作台专用执行与审稿](skills/shiye-only/SKILL.md)：围绕拾页当次任务、单书资料与章节验收执行，避免漏任务、跳章和跨章事实错位。
- [**恐怖灵异长篇创作与审稿 Skill**](skills/webnovel-horror-serial-craft/SKILL.md)：完整可复用专题，含已整理方法、作者可配置硬要求、鬼的自主行为、长程记忆、自然过渡、原文研究、实审和[验收场景](skills/webnovel-horror-serial-craft/references/acceptance-tests.md)。[安装与使用](skills/webnovel-horror-serial-craft/README.md)；不替代其他通用技能，不自动登录、发布或保证模型/代理可用。
- [长篇全流程](skills/webnovel-full-pipeline/SKILL.md)
- [**自进化全能网文工作台（v2.0）**](skills/novel-workbench-ultra/SKILL.md)：融合开源工作台优点，含深度生成×中度拆解×表层表达三层引擎、遇盲必搜知识沉淀、300 万字+ SQLite FTS5 十二维超持久记忆（`memory_engine.py`）、9 大模型专属调教与异构路由、去 AI 雷达（`novel_radar.py`）与自进化引擎（`evolve_skill.py`）。[使用说明](skills/novel-workbench-ultra/README.md)
- [中文分章写作](skills/chinese-novelist/SKILL.md)
- [悬疑与规则叙事](skills/fanqie-suspense-playbook/SKILL.md)
- [剧情压力测试](skills/webnovel-plot-auditor/SKILL.md)
- [去模板感与语言精修](skills/webnovel-anti-ai-craft/SKILL.md)
- [连续性、伏笔和状态](skills/novel-state-manager/SKILL.md)
- [番茄连载流程](skills/fanqie-serial-workflow/SKILL.md)
- [草稿和发布工具](skills/fanqie-novel-publisher/SKILL.md)
- [云盘长篇双档工作流](skills/cloud-novel-serial-craft/SKILL.md)
- [连载防结构复读](skills/novel-innovation-guard/SKILL.md)
- [起点长篇连载与云盘同步](skills/qidian-serial-drive-sync/SKILL.md)
- [人物关系与长篇连载节奏](skills/relationship-serial-craft/SKILL.md)

[云盘工作流指南](guide/drive-workflows/) · [自检与去模板指南](guide/writing-audit/)

## 授权

原创整理及新增模块按 [MIT](LICENSE) 分发。chinese-novelist 保留 [PenglongHuang 的原许可证](skills/chinese-novelist/LICENSE)。安装不会登录、上传章节或发布。
