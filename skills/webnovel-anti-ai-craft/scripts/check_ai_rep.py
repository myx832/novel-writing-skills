#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
中文网文全题材通用去 AI 味、读感审计与平台合规脚本 (check_ai_rep.py v2.2)
用法: python3 check_ai_rep.py <章节文件路径.txt> [更多章节...]
功能:
  1. 扫描绝对黑名单词（0 容忍）
  2. 扫描“章头报日历钟表模板”（第1段直接以日期/星期/时间开头报红灯）
  3. 扫描“第一、第二、第三”会议汇报体对话
  4. 扫描“不是A而是B / 没有A也没有B”AI否定拐杖句（单章上限 <= 1）
  5. 扫描全题材人物外貌/情绪贴纸词（清冷/白净/白皙/微凉/眉心/唇角等，单章上限 <= 1）
  6. 扫描平台色情低俗/软色情擦边高危词（0 容忍红灯告警）
  7. 扫描 AI 高频复用副词/修饰词（单章上限 <= 2）
  8. [v2.2新增] 扫描“作文抒情/播音腔总结套词”（星河/苍穹/岁月静好/此生圆满等，单章上限 <= 1）
  9. [v2.2新增] 扫描“四字双形容词贴脸堆叠”（宽厚干燥/温热干燥/低沉醇厚/眼底漾开等，单章上限 <= 1）
  10.[v2.2新增] 扫描“AI排比回忆杀（从…到…再到…）”与“动作后情绪解说句”（0容忍）
  11. 统计全章 2 字词高频榜与“的”字长定语嵌套黄灯提示（辅助人工读感自审）
