# 2.0 本地执行与恢复
只读审稿不建档。下列命令在技能目录执行，Python 3.9+ 标准库，BOOK 为私有本地快照目录，JOB 为每次候选独立的新目录。路径全部使用引号，不能放进公开仓库。脚本不改外部主档，不调远端模型，不负责发布。严格流程由支持独立会话的宿主按下列顺序执行。若已有主档，先比原档版本，冲突先停写，核对后重新生成快照。不得把快照当作外部同步凭证。

## 1. 写前
- 先查暂停或改向、作者授权和本书参数。对已有项目读最新正文、总纲与细纲、上一章全文、相关早期原文和作者纠错。用 `status` 找上个终态、最近十章事件、窗口、跨案间隔，`read --chapter 12` 找旧章。前一章、前两章和相关远期原文按需分别读。台账只作检索索引。
- 新书首次使用才 init。严格示例参数可在建档时调整。已有书用 `--seed 私有导入.json`，含 authority（授权与主档版本）、chapters（从1连续排列，格式见下文，须含 text 和 sha）、facts（键对应 value、n、quote）、threads（见下文，含 first、last、quote）。sha 是 UTF-8 全文原始换行的 SHA-256 十六进制值。核实来源、章序、实际覆盖范围后再导入。历史只校验版本、顺序及索引证据，不套本轮新字数要求。部分书稿可只审片段，严禁假造缺章。已建档不重复 init。
```sh
BOOK='/私有项目/状态'
JOB='/私有项目/候选/001-a'
python3 -B scripts/run_pipeline.py init "$BOOK" --min 2000 --gap 2 --score 8.5 --sources 4
python3 -B scripts/run_pipeline.py status "$BOOK"
```
## 2. 候选与输入
按[执行记录](../templates/execution.md)留证。先在 JOB 写 job.json 的 base、context、plan，二轮前放 draft.txt，三轮前填 chapter 和 final.txt。两个文本均首行仅章题，正文从次行开始。把影响判断的资料缺口同时写入 context 和 unresolved，技术岗不会自动读到后者。第一轮方案和上下文一旦送审保持不变，后续选择记 decision。JSON 结构示例（按本书填实，空字段不能过审）：
```json
{
  "base":"status 返回的 base",
  "context":"获准给技术审的真实前情、定位、约束、研究材料与缺口",
  "plan":"两种走法及后果",
  "chapter":{
    "n":1, "arc":"案一", "event":"小易把车留给同伴，独自走回镇上",
    "requires":{}, "changes":{"物/车/持有者":{"value":"同伴","quote":"他把车钥匙交给同伴"}},
    "threads":{"F01":{"status":"开放","reason":"未明来信的寄件人","quote":"信封上只有邮戳","start":5,"end":9}}
  },
  "decision":"", "unresolved":[], "verified":false,
  "checks":{"sources":"","continuity":"","style":"","variety":"","feedback":"","threads":"","preserve":""}
}
```
- 事实键前缀为 物、人、知、能、时空、关系、世界 加斜线。各人知情单列如 知/乙/箱内物，猜测和计划留在人读台账。requires 写本章依赖的旧值，如 {"物/车/持有者":"同伴"}。changes 只写新值及正文逐字证据。线程仅增量写，回收写 status=回收、reason、quote，取消注明理由。相关窗口没推进要在 checks.threads 交代，无需虚构推进。
- 现实章 arc 填“现实”，确实完整且有结果才写 complete 为 true。结算尾段不计，跨案紧急例外填 urgent 为本章真实引文，checks.urgent 另记成立理由。字数计算去首行，汉字按本机 Unicode 数据库中的统一及兼容表意文字和〇计，非空字符含标点。3100–3400 为参考。信号只提示回读。
## 3. 按顺序真实派工
每轮分派 [structure](../agents/structure.md)、[horror](../agents/horror.md)、[voice](../agents/voice.md)、[continuity](../agents/continuity.md)、[transfer](../agents/transfer.md)、[challenge](../agents/challenge.md)。这是岗位提示文件，由宿主真正起独立会话，不能假定已注册。并发不足分批，第一轮选方案，第二轮看初稿，第三轮重读终稿。可同岗位续会话或重新起会话，不得把同一会话算不同岗位。主笔统一执笔。按作者要求实际核验来源及学习量，未满足列入 unresolved。
```sh
python3 -B scripts/panel.py "$BOOK" "$JOB" 1 structure > "$JOB/1-structure.in" 2> "$JOB/1-structure.pin"
# 宿主把 .in 交该岗位，将真实回复原样存入 .out。失败不得继续。
python3 -B scripts/panel.py "$BOOK" "$JOB" 1 structure --report "$JOB/1-structure.out" --session "$SESSION" --pin "$(cat "$JOB/1-structure.pin")"
```
其他岗位及 2、3 轮替换轮次与角色，文件名随之改。每轮完成再进下一轮。技术审允许依据任务在 context 附必要原文，避免无关资料。终稿前后可执行 preflight，核对字数、状态、重复和伏笔。技术审完成后用同样命令把两个位置改成 `reader reader`，只发送标准输出给全新隔离试读者，记录时追加 `--isolated --score 实得分`。不要把任务历史、文件名、目标、技术审稿、说明或 .pin 一起发给试读者。默认只读当前章，评估范围限当前章。如需前文，另做附前文的单独诊断，不替换本次封闭试读。模型不能隔离时标主笔复核。报告或分数低仍要保留。
## 4. 验收与恢复
- 主笔实际核实会话、报告原文与分数一致、材料覆盖、有效隔离、作者硬项和所有疑点。填写 decision 和 checks 七项（学习范围、连续性、声音、历史同构、纠错复发、伏笔窗口、保留处及风险），未决事项放 unresolved。核实后才填 verified 为 true。脚本能检查结构、证据子串及版本，不能证明身份、主观分数、语义、外部审批或检查有没有漏填事实。
```sh
python3 -B scripts/run_pipeline.py preflight "$BOOK" "$JOB"
python3 -B scripts/run_pipeline.py check "$BOOK" "$JOB"
```
- 非零退出先查原因。中断后从 status 复核原版，原输入未变则继续缺失岗位。变动后新建版本目录，沿用仍匹配的前轮记录，其余重做。报告只添加。原目录留待审。冷读低分时须先实改，不在同稿换读者刷分。
- check 仅生成候选 token。只有实际获得作者针对该版本的明确认可才在任务目录保存 approval.json，含 token、approved 为 true 和 source（作者原话及定位）。再执行 `python3 -B scripts/run_pipeline.py commit "$BOOK" "$JOB"`。禁止代签。复查 status、read 及真实主档。外部文档增量更新另查授权、版本和写后读回，部分失败记待同步，不能把本地成功当作外部成功。
- 一个本地状态库只用一个写入者。内容寻址快照保留历史，HEAD 原子换版，旧 base 复交会拒绝。写入中断先核查 HEAD 所指快照、previous 和外部原文。残留 .writer 仅在确认无写入进程后移至私有备份，禁止按最新文件名猜定稿。手工修改、多人跨机器同步及外部服务需要另行协调。这个实现保留各版全文快照，长篇需预留磁盘空间。

