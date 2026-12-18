---
name: chinese-novelist
description: |
  当用户要求写小说、创作故事、分章节写作、连续剧情、长篇小说，或需要续写/校验未完成的小说项目时使用。支持悬疑/言情/奇幻/科幻/历史等全题材中文创作。
metadata:
  trigger: 创作中文小说、分章节故事、长篇小说创作
  source: 基于小说创作最佳实践设计
---

# Chinese Novelist: 中文小说创作助手

## 写作与定稿原则

优先遵循用户要求和本书已经确认的设定、文风、字数、文件格式及定稿方式。按单章用途选择直接叙述、场景展开、冲突、平戏、余波或留白。硬钩子随作品需要。

设计情节、推敲场景和审稿时使用 [创作与编辑总入口](../webnovel-craft-master/SKILL.md)（合集版）或宿主技能列表中的 webnovel-craft-master。找不到时，按逐章清单的简版流程执行。

## 特性说明

- **中断续写**：自动检测未完成项目，从断点继续创作
- **自动校验**：创作完成后自动检查字数和质量，授权范围内修复
- **并行写作**（可选）：可借子代理独立试读、比较走法及审查连续性，正文由主笔统一成稿

## 核心流程

进入每个阶段时，先阅读对应的流程文档以获取详细执行指令。

### 第0步：初始化与偏好加载

读取用户偏好，检测未完成项目（中断续写），展示个性化欢迎。 → 详见 [phase0-initialization.md](references/flows/phase0-initialization.md)

### 第一阶段：三层递进式问答

通过递进式问答收集创作需求，确定小说定位与标题：

- **核心定位**（必答，Q1-Q3）：题材创意、主角设定、核心冲突 → 详见 [phase1-layer1-core.md](references/flows/phase1-layer1-core.md)
- **深度定制与规格**（2 次合并提问）：世界观、视角基调、核心主题、读者定位、章节数量、配置确认 → 详见 [phase1-layer2-customize.md](references/flows/phase1-layer2-customize.md)
- **标题生成**：AI 基于创意元素生成候选标题，用户选择或自定义 → 详见 [phase1-layer3-title.md](references/flows/phase1-layer3-title.md)

### 第二阶段：规划 + 二次确认

创建项目文件夹（`./chinese-novelist/{timestamp}-{小说名称}/`），生成大纲、人物档案和写作计划JSON，等待用户确认。 → 详见 [phase2-planning.md](references/flows/phase2-planning.md)

### 第2.5步：写作模式选择

规划确认后，选择写作模式：
- **逐章串行**（`serial`）：主 Agent 自己逐章写，全程无中断
- **子Agent并行**（`subagent-parallel`）：并行独立试读、比较走法与核对，主笔统一定稿
- **Agent Teams**（`agent-teams`）：依宿主能力分工，主笔统一定稿

→ 详见 [phase3-writing.md](references/flows/phase3-writing.md)

### 第三阶段：写作与审稿

在用户授权的章节范围内推进。先用 [逐章流程](references/flows/chapter-checklist.md) 设计、起稿、审读和归档，按 [写作与协作模式](references/flows/phase3-writing.md) 处理量级和依赖。

### 第四阶段：校验与有限修复

按授权范围与本书规则检查正文和回写状态。能局部修正的先局部修正，保留未解决问题及其实际状态。→ [校验流程](references/flows/phase4-validation.md)

## 共享机制

偏好系统、写作计划系统、写作原则、字数检查脚本等跨阶段共享机制。 → 详见 [shared-infrastructure.md](references/flows/shared-infrastructure.md)