"""

import argparse
import re
import sys
from collections import Counter

BLACKLIST = [
    "瞳孔骤缩", "瞳孔猛地一缩", "瞳孔地震", "气笑了", "愣了半秒", "愣了三秒",
    "嘴角勾起", "勾起一抹", "倒吸一口凉气", "后背发凉", "寒意直冲天灵盖",
    "不疾不徐", "滴水不漏", "极轻地蹙", "空气安静了一瞬", "不可名状",
    "暗暗发誓", "瞬间明白", "原来如此", "冰冷的机械音", "滚烫", "白瓷",
]

# 全题材人物外貌/情绪贴纸词（单章硬上限 <= 1 次，建议为 0）
CHARACTER_STICKERS = [
    "清冷", "白净", "白皙", "乌黑长发", "微凉", "眉心", "唇角", "嘴角",
]

# 平台色情低俗/软色情擦边高危词（触发即报红灯）
NSFW_REDFLAGS = [
    "锁骨", "细腰", "腰肢", "浴巾滑落", "睡袍滑落", "借衬衫", "深吻", "吻住",
    "唇瓣", "唇缝", "喘息", "轻喘", "低喘", "吮吸", "轻咬", "咬住", "酥麻",
    "战栗", "沉沦", "低吟", "轻哼", "赤裸", "打横抱起", "压在身下", "抵在墙",
    "反锁门", "雪景私汤", "香肩",
]

# AI 最爱反复复读的副词/修饰词（单章硬上限 <= 2 次）
OVERUSED_MODIFIERS = [
    "死死", "猛地", "突然", "缓缓", "微微", "极轻", "下意识", "瞬间",
    "竟然", "彻底", "冷笑", "一动不动", "漆黑", "刺耳", "发白", "骤然",
    "毫不犹豫", "悄无声息", "难以置信", "直勾勾", "狠狠", "极细", "极快",
    "极淡", "不由自主", "仿佛", "几乎", "顺手", "足足",
]

# [v2.2] 作文抒情/播音腔总结套词（全章合计上限 <= 1，建议为 0）
PURPLE_PROSE_CLICHES = [
    "星河", "苍穹", "岁月静好", "此生圆满", "余生漫长", "无声奔流",
    "驱散了", "化作遍布", "漫天细雪", "画上了句号", "拉开大幕",
    "尘埃落定", "流光溢彩", "如释重负", "满城灯火", "星河倒悬",
]

# [v2.2] 四字双形容词贴脸堆叠（全章合计上限 <= 1，建议为 0）
DOUBLE_ADJ_STACKS = [
    "宽厚干燥", "温热干燥", "粗糙微暖", "纤细修长", "修长干燥",
    "低沉醇厚", "低沉温和", "低沉温柔", "温和笑意", "温柔流畅",
    "眼底漾开", "眼底漫开", "温暖光滑", "宽阔安稳", "温柔回旋",
]

CRUTCH_PATTERNS = [
    re.compile(r"不是[^，。！？\n]{1,18}[，。]\s*(?:而是|是)"),
    re.compile(r"没有[^，。！？\n]{1,14}[，、]\s*也没有"),
    re.compile(r"并非[^，。！？\n]{1,14}[，。]\s*(?:而是|只是)"),
]

# [v2.2] 结构性读感 AI 味：排比回忆杀 + 动作后解说总结句（0 容忍）
STRUCTURAL_AI_PATTERNS = [
    ("AI排比回忆杀(从…到…再到…)", re.compile(r"从[^。\n]{4,45}，到[^。\n]{4,45}，再到")),
    ("动作后解说腔(仿佛在用/确认/诉说)", re.compile(r"仿佛[^。\n]{1,20}(?:在用|确认|诉说|宣告)")),
    ("播音腔总结(在这一刻化作/随着…化作)", re.compile(r"在这一刻化作|随着这[^。\n]{1,12}化作")),
]

DATE_OPENING_PAT = re.compile(
    r"^(?:[\u4e00-\u9fff]{0,6}时间)?(?:二零二[一二三四五六七八九零]年|202\d年)?[一二三四五六七八九十\d]{1,2}月[一二三四五六七八九十\d]{1,3}[日号]|^周[一二三四五六日天][，、\s]*(?:上午|下午|清晨|傍晚|晚上|深夜)?"
)

STOP_BIGRAMS = {
    "一个", "一只", "一下", "一声", "一阵", "一眼", "一点", "一丝", "一把",
    "自己", "什么", "怎么", "这个", "那个", "没有", "不是", "已经", "开始",
    "看着", "听见", "出来", "进来", "过来", "过去", "下去", "上去", "起来",
    "时候", "地方", "里面", "外面", "面前", "身后", "旁边", "手里", "眼睛",
    "手机", "屏幕", "声音", "一样", "像个", "就是", "还是", "但是", "可是",
    "只是", "因为", "所以", "如果", "知道", "觉得", "好像", "现在", "了一",
}


def audit_file(path: str) -> int:
    with open(path, encoding="utf-8") as f:
        text = f.read()
    lines = [l for l in text.splitlines() if l.strip()]
    issues = 0

    print("=" * 60)
    print(f"审计文件: {path}")

    # 1. 章头报日期/星期模板检查（跳过第1行标题，检查正文第1段）
    if len(lines) >= 2 and DATE_OPENING_PAT.search(lines[1].strip()):
        issues += 1
        print(f"  [红灯·章头日志式报日期开篇]: L2 -> 「{lines[1].strip()[:40]}」")

    # 2. 会议汇报体检查（同章同时出现“第一，”和“第二，”）
    if "第一，" in text and "第二，" in text:
        issues += 1
        print("  [红灯·会议汇报体对话]: 正文出现「第一，……第二，……」列条式汇报")

    # 3. 绝对黑名单词
    bl_hits = []
    for kw in BLACKLIST:
        for idx, ln in enumerate(lines, 1):
            if kw in ln:
                bl_hits.append((kw, idx))
    if bl_hits:
        issues += len(bl_hits)
        print("  [红灯·绝对黑名单词 (0容忍)]:")
        for kw, idx in bl_hits:
            print(f"    - L{idx}: 命中「{kw}」")

    # 4. 平台色情低俗/软色情擦边高危词
    nsfw_hits = []
    for kw in NSFW_REDFLAGS:
        for idx, ln in enumerate(lines, 1):
            if kw in ln:
                nsfw_hits.append((kw, idx))
    if nsfw_hits:
        issues += len(nsfw_hits)
        print("  [红灯·平台色情低俗/擦边高危词 (0容忍)]:")
        for kw, idx in nsfw_hits:
            print(f"    - L{idx}: 命中「{kw}」")

    # 5. 人物贴纸词（单章上限 <= 1）
    sticker_over = []
    for kw in CHARACTER_STICKERS:
        cnt = text.count(kw)
        if cnt > 1:
            hit_lines = [idx for idx, ln in enumerate(lines, 1) if kw in ln]
            sticker_over.append((kw, cnt, hit_lines))
    if sticker_over:
        issues += len(sticker_over)
        print("  [红灯·人物外貌/情绪贴纸词超标 (单章上限<=1)]:")
        for kw, cnt, hit_lines in sticker_over:
            print(f"    - 「{kw}」出现 {cnt} 次 -> 行号 {hit_lines}")

    # 6. 否定拐杖句
    crutch_hits = []
    for idx, ln in enumerate(lines, 1):
        for pat in CRUTCH_PATTERNS:
            for m in pat.finditer(ln):
                crutch_hits.append((m.group(0), idx))
    if len(crutch_hits) > 1:
        issues += len(crutch_hits) - 1
        print(f"  [红灯·AI否定拐杖句超标 ({len(crutch_hits)}处, 上限<=1)]:")
        for snippet, idx in crutch_hits:
            print(f"    - L{idx}: 「{snippet}」")

    # 7. 高频复用副词/修饰词
    mod_over = []
    for kw in OVERUSED_MODIFIERS:
        hit_lines = [idx for idx, ln in enumerate(lines, 1) if kw in ln]
        count = sum(ln.count(kw) for ln in lines)
        if count > 2:
            mod_over.append((kw, count, hit_lines))
    if mod_over:
        issues += len(mod_over)
        print("  [红灯·AI高频词复读超标 (单章上限<=2)]:")
        for kw, count, hit_lines in sorted(mod_over, key=lambda x: -x[1]):
            print(f"    - 「{kw}」出现 {count} 次 -> 行号 {hit_lines}")

    # 8. [v2.2] 作文抒情/播音腔总结套词（全章合计上限 <= 1）
    purple_hits = []
    for kw in PURPLE_PROSE_CLICHES:
        for idx, ln in enumerate(lines, 1):
            if kw in ln:
                purple_hits.append((kw, idx))
    if len(purple_hits) > 1:
        issues += len(purple_hits) - 1
        print(f"  [红灯·作文抒情/播音腔套词超标 ({len(purple_hits)}处, 上限<=1)]:")
        for kw, idx in purple_hits:
            print(f"    - L{idx}: 命中「{kw}」")

    # 9. [v2.2] 四字双形容词贴脸堆叠（全章合计上限 <= 1）
    adj_hits = []
    for kw in DOUBLE_ADJ_STACKS:
        for idx, ln in enumerate(lines, 1):
            if kw in ln:
                adj_hits.append((kw, idx))
    if len(adj_hits) > 1:
        issues += len(adj_hits) - 1
        print(f"  [红灯·四字双形容词堆叠超标 ({len(adj_hits)}处, 上限<=1)]:")
        for kw, idx in adj_hits:
            print(f"    - L{idx}: 命中「{kw}」")

    # 10. [v2.2] 结构性读感 AI 味（排比回忆杀 / 动作后解说句）
    struct_hits = []
    for label, pat in STRUCTURAL_AI_PATTERNS:
        for idx, ln in enumerate(lines, 1):
            for m in pat.finditer(ln):
                struct_hits.append((label, m.group(0), idx))
    if struct_hits:
        issues += len(struct_hits)
        print("  [红灯·结构性读感AI味 (0容忍)]:")
        for label, snippet, idx in struct_hits:
            print(f"    - L{idx} [{label}]: 「{snippet}」")

    # 11. 黄灯提示：长定语“的”字密集句 + 隐蔽2字词高频榜
    dense_de = []
    for idx, ln in enumerate(lines, 1):
        for sent in re.split(r"[。！？]", ln):
            if len(sent) >= 35 and sent.count("的") >= 5:
                dense_de.append((idx, sent.count("的"), sent[:38]))
    if dense_de:
        print(f"  [黄灯·长定语“的”字密集句提示 ({len(dense_de)}句，建议砍修饰语)]:")
        for idx, cnt, sn in dense_de[:5]:
            print(f"    - L{idx} ({cnt}个的): 「{sn}…」")

    han_chunks = re.findall(r"[\u4e00-\u9fff]{2,}", text)
    bigrams = Counter()
    for chunk in han_chunks:
        for i in range(len(chunk) - 1):
            bg = chunk[i:i+2]
            if bg not in STOP_BIGRAMS:
                bigrams[bg] += 1
    top_bg = [(w, c) for w, c in bigrams.most_common(12) if c >= 4]
    if top_bg:
        print("  [黄灯·全章2字词高频Top提示 (剔除人名/核心道具后请自查)]:")
        print("   ", ", ".join(f"{w}({c})" for w, c in top_bg))

    if issues == 0:
        print("  [PASS] 未触发脚本失败条件。文风、情节和版式请结合正文审读。")
    else:
        print(f"  [FAIL] 共发现 {issues} 处必须替换清理的问题。")
    return issues


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="扫描 UTF-8 章节文件中的重复和模板化写法，辅助人工审稿。",
        epilog="退出码：0 无失败项；1 命中失败项；2 参数或文件错误。",
    )
    parser.add_argument("files", metavar="章节文件", nargs="+", help="一个或多个 UTF-8 文本路径")
    args = parser.parse_args(argv)

    total = 0
    unreadable = False
    for path in args.files:
        try:
            total += audit_file(path)
        except UnicodeError:
            print(f"无法读取「{path}」：请保存为 UTF-8 文本再试。", file=sys.stderr)
            unreadable = True
        except OSError as exc:
            print(f"无法读取「{path}」：{exc.strerror or exc}", file=sys.stderr)
            unreadable = True
    if unreadable:
        return 2
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