## 5. 可检索的长期记录
在 chapter 附加 chain（删去专名的核心行动链，用词统一）、sample（原文中适合复核文风的短片段，作者认可后才当样本）、feedback（按纠错 ID 记录 test、source、status，状态取生效、复现、替代、解决）。例如 `"feedback":{"C03":{"test":"受伤手是否仍在影响选择","source":"作者第7章批注","status":"复现"}}`。status 与 preflight 展示跨案相同行动链、纠错最近状态和复现数、样本章号，每二十章提示复查。相同词义的不同表述、未登记的旧纠错仍需人工查原档。尚未定稿的最新指示先记入私有纠错卡，下一次开写始终优先核查。

## 6. 学习批次和证据
严格项目每轮四项原文学习，若与每章同步，沿用建档示例中的 `--sources 4`。作者指定其他数量用实数。单独试写、已有学习批次另审等未启用每章篇段门槛的情形，显式设为 0 仅表示不逐章按数量拦截，不能用来豁免项目要求。启用后在 job.json 顶层增加 sources 列表，每条含 kind（原文或预览正文）、work（作品）、segment（篇段）、location（可复查出处）、mechanism（机制）、result（实际落点或未用说明）。按作品与篇段去空白后去重。人工核对访问、既有库与迁移，脚本不能识别伪造来源。试读报告保留可识别的“总分”及数字，缺失时保留原文待核，不可代填分数。
