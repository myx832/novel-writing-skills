#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
evolve_skill.py — novel-workbench-ultra 自进化引擎 CLI (零依赖 Python 3)

子命令:
  status         查看进化全景、待升格候选规则、动态词库与模型战绩
  record         录入真实审稿/盲读/改稿发现的缺陷规律（自动聚类同类 root_cause）
  promote        将候选规则升格为 active（正式注入写前补丁）
  retire         淘汰误报/过时/过度防御规则
  add-pattern    向 dynamic 雷达词库添加 blacklist 词或 regex（novel_radar.py 立即生效）
  retire-pattern 停用动态词库里的某条误报规则
  score-model    记录某模型在具体工位的实测得分（1–10）
  export-digest  按 --model 与 --genre 导出精简高密度动态进化补丁（受 Token/字符预算控制）
"""

import argparse
import datetime
import json
import re
import sys
from pathlib import Path
from typing import Dict, List

SKILL_DIR = Path(__file__).resolve().parent.parent
MEM_DIR = SKILL_DIR / "memory"
LEDGER_FILE = MEM_DIR / "evolution_ledger.jsonl"
PATTERNS_FILE = MEM_DIR / "anti_patterns_dynamic.json"
SCORES_FILE = MEM_DIR / "model_scores.json"
KB_FILE = MEM_DIR / "knowledge_base.jsonl"


def now_iso() -> str:
    return datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M")


def ensure_mem_dir():
    MEM_DIR.mkdir(parents=True, exist_ok=True)


def load_ledger() -> List[dict]:
    if not LEDGER_FILE.exists():
        return []
    rows = []
    for line in LEDGER_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        rows.append(json.loads(line))
    return rows


def save_ledger(rows: List[dict]):
    ensure_mem_dir()
    tmp = LEDGER_FILE.with_suffix(".tmp")
    content = "\n".join(json.dumps(r, ensure_ascii=False) for r in rows)
    tmp.write_text(content + ("\n" if content else ""), encoding="utf-8")
    tmp.replace(LEDGER_FILE)


def load_json(path: Path, default: dict) -> dict:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path: Path, data: dict):
    ensure_mem_dir()
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def norm_key(text: str) -> str:
    return re.sub(r"[\s，。！？、；：,.!?;:\-\"“”'‘’()（）\[\]【】]+", "", text.lower())


def next_rule_id(rows: List[dict]) -> str:
    max_num = 0
    for r in rows:
        m = re.match(r"EVO-(\d+)", r.get("id", ""))
        if m:
            max_num = max(max_num, int(m.group(1)))
    return f"EVO-{max_num + 1:03d}"


def load_kb() -> List[dict]:
    if not KB_FILE.exists():
        return []
    rows = []
    for line in KB_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def save_kb(rows: List[dict]):
    ensure_mem_dir()
    tmp = KB_FILE.with_suffix(".tmp")
    content = "\n".join(json.dumps(r, ensure_ascii=False) for r in rows)
    tmp.write_text(content + ("\n" if content else ""), encoding="utf-8")
    tmp.replace(KB_FILE)


def next_kb_id(rows: List[dict]) -> str:
    max_num = 0
    for r in rows:
        m = re.match(r"KB-(\d+)", r.get("id", ""))
        if m:
            max_num = max(max_num, int(m.group(1)))
    return f"KB-{max_num + 1:03d}"


def cmd_status(_args):
    rows = load_ledger()
    kb_rows = load_kb()
    patterns = load_json(PATTERNS_FILE, {"version": 1, "patterns": []}).get("patterns", [])
    scores = load_json(SCORES_FILE, {"version": 1, "models": {}}).get("models", {})

    active = [r for r in rows if r.get("status") == "active"]
    cand = [r for r in rows if r.get("status") == "candidate"]
    retired = [r for r in rows if r.get("status") == "retired"]
    ready_promote = [r for r in cand if r.get("hits", 1) >= 2]

    act_pats = [p for p in patterns if p.get("status", "active") == "active"]
    ret_pats = [p for p in patterns if p.get("status") == "retired"]

    kb_ver = sum(1 for k in kb_rows if k.get("status") == "verified")
    kb_unv = sum(1 for k in kb_rows if k.get("status") == "unverified")

    print("=== novel-workbench-ultra v2.0 进化与知识引擎状态 ===")
    print(f"规则账本: 总计 {len(rows)} 条 | active {len(active)} | candidate {len(cand)} | retired {len(retired)}")
    print(f"动态雷达词库: active {len(act_pats)} 条 | retired {len(ret_pats)} 条")
    print(f"搜学知识库(KB): verified {kb_ver} 条 | unverified {kb_unv} 条 | total {len(kb_rows)} 条")

    if ready_promote:
        print("\n[!] 建议升格（同类根因已累计 >= 2 次）:")
        for r in ready_promote:
            print(f"  - {r['id']} (hits={r['hits']}, model={r['model']}, genre={r['genre']}): {r['rule']}")

    if active:
        print("\n[Active 生效规则]")
        for r in active:
            print(f"  - {r['id']} [{r['model']}/{r['genre']}/{r['category']}] (hits={r.get('hits', 1)}): {r['rule']}")

    if scores:
        print("\n[模型实测评分均值]")
        for m, tasks in sorted(scores.items()):
            parts = []
            for t, entries in sorted(tasks.items()):
                if entries:
                    avg = sum(e["score"] for e in entries) / len(entries)
                    parts.append(f"{t}={avg:.2f}(n={len(entries)})")
            if parts:
                print(f"  - {m}: " + " | ".join(parts))


def cmd_record(args):
    rows = load_ledger()
    key = norm_key(args.root_cause)
    for r in rows:
        if r.get("status") != "retired" and norm_key(r.get("root_cause", "")) == key:
            r["hits"] = r.get("hits", 1) + 1
            r["updated_at"] = now_iso()
            sources = r.setdefault("sources", [])
            if args.source and args.source not in sources:
                sources.append(args.source)
            if args.rule and len(args.rule) >= 6:
                r["rule"] = args.rule
            save_ledger(rows)
            tip = " — 已达升格阈值(hits>=2)，可执行 promote 升格！" if (r["status"] == "candidate" and r["hits"] >= 2) else ""
            print(f"[聚类更新] {r['id']} hits={r['hits']} status={r['status']}{tip}")
            return

    rid = next_rule_id(rows)
    entry = {
        "id": rid,
        "status": "candidate",
        "hits": 1,
        "model": args.model.lower().strip(),
        "genre": args.genre.strip(),
        "category": args.category.strip(),
        "symptom": args.symptom.strip(),
        "root_cause": args.root_cause.strip(),
        "rule": args.rule.strip(),
        "sources": [args.source.strip()] if args.source else [],
        "created_at": now_iso(),
        "updated_at": now_iso(),
    }
    rows.append(entry)
    save_ledger(rows)
    print(f"[新增候选] {rid} 已写入 evolution_ledger.jsonl (status=candidate, hits=1)")


def cmd_promote(args):
    rows = load_ledger()
    for r in rows:
        if r.get("id") == args.rule_id:
            r["status"] = "active"
            r["updated_at"] = now_iso()
            save_ledger(rows)
            print(f"[已升格] {args.rule_id} -> active: {r['rule']}")
            return
    print(f"[错误] 未找到规则 ID: {args.rule_id}", file=sys.stderr)
    sys.exit(1)


def cmd_retire(args):
    rows = load_ledger()
    for r in rows:
        if r.get("id") == args.rule_id:
            r["status"] = "retired"
            r["retire_reason"] = args.reason or ""
            r["updated_at"] = now_iso()
            save_ledger(rows)
            print(f"[已淘汰] {args.rule_id} -> retired")
            return
    print(f"[错误] 未找到规则 ID: {args.rule_id}", file=sys.stderr)
    sys.exit(1)


def cmd_add_pattern(args):
    if args.kind == "regex":
        try:
            re.compile(args.pattern)
        except re.error as exc:
            print(f"[错误] 无效正则表达式: {exc}", file=sys.stderr)
            sys.exit(1)

    data = load_json(PATTERNS_FILE, {"version": 1, "patterns": []})
    pats = data.setdefault("patterns", [])
    for p in pats:
        if p.get("pattern") == args.pattern and p.get("kind") == args.kind:
            p["status"] = "active"
            p["note"] = args.note or p.get("note", "")
            p["updated_at"] = now_iso()
            save_json(PATTERNS_FILE, data)
            print(f"[已重新激活] {args.kind}: 「{args.pattern}」")
            return

    pats.append({
        "kind": args.kind,
        "pattern": args.pattern,
        "status": "active",
        "note": args.note or "",
        "source": args.source or "",
        "added_at": now_iso(),
    })
    save_json(PATTERNS_FILE, data)
    print(f"[已入库] {args.kind}: 「{args.pattern}」 — novel_radar.py 下次运行立即生效")


def cmd_retire_pattern(args):
    data = load_json(PATTERNS_FILE, {"version": 1, "patterns": []})
    found = False
    for p in data.get("patterns", []):
        if p.get("pattern") == args.pattern:
            p["status"] = "retired"
            p["retire_reason"] = args.reason or ""
            p["updated_at"] = now_iso()
            found = True
    if not found:
        print(f"[错误] 未找到动态词条: 「{args.pattern}」", file=sys.stderr)
        sys.exit(1)
    save_json(PATTERNS_FILE, data)
    print(f"[已停用] 「{args.pattern}」")


def cmd_score_model(args):
    if not (0.0 <= args.score <= 10.0):
        print("[错误] score 必须在 0–10 之间", file=sys.stderr)
        sys.exit(1)
    data = load_json(SCORES_FILE, {"version": 1, "models": {}})
    models = data.setdefault("models", {})
    m = models.setdefault(args.model.lower().strip(), {})
    t = m.setdefault(args.task.lower().strip(), [])
    t.append({
        "score": round(args.score, 2),
        "note": args.note or "",
        "at": now_iso(),
    })
    save_json(SCORES_FILE, data)
    avg = sum(x["score"] for x in t) / len(t)
    print(f"[已评分] {args.model}/{args.task} 本次={args.score} 历史均值={avg:.2f} (n={len(t)})")


def cmd_export_digest(args):
    rows = load_ledger()
    model_q = (args.model or "all").lower().strip()
    genre_q = (args.genre or "all").strip()

    matched = []
    for r in rows:
        if r.get("status") != "active":
            continue
        rm = r.get("model", "all").lower()
        rg = r.get("genre", "all")
        m_ok = rm in ("all", model_q) or model_q == "all"
        g_ok = rg in ("all", "通用", genre_q) or genre_q == "all"
        if m_ok and g_ok:
            priority = (2 if rm == model_q and model_q != "all" else 1) + (2 if rg == genre_q and genre_q != "all" else 1)
            matched.append((priority, r.get("hits", 1), r.get("updated_at", ""), r))

    matched.sort(key=lambda x: (-x[0], -x[1], x[2]))
    chosen = []
    total_chars = 0
    for _, _, _, r in matched:
        line = f"- [{r['id']}] {r['rule']}"
        if len(chosen) >= args.limit or total_chars + len(line) > args.max_chars:
            break
        chosen.append(line)
        total_chars += len(line)

    print(f"【动态进化补丁 | model={model_q} | genre={genre_q} | 条数={len(chosen)}/{len(matched)}】")
    if not chosen:
        print("- 暂无匹配的 active 进化规则（当前使用静态基线）。")
    else:
        print("\n".join(chosen))


def cmd_log_research(args):
    rows = load_kb()
    status = "verified" if args.verified else "unverified"
    topic_norm = norm_key(args.topic)
    for r in rows:
        if r.get("status") != "retired" and norm_key(r.get("topic", "")) == topic_norm:
            r["facts"] = args.facts or r.get("facts", "")
            r["pattern"] = args.pattern or r.get("pattern", "")
            r["pitfalls"] = args.pitfalls or r.get("pitfalls", "")
            r["platform"] = args.platform or r.get("platform", "")
            r["domain"] = args.domain or r.get("domain", "")
            r["source"] = args.source or r.get("source", "")
            if args.verified:
                r["status"] = "verified"
            r["updated_at"] = now_iso()
            save_kb(rows)
            print(f"[知识库更新] {r['id']} 《{r['topic']}》 status={r['status']}")
            return

    kid = next_kb_id(rows)
    rows.append({
        "id": kid,
        "status": status,
        "topic": args.topic.strip(),
        "platform": args.platform.strip(),
        "domain": args.domain.strip(),
        "facts": args.facts.strip(),
        "pattern": args.pattern.strip(),
        "pitfalls": args.pitfalls.strip(),
        "source": args.source.strip(),
        "updated_at": now_iso(),
    })
    save_kb(rows)
    print(f"[知识库新增] {kid} 《{args.topic}》 status={status}")


def cmd_search_kb(args):
    rows = load_kb()
    q = args.query.strip().lower()
    hits = []
    for r in rows:
        if r.get("status") == "retired":
            continue
        blob = " ".join(str(r.get(k, "")) for k in ["topic", "platform", "domain", "facts", "pattern", "pitfalls"]).lower()
        if q in blob:
            hits.append(r)
    hits.sort(key=lambda x: (0 if x.get("status") == "verified" else 1, x.get("updated_at", "")), reverse=False)
    if not hits:
        print(f"[知识库无匹配] 「{args.query}」— 建议立刻联网去对应平台检索并拆解，写完后用 log-research 回写！")
        return
    print(f"=== 搜学知识库命中「{args.query}」({len(hits)} 条) ===")
    for r in hits[:args.limit]:
        print(f"- {r['id']} [{r['status']}] 《{r['topic']}》 ({r['platform']} / {r['domain']}, 更新={r['updated_at']})")
        if r.get("facts"):
            print(f"  事实: {r['facts']}")
        if r.get("pattern"):
            print(f"  结构: {r['pattern']}")
        if r.get("pitfalls"):
            print(f"  避雷: {r['pitfalls']}")


def cmd_retire_kb(args):
    rows = load_kb()
    for r in rows:
        if r.get("id") == args.kb_id:
            r["status"] = "retired"
            r["retire_reason"] = args.reason or ""
            r["updated_at"] = now_iso()
            save_kb(rows)
            print(f"[知识库已淘汰] {args.kb_id}")
            return
    print(f"[错误] 未找到知识库 ID: {args.kb_id}", file=sys.stderr)
    sys.exit(1)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="novel-workbench-ultra 自进化引擎 CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("status", help="查看进化状态").set_defaults(func=cmd_status)

    p_rec = sub.add_parser("record", help="录入真实缺陷规律")
    p_rec.add_argument("--model", default="all", help="模型名或 all")
    p_rec.add_argument("--genre", default="通用", help="题材或 通用")
    p_rec.add_argument("--category", default="ai_feel", help="ai_slop/ai_feel/trope/continuity/pacing/hook/brainhole")
    p_rec.add_argument("--symptom", required=True, help="具体现象")
    p_rec.add_argument("--root-cause", required=True, help="根因（用于自动聚类）")
    p_rec.add_argument("--rule", required=True, help="可检验的预防规则")
    p_rec.add_argument("--source", default="", help="来源章号或项目")
    p_rec.set_defaults(func=cmd_record)

    p_pro = sub.add_parser("promote", help="升格候选规则")
    p_pro.add_argument("rule_id", help="如 EVO-001")
    p_pro.set_defaults(func=cmd_promote)

    p_ret = sub.add_parser("retire", help="淘汰规则")
    p_ret.add_argument("rule_id", help="如 EVO-001")
    p_ret.add_argument("--reason", default="")
    p_ret.set_defaults(func=cmd_retire)

    p_addp = sub.add_parser("add-pattern", help="添加动态雷达拦截词/正则")
    p_addp.add_argument("--kind", choices=["blacklist", "regex"], required=True)
    p_addp.add_argument("--pattern", required=True)
    p_addp.add_argument("--note", default="")
    p_addp.add_argument("--source", default="")
    p_addp.set_defaults(func=cmd_add_pattern)

    p_retp = sub.add_parser("retire-pattern", help="停用动态拦截词")
    p_retp.add_argument("pattern")
    p_retp.add_argument("--reason", default="")
    p_retp.set_defaults(func=cmd_retire_pattern)

    p_sc = sub.add_parser("score-model", help="记录模型实测得分")
    p_sc.add_argument("--model", required=True)
    p_sc.add_argument("--task", default="prose", help="prose/outline/audit/deslop/brainhole")
    p_sc.add_argument("--score", type=float, required=True)
    p_sc.add_argument("--note", default="")
    p_sc.set_defaults(func=cmd_score_model)

    p_exp = sub.add_parser("export-digest", help="导出预算受控的动态补丁")
    p_exp.add_argument("--model", default="all")
    p_exp.add_argument("--genre", default="通用")
    p_exp.add_argument("--limit", type=int, default=8)
    p_exp.add_argument("--max-chars", type=int, default=900)
    p_exp.set_defaults(func=cmd_export_digest)

    p_lr = sub.add_parser("log-research", help="沉淀外部平台检索/拆书/行业验证知识")
    p_lr.add_argument("--topic", required=True)
    p_lr.add_argument("--platform", default="通用")
    p_lr.add_argument("--domain", default="通用")
    p_lr.add_argument("--facts", default="")
    p_lr.add_argument("--pattern", default="")
    p_lr.add_argument("--pitfalls", default="")
    p_lr.add_argument("--source", default="")
    p_lr.add_argument("--verified", action="store_true")
    p_lr.set_defaults(func=cmd_log_research)

    p_sk = sub.add_parser("search-kb", help="检索本地已沉淀知识库")
    p_sk.add_argument("--query", required=True)
    p_sk.add_argument("--limit", type=int, default=5)
    p_sk.set_defaults(func=cmd_search_kb)

    p_rk = sub.add_parser("retire-kb", help="淘汰过期/误导知识条目")
    p_rk.add_argument("kb_id")
    p_rk.add_argument("--reason", default="")
    p_rk.set_defaults(func=cmd_retire_kb)

    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
