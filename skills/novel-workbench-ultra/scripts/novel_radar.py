#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
novel_radar.py — 终极全维网文质量雷达 (novel-workbench-ultra v1.0)
零依赖 Python 3 标准库。

用法:
  python3 novel_radar.py <章节文件1> [更多文件...] [--model claude|gemini|gpt|deepseek|kimi|qwen|glm|grok|local] [--json]

检测维度:
  1. 表层 AI 味：绝对黑名单词、人物贴纸词、否定拐杖句、四字双形容词叠用、播音抒情套词、高频副词复读
  2. 平台合规红灯：低俗/软色情擦边高危词
  3. 结构性 AI 感 & 套路：章头报日期/天气环境铺垫、章末强行升华/“这只是开始”/读秒打卡、会议汇报体、排比回忆杀、动作后解说腔、高频读秒节拍器
  4. 番茄竖屏滑读与爆发力：字数、段均字数、砖头段占比(>120字)、碎句刷屏率(<=12字)、对话段占比、句长变异系数(Burstiness，抓均匀节拍器！)、感叹号密度
  5. 模型专属盲区 (--model)：针对 9 大主流模型叠加各自最高频原生通病扫描
  6. 动态进化词库：自动读取同技能目录 memory/anti_patterns_dynamic.json 中 active 词条与正则
  7. 重复检测：高频 2-gram 与 3-gram 提示
