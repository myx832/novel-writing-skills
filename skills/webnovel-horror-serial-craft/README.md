# 恐怖／灵异长篇创作 Skill

入口：[SKILL.md](SKILL.md)。这是完整可单独复制的专题目录，兼容支持 Markdown/YAML Skill 的宿主。

## 安装与调用

1. 从本公开仓库克隆或下载 ZIP。
2. 把整个 `skills/webnovel-horror-serial-craft/` 目录（包括 `references/` 与 `templates/`）放到所用 AI 实际支持的 Skills 目录。不要只复制入口，避免丢失参考。
3. 在工作区为每部书保存自己的项目档案，使用 [项目规格模板](templates/project-profile.md)；仅向有权限的写作 AI 提供私有总纲、正文和状态账。
4. 让 AI 先加载 `webnovel-horror-serial-craft`，明确是开书、分析学习、续写、重写还是独立审读。宿主不支持 Skills 时，可将入口及所需参考作为普通上下文提供。
5. 试跑 [验收任务](references/acceptance-tests.md)，核实你使用的具体模型是否能满足项目要求。该 Skill 不自行启动自动化、替换模型或登录发布平台。

目录包含：创作要求与长期连续性、恐怖和长篇事件技法、真实来源研究与迁移索引、六代理/三轮/独立试读的严格生产流程（按实际可用能力）、四个可复用后台模板及原创验收场景。公开版不含任何私有书稿、个人专属大纲、工作区地址或凭据。仓库其他通用小说、编辑及发布技能继续独立可用。

## 2.0
沿用原调用名及全部原文。入口第 7 节提供按需加载的创作参考、角色分工和执行记录。严格项目见[本地执行与恢复](references/execution.md)，代码使用 Python 3.9+ 标准库。没有自动联网、发布、后台任务或全局配置修改。所有书稿及测试现场保存在技能目录外。运行回归测试用 `python3 -B -m unittest discover -s tests -v`（在本目录执行）。另见[真实模型验收](tests/behavior.md)。