"""

import argparse
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Dict, List, Tuple

SKILL_DIR = Path(__file__).resolve().parent.parent
DYNAMIC_PATTERNS_FILE = SKILL_DIR / "memory" / "anti_patterns_dynamic.json"

BLACKLIST = [
    "瞳孔骤缩", "瞳孔猛地一缩", "瞳孔地震", "气笑了", "愣了半秒", "愣了三秒",
    "嘴角勾起", "勾起一抹", "倒吸一口凉气", "后背发凉", "寒意直冲天灵盖",
    "不疾不徐", "滴水不漏", "极轻地蹙", "空气安静了一瞬", "空气仿佛凝固",
    "不可名状", "暗暗发誓", "瞬间明白", "原来如此", "冰冷的机械音",
    "滚烫", "白瓷", "拍了拍不存在的灰", "内心深处涌起", "脊背发凉",
]

CHARACTER_STICKERS = [
    "清冷", "白净", "白皙", "乌黑长发", "微凉", "眉心", "唇角", "嘴角",
]

NSFW_REDFLAGS = [
    "锁骨", "细腰", "腰肢", "浴巾滑落", "睡袍滑落", "借衬衫", "深吻", "吻住",
    "唇瓣", "唇缝", "喘息", "轻喘", "低喘", "吮吸", "轻咬", "咬住", "酥麻",
    "战栗", "沉沦", "低吟", "轻哼", "赤裸", "打横抱起", "压在身下", "抵在墙",
    "反锁门", "雪景私汤", "香肩",
]

OVERUSED_MODIFIERS = [
    "死死", "猛地", "突然", "缓缓", "微微", "极轻", "下意识", "瞬间",
    "竟然", "彻底", "冷笑", "一动不动", "漆黑", "刺耳", "发白", "骤然",
    "毫不犹豫", "悄无声息", "难以置信", "直勾勾", "狠狠", "极细", "极快",
    "极淡", "不由自主", "仿佛", "几乎", "顺手", "足足",
]

PURPLE_PROSE_CLICHES = [
    "星河", "苍穹", "岁月静好", "此生圆满", "余生漫长", "无声奔流",
    "驱散了", "化作遍布", "漫天细雪", "画上了句号", "拉开大幕",
    "尘埃落定", "流光溢彩", "如释重负", "满城灯火", "星河倒悬",
]

DOUBLE_ADJ_STACKS = [
    "宽厚干燥", "温热干燥", "粗糙微暖", "纤细修长", "修长干燥",
    "低沉醇厚", "低沉温和", "低沉温柔", "温和笑意", "温柔流畅",
    "眼底漾开", "眼底漫开", "温暖光滑", "宽阔安稳", "温柔回旋",
    "冰冷锐利", "低沉沙哑", "漆黑深邃", "幽暗深邃",
]

CRUTCH_PATTERNS = [
    re.compile(r"不是[^，。！？\n]{1,18}[，。]\s*(?:而是|是)"),
    re.compile(r"没有[^，。！？\n]{1,14}[，、]\s*也没有"),
    re.compile(r"并非[^，。！？\n]{1,14}[，。]\s*(?:而是|只是)"),
]

STRUCTURAL_AI_PATTERNS = [
    ("AI排比回忆杀(从…到…再到…)", re.compile(r"从[^。\n]{4,45}，到[^。\n]{4,45}，再到")),
    ("动作后解说腔(仿佛在用/确认/诉说)", re.compile(r"仿佛[^。\n]{1,20}(?:在用|确认|诉说|宣告)")),
    ("播音腔总结(在这一刻化作/随着…化作)", re.compile(r"在这一刻化作|随着这[^。\n]{1,12}化作")),
    ("强行升华句(这不仅是…更是…)", re.compile(r"这不仅是[^。\n]{1,28}(?:，|。)?\s*更是")),
]

ENDING_CLICHES = [
    ("章末预告套话", re.compile(r"(?:真正的|全新的).{0,8}(?:才刚刚开始|拉开了?序幕|即将开始)|好戏才刚刚开始|风暴即将来临|风暴前的宁静")),
    ("章末强行升华", re.compile(r"(?:他|她|我|[\u4e00-\u9fff]{2,3})(?:终于|突然)明白(?:了)?[，：。]|或许这(?:就是|便是)")),
]

DATE_OPENING_PAT = re.compile(
    r"^(?:[\u4e00-\u9fff]{0,6}时间)?(?:二零二[一二三四五六七八九零]年|202\d年)?[一二三四五六七八九十\d]{1,2}月[一二三四五六七八九十\d]{1,3}[日号]|^周[一二三四五六日天][，、\s]*(?:上午|下午|清晨|傍晚|晚上|深夜)?"
)

WEATHER_OPENING_PAT = re.compile(
    r"^(?:深夜|凌晨|黄昏|傍晚|清晨|午夜).{0,10}(?:暴雨|大雨|细雨|雪|风|月光|夜色|灯火)|^(?:倾盆大雨|暴雨如注|乌云密布|寒风呼啸|阳光透过窗帘|月光洒在|微风拂过)"
)

EXACT_SECONDS_PAT = re.compile(r"(?:顿了|沉默了|看了|停了|愣了|僵了|盯了|想了|等了)[一二三四五六七八九十两半\d]{1,3}秒")

# 9 大模型专属易发盲区（均为黄灯警告，避免误杀正常文学用语，提示重点复查）
MODEL_BLINDSPOTS: Dict[str, List[Tuple[str, re.Pattern]]] = {
    "claude": [
        ("Claude文艺微动作(指尖/目光落在/极轻地)", re.compile(r"指尖(?:微|轻)|目光落在|极轻地(?:笑|叹|蹙|咳)|呼吸(?:轻|微)滞")),
        ("Claude过于克制缓冲(淡淡地/平静地)", re.compile(r"淡淡(?:地)?道|平静(?:地)?说|声音听不出喜怒")),
    ],
    "gemini": [
        ("Gemini上帝视角泄漏", re.compile(r"此刻(?:谁|没有|没)人知道|他不知道的是|她不知道的是|他们还不知道")),
        ("Gemini大纲快进概括腔", re.compile(r"一番(?:激烈)?(?:争论|交锋|交涉)后|迅速制定了?计划|经过一番周折|很快便弄清")),
    ],
    "gpt": [
        ("GPT翻译腔/感官堆砌", re.compile(r"空气中弥漫着|眼神中闪过一丝|不易察觉的|某种难以言喻|嘴角浮现出")),
        ("GPT说教升华倾向", re.compile(r"归根结底|从某种意义上|人性的(?:复杂|弱点|光辉)")),
    ],
    "deepseek": [
        ("DeepSeek申论/策划汇报感", re.compile(r"(?:第一步|首先).{0,35}(?:第二步|其次)|局势已经?很(?:明确|清楚)|利弊已经?分明")),
        ("DeepSeek老网文高发词", re.compile(r"心中暗凛|眼底闪过|面无表情地说|沉声开口|轻笑一声")),
    ],
    "kimi": [
        ("Kimi学生作文抒情词", re.compile(r"五味杂陈|说不出的沉重|心中涌起一股|百感交集|思绪万千")),
    ],
    "qwen": [
        ("Qwen播音/公文过渡词", re.compile(r"与此同时|值得注意的是|换言之|总而言之|综上所述|显而易见")),
        ("Qwen过时网梗硬塞", re.compile(r"绝绝子|家人们谁懂|yyds|栓Q")),
    ],
    "glm": [
        ("GLM任务打卡/汇报过渡", re.compile(r"完成(?:了)?这一步|接下来(?:需要|要做的是)|确认无误后|按照计划")),
    ],
    "grok": [
        ("Grok美剧翻译腔", re.compile(r"该死的|老兄|伙计|见鬼去吧|拜托了|你简直疯了")),
    ],
    "local": [
        ("本地模型元文本泄漏/自续总结", re.compile(r"(?:作为AI|以下是|本章完|未完待续|\[待续\]|（完）)")),
    ],
}

STOP_BIGRAMS = {
    "一个", "一只", "一下", "一声", "一阵", "一眼", "一点", "一丝", "一把",
    "自己", "什么", "怎么", "这个", "那个", "没有", "不是", "已经", "开始",
    "看着", "听见", "出来", "进来", "过来", "过去", "下去", "上去", "起来",
    "时候", "地方", "里面", "外面", "面前", "身后", "旁边", "手里", "眼睛",
    "手机", "屏幕", "声音", "一样", "像个", "就是", "还是", "但是", "可是",
    "只是", "因为", "所以", "如果", "知道", "觉得", "好像", "现在", "了一",
    "了他", "道：", "说道",
}

DIALOGUE_PAT = re.compile(r"[“「\"]")


def load_dynamic_patterns() -> Tuple[List[dict], List[dict]]:
    if not DYNAMIC_PATTERNS_FILE.exists():
        return [], []
    try:
        data = json.loads(DYNAMIC_PATTERNS_FILE.read_text(encoding="utf-8"))
        active = [item for item in data.get("patterns", []) if item.get("status", "active") == "active"]
        bl = [p for p in active if p.get("kind") == "blacklist"]
        rx = [p for p in active if p.get("kind") == "regex"]
        return bl, rx
    except Exception as exc:
        print(f"[提示] 读取动态词库失败 ({DYNAMIC_PATTERNS_FILE}): {exc}", file=sys.stderr)
        return [], []


def is_probable_title(line: str) -> bool:
    s = line.strip()
    if not s:
        return False
    if s.startswith("#"):
        return True
    if re.match(r"^第[一二三四五六七八九十百千万\d]+[章节回卷]", s) and len(s) <= 45:
        return True
    return False


def compute_metrics(body_lines: List[str], body_text: str) -> dict:
    # 纯正文字符（中文 + 数字 + 英文字母）
    pure_chars = len(re.findall(r"[\u4e00-\u9fffA-Za-z0-9]", body_text))
    total_chars = sum(len(l.strip()) for l in body_lines)
    para_lens = [len(l.strip()) for l in body_lines]
    para_count = len(para_lens)
    avg_para = round(sum(para_lens) / para_count, 1) if para_count else 0.0
    brick_paras = sum(1 for n in para_lens if n > 120)
    micro_paras = sum(1 for n in para_lens if n <= 12)
    dialogue_paras = sum(1 for l in body_lines if DIALOGUE_PAT.search(l))
    dialogue_ratio = round(dialogue_paras / para_count, 3) if para_count else 0.0

    # 句长变异系数（Burstiness）：人类写作长短交错 CV 通常更高；均匀节拍器 CV 偏低
    sentences = [s.strip() for s in re.split(r"[。！？!?]+", body_text) if len(s.strip()) >= 2]
    sent_lens = [len(re.findall(r"[\u4e00-\u9fffA-Za-z0-9]", s)) for s in sentences]
    sent_lens = [n for n in sent_lens if n >= 2]
    if len(sent_lens) >= 6:
        mean_s = sum(sent_lens) / len(sent_lens)
        var_s = sum((n - mean_s) ** 2 for n in sent_lens) / len(sent_lens)
        std_s = math.sqrt(var_s)
        burstiness = round(std_s / mean_s, 3) if mean_s > 0 else 0.0
    else:
        mean_s = 0.0
        burstiness = 0.0

    exclam_count = body_text.count("！") + body_text.count("!")
    exclam_per_1k = round(exclam_count * 1000 / max(pure_chars, 1), 1)

    return {
        "pure_chars": pure_chars,
        "total_chars": total_chars,
        "para_count": para_count,
        "avg_para_len": avg_para,
        "brick_paras_gt120": brick_paras,
        "micro_para_ratio": round(micro_paras / para_count, 3) if para_count else 0.0,
        "dialogue_ratio": dialogue_ratio,
        "avg_sent_len": round(mean_s, 1),
        "sentence_burstiness_cv": burstiness,
        "exclam_per_1k": exclam_per_1k,
    }


def audit_file(path_str: str, model: str = "") -> dict:
    p = Path(path_str)
    text = p.read_text(encoding="utf-8")
    raw_lines = [l.strip() for l in text.splitlines() if l.strip()]
    start_idx = 1 if (raw_lines and is_probable_title(raw_lines[0])) else 0
    body_lines = raw_lines[start_idx:]
    body_text = "\n".join(body_lines)

    red_flags: List[dict] = []
    yellow_flags: List[dict] = []

    def add_red(kind: str, detail: str, line: int = 0):
        red_flags.append({"kind": kind, "detail": detail, "line": line})

    def add_yellow(kind: str, detail: str, line: int = 0):
        yellow_flags.append({"kind": kind, "detail": detail, "line": line})

    # 1. 章头检测
    if body_lines:
        first_para = body_lines[0]
        if DATE_OPENING_PAT.search(first_para):
            add_red("章头报日期/星期模板", f"「{first_para[:42]}」", 1)
        elif WEATHER_OPENING_PAT.search(first_para):
            add_yellow("章头天气/夜景铺垫提示", f"「{first_para[:42]}」", 1)

    # 2. 会议汇报体
    if "第一，" in body_text and "第二，" in body_text:
        add_red("会议汇报体对话", "正文同时出现「第一，……第二，……」列条汇报")

    # 3. 绝对黑名单词
    for kw in BLACKLIST:
        for idx, ln in enumerate(body_lines, 1):
            if kw in ln:
                add_red("绝对黑名单词", f"命中「{kw}」", idx)

    # 4. 动态进化词库
    dyn_bl, dyn_rx = load_dynamic_patterns()
    for item in dyn_bl:
        kw = item.get("pattern", "")
        if not kw:
            continue
        for idx, ln in enumerate(body_lines, 1):
            if kw in ln:
                add_red("动态进化黑名单", f"命中「{kw}」({item.get('note', '')})", idx)
    for item in dyn_rx:
        pat_s = item.get("pattern", "")
        if not pat_s:
            continue
        try:
            rx = re.compile(pat_s)
        except re.error:
            continue
        for idx, ln in enumerate(body_lines, 1):
            for m in rx.finditer(ln):
                add_red("动态进化正则", f"命中「{m.group(0)}」({item.get('note', '')})", idx)

    # 5. 合规红灯
    for kw in NSFW_REDFLAGS:
        for idx, ln in enumerate(body_lines, 1):
            if kw in ln:
                add_red("合规/擦边高危词", f"命中「{kw}」", idx)

    # 6. 人物贴纸词 (<=1)
    for kw in CHARACTER_STICKERS:
        cnt = body_text.count(kw)
        if cnt > 1:
            hit_lines = [idx for idx, ln in enumerate(body_lines, 1) if kw in ln]
            add_red("人物贴纸词超标(<=1)", f"「{kw}」出现 {cnt} 次 -> 行 {hit_lines}")

    # 7. 否定拐杖句 (<=1)
    crutch_hits = []
    for idx, ln in enumerate(body_lines, 1):
        for pat in CRUTCH_PATTERNS:
            for m in pat.finditer(ln):
                crutch_hits.append((m.group(0), idx))
    if len(crutch_hits) > 1:
        for sn, idx in crutch_hits:
            add_red("AI否定拐杖句超标(<=1)", f"「{sn}」", idx)

    # 8. 高频副词/修饰词 (<=2)
    for kw in OVERUSED_MODIFIERS:
        cnt = body_text.count(kw)
        if cnt > 2:
            hit_lines = [idx for idx, ln in enumerate(body_lines, 1) if kw in ln]
            add_red("高频修饰词复读(<=2)", f"「{kw}」出现 {cnt} 次 -> 行 {hit_lines}")

    # 9. 抒情套词 (<=1)
    purple_hits = [(kw, idx) for kw in PURPLE_PROSE_CLICHES for idx, ln in enumerate(body_lines, 1) if kw in ln]
    if len(purple_hits) > 1:
        for kw, idx in purple_hits:
            add_red("作文抒情/播音腔超标(<=1)", f"命中「{kw}」", idx)

    # 10. 四字双形容词叠用 (<=1)
    adj_hits = [(kw, idx) for kw in DOUBLE_ADJ_STACKS for idx, ln in enumerate(body_lines, 1) if kw in ln]
    if len(adj_hits) > 1:
        for kw, idx in adj_hits:
            add_red("四字双形容词堆叠(<=1)", f"命中「{kw}」", idx)

    # 11. 结构性 AI 味
    for label, pat in STRUCTURAL_AI_PATTERNS:
        for idx, ln in enumerate(body_lines, 1):
            for m in pat.finditer(ln):
                add_red(f"结构性AI味·{label}", f"「{m.group(0)}」", idx)

    # 12. 章末 AI 套路检测（最后 3 段）
    tail_lines = body_lines[-3:] if len(body_lines) >= 3 else body_lines
    tail_offset = len(body_lines) - len(tail_lines)
    for label, pat in ENDING_CLICHES:
        for i, ln in enumerate(tail_lines, 1):
            m = pat.search(ln)
            if m:
                add_yellow(f"章末AI套路·{label}", f"「{m.group(0)}」", tail_offset + i)

    # 13. 精准读秒节拍器
    sec_hits = [(m.group(0), idx) for idx, ln in enumerate(body_lines, 1) for m in EXACT_SECONDS_PAT.finditer(ln)]
    if len(sec_hits) >= 3:
        add_yellow("高频读秒节拍器(>=3次)", f"命中 {len(sec_hits)} 处: {[x[0] for x in sec_hits[:6]]}")

    # 14. 模型专属盲区
    model_key = model.lower().strip() if model else ""
    if model_key in MODEL_BLINDSPOTS:
        for label, pat in MODEL_BLINDSPOTS[model_key]:
            for idx, ln in enumerate(body_lines, 1):
                for m in pat.finditer(ln):
                    add_yellow(f"模型盲区[{model_key}]·{label}", f"「{m.group(0)}」", idx)

    # 15. 长定语“的”字密集句
    for idx, ln in enumerate(body_lines, 1):
        for sent in re.split(r"[。！？]", ln):
            if len(sent) >= 35 and sent.count("的") >= 5:
                add_yellow("长定语“的”密集句", f"({sent.count('的')}个的) 「{sent[:36]}…」", idx)

    # 16. 滑读节奏与句长爆发力
    metrics = compute_metrics(body_lines, body_text)
    if metrics["brick_paras_gt120"] > 0:
        add_yellow("手机滑读砖头段(>120字)", f"共 {metrics['brick_paras_gt120']} 段，建议拆短")
    if metrics["para_count"] >= 20 and metrics["micro_para_ratio"] > 0.45:
        add_yellow("碎句刷屏提示(<=12字占比>45%)", f"占比 {metrics['micro_para_ratio']*100:.1f}%，防伪诗体装腔")
    if metrics["para_count"] >= 10 and 0 < metrics["sentence_burstiness_cv"] < 0.40:
        add_yellow("AI均匀节拍器提示(句长CV<0.40)", f"当前 CV={metrics['sentence_burstiness_cv']}，建议拉开长短句起伏")
    if metrics["exclam_per_1k"] > 12.0:
        add_yellow("感叹号过密提示(>12/千字)", f"当前 {metrics['exclam_per_1k']}/千字，小心咆哮注水")

    # 17. 重复 2-gram / 3-gram 提示
    han_chunks = re.findall(r"[\u4e00-\u9fff]{2,}", body_text)
    bigrams = Counter()
    trigrams = Counter()
    for chunk in han_chunks:
        for i in range(len(chunk) - 1):
            bg = chunk[i:i + 2]
            if bg not in STOP_BIGRAMS:
                bigrams[bg] += 1
        for i in range(len(chunk) - 2):
            trigrams[chunk[i:i + 3]] += 1
    top_bg = [(w, c) for w, c in bigrams.most_common(10) if c >= 5]
    top_tg = [(w, c) for w, c in trigrams.most_common(8) if c >= 3]

    return {
        "file": str(p),
        "model": model_key or "generic",
        "metrics": metrics,
        "red_count": len(red_flags),
        "yellow_count": len(yellow_flags),
        "red_flags": red_flags,
        "yellow_flags": yellow_flags,
        "top_bigrams": top_bg,
        "top_trigrams": top_tg,
        "status": "PASS" if len(red_flags) == 0 else "FAIL",
    }


def print_report(res: dict):
    print("=" * 64)
    print(f"📡 网文质量雷达: {res['file']}  [模型检查: {res['model']}]")
    m = res["metrics"]
    print(
        f"   纯正文: {m['pure_chars']} 字 | 段落: {m['para_count']} | 段均: {m['avg_para_len']} 字 "
        f"| 砖头段(>120): {m['brick_paras_gt120']} | 碎句率: {m['micro_para_ratio']*100:.1f}%"
    )
    print(
        f"   对话段占比: {m['dialogue_ratio']*100:.1f}% | 句均: {m['avg_sent_len']} 字 "
        f"| 句长爆发力CV: {m['sentence_burstiness_cv']} | 感叹号: {m['exclam_per_1k']}/千字"
    )
    if res["red_flags"]:
        print(f"  [红灯·必须清理 ({res['red_count']} 处)]")
        for f in res["red_flags"]:
            loc = f"L{f['line']} " if f["line"] else ""
            print(f"    - {loc}[{f['kind']}] {f['detail']}")
    if res["yellow_flags"]:
        print(f"  [黄灯·人工复核 ({res['yellow_count']} 处)]")
        for f in res["yellow_flags"][:20]:
            loc = f"L{f['line']} " if f["line"] else ""
            print(f"    - {loc}[{f['kind']}] {f['detail']}")
        if len(res["yellow_flags"]) > 20:
            print(f"    ... 另有 {len(res['yellow_flags']) - 20} 条黄灯（可用 --json 查看全部）")
    if res["top_bigrams"]:
        print("  [高频2字词(剔除人名/核心道具后自查)]:", ", ".join(f"{w}({c})" for w, c in res["top_bigrams"]))
    if res["top_trigrams"]:
        print("  [高频3字短语(排查口癖/微动作复读)]:", ", ".join(f"{w}({c})" for w, c in res["top_trigrams"]))
    if res["status"] == "PASS":
        print("  [PASS] 脚本硬红灯清零。提示：无红灯≠无AI感≠好看，请务必配合盲读与骨相审稿。")
    else:
        print(f"  [FAIL] 命中 {res['red_count']} 处硬红灯，请修完复测。")


def main():
    parser = argparse.ArgumentParser(description="终极全维网文质量雷达 (novel_radar.py)")
    parser.add_argument("files", nargs="+", help="待检测章节文件路径")
    parser.add_argument("--model", default="", help="执笔模型名 (claude/gemini/gpt/deepseek/kimi/qwen/glm/grok/local)")
    parser.add_argument("--json", action="store_true", help="输出 JSON 格式结果")
    args = parser.parse_args()

    results = [audit_file(f, args.model) for f in args.files]
    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        for r in results:
            print_report(r)

    has_fail = any(r["status"] == "FAIL" for r in results)
    sys.exit(1 if has_fail else 0)


if __name__ == "__main__":
    main()
