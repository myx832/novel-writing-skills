#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
memory_engine.py — 300万字+ 十二维超持久记忆与动态装配引擎 (novel-workbench-ultra v2.0)
零外部依赖，基于 Python 3.9+ 内置 sqlite3 (WAL + FTS5 trigram 中文全文检索)。

设计目标:
  1. 存 300万–1,000万字不丢一字：L0 全文分块索引，毫秒级捞出 1,000 章前的一句原话。
  2. 12 维深度记忆本体：双时态事实、人物心理/声线/认知边界、有向不对称关系网、
     伏笔×读者承诺双轨池、因果事件 DAG、物品与经济生命周期、空间与通勤拓扑、
     读者心智模型、母题与桥段指纹、刻意留白区、四级金字塔摘要、情绪与收尾轨迹。
  3. 写前预算受控装配器 (assemble-context)：按人物/地点/关键词动态组装黄金注意力区上下文包。
  4. 深层审计 (audit) & 因果图 BFS 波及面 (impact)：提前揪出逾期承诺、事实冲突、节拍同质化与改旧章连锁影响。
"""

import argparse
import collections
import datetime
import json
import re
import sqlite3
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple


SCHEMA_SQL = """
PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS chapters (
    chapter_num INTEGER PRIMARY KEY,
    title TEXT DEFAULT '',
    volume INTEGER DEFAULT 1,
    arc INTEGER DEFAULT 1,
    story_time TEXT DEFAULT '',
    pov TEXT DEFAULT '',
    word_count INTEGER DEFAULT 0,
    emotion_gear TEXT DEFAULT '',
    conflict_type TEXT DEFAULT '',
    ending_type TEXT DEFAULT '',
    tension_score INTEGER DEFAULT 5,
    novelty_tag TEXT DEFAULT '',
    delta_summary TEXT DEFAULT '',
    tail_excerpt TEXT DEFAULT '',
    file_path TEXT DEFAULT '',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS chunks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chapter_num INTEGER NOT NULL,
    chunk_index INTEGER NOT NULL,
    content TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_chunks_chapter ON chunks(chapter_num);

CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
    content,
    content='chunks',
    content_rowid='id',
    tokenize='trigram'
);

CREATE TRIGGER IF NOT EXISTS chunks_ai AFTER INSERT ON chunks BEGIN
    INSERT INTO chunks_fts(rowid, content) VALUES (new.id, new.content);
END;
CREATE TRIGGER IF NOT EXISTS chunks_ad AFTER DELETE ON chunks BEGIN
    INSERT INTO chunks_fts(chunks_fts, rowid, content) VALUES('delete', old.id, old.content);
END;

CREATE TABLE IF NOT EXISTS entities (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    role TEXT DEFAULT 'supporting',
    aliases TEXT DEFAULT '',
    status TEXT DEFAULT 'active',
    location TEXT DEFAULT '',
    physical_state TEXT DEFAULT '',
    want_goal TEXT DEFAULT '',
    deep_need TEXT DEFAULT '',
    core_lie TEXT DEFAULT '',
    old_wound TEXT DEFAULT '',
    break_point TEXT DEFAULT '',
    voice_print TEXT DEFAULT '',
    knows TEXT DEFAULT '',
    not_knows TEXT DEFAULT '',
    economy_note TEXT DEFAULT '',
    arc_stage TEXT DEFAULT '',
    last_seen_ch INTEGER DEFAULT 0,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_entities_name ON entities(name);

CREATE TABLE IF NOT EXISTS facts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    topic TEXT NOT NULL,
    content TEXT NOT NULL,
    truth_level TEXT NOT NULL DEFAULT 'CANON_FACT',
    valid_from_ch INTEGER DEFAULT 1,
    valid_to_ch INTEGER,
    story_time TEXT DEFAULT '',
    source_ch INTEGER DEFAULT 0,
    source_note TEXT DEFAULT '',
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_facts_topic ON facts(topic);

CREATE TABLE IF NOT EXISTS relations (
    src_id TEXT NOT NULL,
    dst_id TEXT NOT NULL,
    public_label TEXT DEFAULT '',
    trust INTEGER DEFAULT 5,
    suspicion INTEGER DEFAULT 0,
    leverage TEXT DEFAULT '',
    debt_note TEXT DEFAULT '',
    private_note TEXT DEFAULT '',
    last_shift_ch INTEGER DEFAULT 0,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (src_id, dst_id)
);

CREATE TABLE IF NOT EXISTS threads (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL DEFAULT 'foreshadow',
    title TEXT NOT NULL,
    summary TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'planted',
    planted_ch INTEGER DEFAULT 0,
    last_progress_ch INTEGER DEFAULT 0,
    due_ch INTEGER,
    resolved_ch INTEGER,
    priority INTEGER DEFAULT 5,
    redefine_hint TEXT DEFAULT '',
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_threads_status ON threads(status);

CREATE TABLE IF NOT EXISTS events (
    id TEXT PRIMARY KEY,
    chapter_num INTEGER NOT NULL,
    story_time TEXT DEFAULT '',
    summary TEXT NOT NULL,
    participants TEXT DEFAULT '',
    outcome TEXT DEFAULT 'unresolved',
    witnesses TEXT DEFAULT '',
    triggers_json TEXT DEFAULT '[]',
    consequences TEXT DEFAULT '',
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_events_ch ON events(chapter_num);

CREATE TABLE IF NOT EXISTS objects (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    kind TEXT DEFAULT '原件',
    state TEXT DEFAULT '完好',
    holder TEXT DEFAULT '',
    location TEXT DEFAULT '',
    value_note TEXT DEFAULT '',
    history_json TEXT DEFAULT '[]',
    last_ch INTEGER DEFAULT 0,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS locations (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    fixtures TEXT DEFAULT '',
    access_control TEXT DEFAULT '',
    travel_notes TEXT DEFAULT '',
    last_ch INTEGER DEFAULT 0,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS summaries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    level TEXT NOT NULL,
    volume INTEGER DEFAULT 1,
    arc INTEGER DEFAULT 0,
    ch_range TEXT NOT NULL,
    content TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_summaries_lvl ON summaries(level, volume);

CREATE TABLE IF NOT EXISTS reader_state (
    chapter_num INTEGER PRIMARY KEY,
    believes TEXT DEFAULT '',
    wants TEXT DEFAULT '',
    owed_payoff TEXT DEFAULT '',
    fatigue_note TEXT DEFAULT '',
    bomb_hint TEXT DEFAULT '',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS motifs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    kind TEXT DEFAULT 'intentional_echo',
    chapter_num INTEGER NOT NULL,
    note TEXT DEFAULT '',
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_motifs_name ON motifs(name);

CREATE TABLE IF NOT EXISTS open_gaps (
    id TEXT PRIMARY KEY,
    question TEXT NOT NULL,
    boundary TEXT DEFAULT '',
    status TEXT DEFAULT 'open',
    updated_at TEXT NOT NULL
);
"""


def now_iso() -> str:
    return datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M")


def connect(db_path: str) -> sqlite3.Connection:
    p = Path(db_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(p))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def chunk_text(text: str, max_chars: int = 320) -> List[str]:
    paras = [l.strip() for l in text.splitlines() if l.strip()]
    chunks: List[str] = []
    buf: List[str] = []
    buf_len = 0
    for para in paras:
        if len(para) > max_chars:
            if buf:
                chunks.append("\n".join(buf))
                buf, buf_len = [], 0
            for i in range(0, len(para), max_chars):
                chunks.append(para[i:i + max_chars])
            continue
        if buf_len + len(para) + 1 > max_chars and buf:
            chunks.append("\n".join(buf))
            buf, buf_len = [], 0
        buf.append(para)
        buf_len += len(para) + 1
    if buf:
        chunks.append("\n".join(buf))
    return chunks


def pure_word_count(text: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fffA-Za-z0-9]", text))


def cmd_init(args):
    conn = connect(args.db)
    conn.executescript(SCHEMA_SQL)
    conn.execute("INSERT OR REPLACE INTO meta(key, value) VALUES('title', ?)", (args.title,))
    conn.execute("INSERT OR REPLACE INTO meta(key, value) VALUES('schema_version', '2.0')")
    conn.execute("INSERT OR REPLACE INTO meta(key, value) VALUES('created_at', ?)", (now_iso(),))
    conn.commit()
    conn.close()
    print(f"[初始化完成] 300万字级记忆库已建立: {args.db} 《{args.title}》 (FTS5 trigram 已启用)")


def cmd_ingest_chapter(args):
    src = Path(args.file)
    if not src.exists():
        print(f"[错误] 文件不存在: {src}", file=sys.stderr)
        sys.exit(1)
    text = src.read_text(encoding="utf-8")
    wc = pure_word_count(text)
    tail = text.strip()[-480:]
    chunks = chunk_text(text)

    conn = connect(args.db)
    conn.execute(
        """INSERT INTO chapters(
            chapter_num, title, volume, arc, story_time, pov, word_count,
            emotion_gear, conflict_type, ending_type, tension_score,
            novelty_tag, delta_summary, tail_excerpt, file_path, updated_at
        ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        ON CONFLICT(chapter_num) DO UPDATE SET
            title=excluded.title, volume=excluded.volume, arc=excluded.arc,
            story_time=excluded.story_time, pov=excluded.pov, word_count=excluded.word_count,
            emotion_gear=excluded.emotion_gear, conflict_type=excluded.conflict_type,
            ending_type=excluded.ending_type, tension_score=excluded.tension_score,
            novelty_tag=excluded.novelty_tag, delta_summary=excluded.delta_summary,
            tail_excerpt=excluded.tail_excerpt, file_path=excluded.file_path,
            updated_at=excluded.updated_at
        """,
        (
            args.chapter, args.title, args.volume, args.arc, args.story_time,
            args.pov, wc, args.emotion, args.conflict, args.ending, args.tension,
            args.novelty, args.delta, tail, str(src), now_iso(),
        ),
    )
    conn.execute("DELETE FROM chunks WHERE chapter_num = ?", (args.chapter,))
    conn.executemany(
        "INSERT INTO chunks(chapter_num, chunk_index, content) VALUES(?,?,?)",
        [(args.chapter, i, c) for i, c in enumerate(chunks)],
    )
    conn.commit()
    conn.close()
    print(f"[已入库] 第{args.chapter}章 《{args.title}》 | 纯正文 {wc} 字 | 全文分块 {len(chunks)} 段")


def cmd_put_entity(args):
    conn = connect(args.db)
    conn.execute(
        """INSERT INTO entities(
            id, name, role, aliases, status, location, physical_state,
            want_goal, deep_need, core_lie, old_wound, break_point,
            voice_print, knows, not_knows, economy_note, arc_stage, last_seen_ch, updated_at
        ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        ON CONFLICT(id) DO UPDATE SET
            name=excluded.name,
            role=CASE WHEN excluded.role!='' THEN excluded.role ELSE entities.role END,
            aliases=CASE WHEN excluded.aliases!='' THEN excluded.aliases ELSE entities.aliases END,
            status=CASE WHEN excluded.status!='' THEN excluded.status ELSE entities.status END,
            location=CASE WHEN excluded.location!='' THEN excluded.location ELSE entities.location END,
            physical_state=CASE WHEN excluded.physical_state!='' THEN excluded.physical_state ELSE entities.physical_state END,
            want_goal=CASE WHEN excluded.want_goal!='' THEN excluded.want_goal ELSE entities.want_goal END,
            deep_need=CASE WHEN excluded.deep_need!='' THEN excluded.deep_need ELSE entities.deep_need END,
            core_lie=CASE WHEN excluded.core_lie!='' THEN excluded.core_lie ELSE entities.core_lie END,
            old_wound=CASE WHEN excluded.old_wound!='' THEN excluded.old_wound ELSE entities.old_wound END,
            break_point=CASE WHEN excluded.break_point!='' THEN excluded.break_point ELSE entities.break_point END,
            voice_print=CASE WHEN excluded.voice_print!='' THEN excluded.voice_print ELSE entities.voice_print END,
            knows=CASE WHEN excluded.knows!='' THEN excluded.knows ELSE entities.knows END,
            not_knows=CASE WHEN excluded.not_knows!='' THEN excluded.not_knows ELSE entities.not_knows END,
            economy_note=CASE WHEN excluded.economy_note!='' THEN excluded.economy_note ELSE entities.economy_note END,
            arc_stage=CASE WHEN excluded.arc_stage!='' THEN excluded.arc_stage ELSE entities.arc_stage END,
            last_seen_ch=CASE WHEN excluded.last_seen_ch>0 THEN excluded.last_seen_ch ELSE entities.last_seen_ch END,
            updated_at=excluded.updated_at
        """,
        (
            args.id, args.name, args.role, args.aliases, args.status, args.location,
            args.physical, args.want, args.need, args.lie, args.wound, args.break_point,
            args.voice, args.knows, args.not_knows, args.economy, args.arc_stage,
            args.chapter, now_iso(),
        ),
    )
    conn.commit()
    conn.close()
    print(f"[实体已更新] {args.id} ({args.name})")


def cmd_put_fact(args):
    conn = connect(args.db)
    conn.execute(
        """INSERT INTO facts(topic, content, truth_level, valid_from_ch, valid_to_ch, story_time, source_ch, source_note, updated_at)
           VALUES(?,?,?,?,?,?,?,?,?)""",
        (args.topic, args.content, args.truth_level, args.valid_from, args.valid_to, args.story_time, args.source_ch, args.note, now_iso()),
    )
    conn.commit()
    conn.close()
    print(f"[事实已入库] [{args.truth_level}] {args.topic}: {args.content}")


def cmd_put_relation(args):
    conn = connect(args.db)
    conn.execute(
        """INSERT INTO relations(src_id, dst_id, public_label, trust, suspicion, leverage, debt_note, private_note, last_shift_ch, updated_at)
           VALUES(?,?,?,?,?,?,?,?,?,?)
           ON CONFLICT(src_id, dst_id) DO UPDATE SET
               public_label=excluded.public_label, trust=excluded.trust, suspicion=excluded.suspicion,
               leverage=excluded.leverage, debt_note=excluded.debt_note, private_note=excluded.private_note,
               last_shift_ch=excluded.last_shift_ch, updated_at=excluded.updated_at
        """,
        (args.src, args.dst, args.public_label, args.trust, args.suspicion, args.leverage, args.debt, args.note, args.chapter, now_iso()),
    )
    conn.commit()
    conn.close()
    print(f"[有向关系已更新] {args.src} -> {args.dst} (信任={args.trust}, 猜忌={args.suspicion})")


def cmd_put_thread(args):
    conn = connect(args.db)
    conn.execute(
        """INSERT INTO threads(id, kind, title, summary, status, planted_ch, last_progress_ch, due_ch, resolved_ch, priority, redefine_hint, updated_at)
           VALUES(?,?,?,?,?,?,?,?,?,?,?,?)
           ON CONFLICT(id) DO UPDATE SET
               kind=excluded.kind, title=excluded.title,
               summary=CASE WHEN excluded.summary!='' THEN excluded.summary ELSE threads.summary END,
               status=excluded.status,
               last_progress_ch=CASE WHEN excluded.last_progress_ch>0 THEN excluded.last_progress_ch ELSE threads.last_progress_ch END,
               due_ch=COALESCE(excluded.due_ch, threads.due_ch),
               resolved_ch=COALESCE(excluded.resolved_ch, threads.resolved_ch),
               priority=excluded.priority,
               redefine_hint=CASE WHEN excluded.redefine_hint!='' THEN excluded.redefine_hint ELSE threads.redefine_hint END,
               updated_at=excluded.updated_at
        """,
        (
            args.id, args.kind, args.title, args.summary, args.status,
            args.planted_ch, args.progress_ch or args.planted_ch, args.due_ch,
            args.resolved_ch, args.priority, args.redefine_hint, now_iso(),
        ),
    )
    conn.commit()
    conn.close()
    print(f"[线索/承诺已更新] {args.id} [{args.kind}/{args.status}] {args.title}")


def cmd_put_event(args):
    triggers = [t.strip() for t in args.triggers.split(",") if t.strip()] if args.triggers else []
    conn = connect(args.db)
    conn.execute(
        """INSERT INTO events(id, chapter_num, story_time, summary, participants, outcome, witnesses, triggers_json, consequences, updated_at)
           VALUES(?,?,?,?,?,?,?,?,?,?)
           ON CONFLICT(id) DO UPDATE SET
               chapter_num=excluded.chapter_num, story_time=excluded.story_time,
               summary=excluded.summary, participants=excluded.participants,
               outcome=excluded.outcome, witnesses=excluded.witnesses,
               triggers_json=excluded.triggers_json, consequences=excluded.consequences,
               updated_at=excluded.updated_at
        """,
        (
            args.id, args.chapter, args.story_time, args.summary, args.participants,
            args.outcome, args.witnesses, json.dumps(triggers, ensure_ascii=False),
            args.consequences, now_iso(),
        ),
    )
    conn.commit()
    conn.close()
    print(f"[因果事件已更新] {args.id} (第{args.chapter}章, triggers={triggers})")


def cmd_put_object(args):
    conn = connect(args.db)
    row = conn.execute("SELECT history_json FROM objects WHERE id = ?", (args.id,)).fetchone()
    hist = json.loads(row["history_json"]) if row else []
    hist.append({"ch": args.chapter, "state": args.state, "holder": args.holder, "loc": args.location})
    conn.execute(
        """INSERT INTO objects(id, name, kind, state, holder, location, value_note, history_json, last_ch, updated_at)
           VALUES(?,?,?,?,?,?,?,?,?,?)
           ON CONFLICT(id) DO UPDATE SET
               name=excluded.name, kind=excluded.kind, state=excluded.state,
               holder=excluded.holder, location=excluded.location,
               value_note=CASE WHEN excluded.value_note!='' THEN excluded.value_note ELSE objects.value_note END,
               history_json=excluded.history_json, last_ch=excluded.last_ch, updated_at=excluded.updated_at
        """,
        (args.id, args.name, args.kind, args.state, args.holder, args.location, args.value_note, json.dumps(hist, ensure_ascii=False), args.chapter, now_iso()),
    )
    conn.commit()
    conn.close()
    print(f"[物品生命周期已更新] {args.id} ({args.name}) -> {args.state} | 持有人={args.holder}")


def cmd_put_location(args):
    conn = connect(args.db)
    conn.execute(
        """INSERT INTO locations(id, name, fixtures, access_control, travel_notes, last_ch, updated_at)
           VALUES(?,?,?,?,?,?,?)
           ON CONFLICT(id) DO UPDATE SET
               name=excluded.name, fixtures=excluded.fixtures, access_control=excluded.access_control,
               travel_notes=excluded.travel_notes, last_ch=excluded.last_ch, updated_at=excluded.updated_at
        """,
        (args.id, args.name, args.fixtures, args.access_control, args.travel_notes, args.chapter, now_iso()),
    )
    conn.commit()
    conn.close()
    print(f"[空间拓扑已更新] {args.id} ({args.name})")


def cmd_put_summary(args):
    conn = connect(args.db)
    existing = conn.execute(
        "SELECT id FROM summaries WHERE level=? AND volume=? AND arc=? AND ch_range=?",
        (args.level, args.volume, args.arc, args.range),
    ).fetchone()
    if existing:
        conn.execute("UPDATE summaries SET content=?, updated_at=? WHERE id=?", (args.content, now_iso(), existing["id"]))
    else:
        conn.execute(
            "INSERT INTO summaries(level, volume, arc, ch_range, content, updated_at) VALUES(?,?,?,?,?,?)",
            (args.level, args.volume, args.arc, args.range, args.content, now_iso()),
        )
    conn.commit()
    conn.close()
    print(f"[金字塔摘要已写入] {args.level} 卷{args.volume} 弧{args.arc} ({args.range})")


def cmd_put_reader_state(args):
    conn = connect(args.db)
    conn.execute(
        """INSERT INTO reader_state(chapter_num, believes, wants, owed_payoff, fatigue_note, bomb_hint, updated_at)
           VALUES(?,?,?,?,?,?,?)
           ON CONFLICT(chapter_num) DO UPDATE SET
               believes=excluded.believes, wants=excluded.wants, owed_payoff=excluded.owed_payoff,
               fatigue_note=excluded.fatigue_note, bomb_hint=excluded.bomb_hint, updated_at=excluded.updated_at
        """,
        (args.chapter, args.believes, args.wants, args.owed_payoff, args.fatigue, args.bomb, now_iso()),
    )
    conn.commit()
    conn.close()
    print(f"[读者心智快照已更新] 截至第{args.chapter}章")


def cmd_put_motif(args):
    conn = connect(args.db)
    conn.execute(
        "INSERT INTO motifs(name, kind, chapter_num, note, updated_at) VALUES(?,?,?,?,?)",
        (args.name, args.kind, args.chapter, args.note, now_iso()),
    )
    conn.commit()
    conn.close()
    print(f"[母题/意象已记录] {args.name} [{args.kind}] @ 第{args.chapter}章")


def cmd_put_open_gap(args):
    conn = connect(args.db)
    conn.execute(
        """INSERT INTO open_gaps(id, question, boundary, status, updated_at) VALUES(?,?,?,?,?)
           ON CONFLICT(id) DO UPDATE SET question=excluded.question, boundary=excluded.boundary, status=excluded.status, updated_at=excluded.updated_at""",
        (args.id, args.question, args.boundary, args.status, now_iso()),
    )
    conn.commit()
    conn.close()
    print(f"[留白未定区已更新] {args.id} [{args.status}]: {args.question}")


def search_chunks(conn: sqlite3.Connection, query: str, limit: int = 6) -> List[dict]:
    q = query.strip()
    if not q:
        return []
    rows = []
    if len(q) >= 3:
        escaped = '"' + q.replace('"', '""') + '"'
        try:
            rows = conn.execute(
                """SELECT c.chapter_num, c.chunk_index, c.content, bm25(chunks_fts) AS score
                   FROM chunks_fts JOIN chunks c ON chunks_fts.rowid = c.id
                   WHERE chunks_fts MATCH ? ORDER BY score LIMIT ?""",
                (escaped, limit),
            ).fetchall()
        except sqlite3.OperationalError:
            rows = []
    if not rows:
        rows = conn.execute(
            """SELECT chapter_num, chunk_index, content, 0.0 AS score
               FROM chunks WHERE content LIKE ? ORDER BY chapter_num DESC LIMIT ?""",
            (f"%{q}%", limit),
        ).fetchall()
    return [dict(r) for r in rows]


def cmd_search(args):
    conn = connect(args.db)
    hits = search_chunks(conn, args.query, args.limit)
    conn.close()
    if not hits:
        print(f"[无匹配] 全库未找到「{args.query}」")
        return
    print(f"=== 全文精确召回「{args.query}」({len(hits)} 条) ===")
    for h in hits:
        snippet = h["content"].replace("\n", " ")[:180]
        print(f"  - 第{h['chapter_num']}章 (块{h['chunk_index']}): {snippet}")


def cmd_impact(args):
    conn = connect(args.db)
    rows = conn.execute("SELECT * FROM events").fetchall()
    conn.close()
    by_id: Dict[str, dict] = {}
    adj: Dict[str, List[str]] = collections.defaultdict(list)
    for r in rows:
        d = dict(r)
        by_id[d["id"]] = d
        for trg in json.loads(d.get("triggers_json") or "[]"):
            adj[trg].append(d["id"])

    if args.event_id not in by_id:
        print(f"[错误] 未找到事件 ID: {args.event_id}", file=sys.stderr)
        sys.exit(1)

    visited = []
    seen = {args.event_id}
    q = collections.deque([(args.event_id, 0)])
    while q:
        cur, depth = q.popleft()
        visited.append((cur, depth))
        for nxt in adj.get(cur, []):
            if nxt not in seen:
                seen.add(nxt)
                q.append((nxt, depth + 1))

    print(f"=== 因果图 BFS 影响面分析: {args.event_id} ===")
    for eid, depth in visited:
        ev = by_id.get(eid, {})
        prefix = "源头" if depth == 0 else f"第{depth}跳波及"
        print(f"  - [{prefix}] {eid} (第{ev.get('chapter_num')}章): {ev.get('summary')} | 知情={ev.get('witnesses')}")


def cmd_audit(args):
    conn = connect(args.db)
    cur_ch = args.current_chapter
    if cur_ch <= 0:
        row = conn.execute("SELECT MAX(chapter_num) AS m FROM chapters").fetchone()
        cur_ch = row["m"] or 0

    issues = []

    # 1. 逾期伏笔与欠兑现读者承诺
    overdue = conn.execute(
        "SELECT * FROM threads WHERE status IN ('planted','progressing') AND due_ch IS NOT NULL AND due_ch <= ? ORDER BY due_ch ASC",
        (cur_ch,),
    ).fetchall()
    for t in overdue:
        issues.append(f"[逾期{t['kind']}] {t['id']}《{t['title']}》 埋于第{t['planted_ch']}章，应于第{t['due_ch']}章兑现/推进（当前第{cur_ch}章）")

    # 2. 长期停摆的高优先级线 (>25章没动静)
    stale = conn.execute(
        "SELECT * FROM threads WHERE status IN ('planted','progressing') AND priority >= 7 AND (? - last_progress_ch) >= 25",
        (cur_ch,),
    ).fetchall()
    for t in stale:
        issues.append(f"[长期忘坑] {t['id']}《{t['title']}》 已 {cur_ch - t['last_progress_ch']} 章未推进")

    # 3. 事实冲突检测（同一 topic 存在多条同时生效的 CANON_FACT）
    fact_dups = conn.execute(
        """SELECT topic, COUNT(*) AS c FROM facts
           WHERE truth_level='CANON_FACT' AND (valid_to_ch IS NULL OR valid_to_ch >= ?)
           GROUP BY topic HAVING c >= 2""",
        (cur_ch,),
    ).fetchall()
    for fd in fact_dups:
        issues.append(f"[事实冲突预警] topic=「{fd['topic']}」存在 {fd['c']} 条同时生效的 CANON_FACT，请核实是否需将旧条 valid_to_ch 截断或标 RETRACTED")

    # 4. 连续 3 章同一收尾方式 / 连续 5 章同一情绪档位（防节拍器与审美疲劳）
    recent = conn.execute("SELECT chapter_num, ending_type, emotion_gear, conflict_type FROM chapters ORDER BY chapter_num DESC LIMIT 6").fetchall()
    if len(recent) >= 3:
        endings = [r["ending_type"] for r in recent[:3] if r["ending_type"]]
        if len(endings) == 3 and len(set(endings)) == 1:
            issues.append(f"[节拍器报警] 最近连续 3 章收尾方式完全相同: 「{endings[0]}」")
    if len(recent) >= 5:
        gears = [r["emotion_gear"] for r in recent[:5] if r["emotion_gear"]]
        if len(gears) == 5 and len(set(gears)) == 1:
            issues.append(f"[情绪疲劳报警] 最近连续 5 章情绪档位卡死在: 「{gears[0]}」")

    # 5. 失活主要角色提醒 (>35章未出场)
    ghosts = conn.execute(
        "SELECT id, name, last_seen_ch FROM entities WHERE role IN ('protagonist','major','antagonist') AND status='active' AND last_seen_ch > 0 AND (? - last_seen_ch) >= 35",
        (cur_ch,),
    ).fetchall()
    for g in ghosts:
        issues.append(f"[关键角色失联] {g['name']}({g['id']}) 已 {cur_ch - g['last_seen_ch']} 章未更新出场")

    # 6. 母题高频复读提醒 (近 30 章 >= 3 次)
    motif_hits = conn.execute(
        """SELECT name, kind, COUNT(*) AS c FROM motifs
           WHERE chapter_num >= ? AND kind != 'intentional_echo'
           GROUP BY name HAVING c >= 3""",
        (max(1, cur_ch - 30),),
    ).fetchall()
    for mh in motif_hits:
        issues.append(f"[桥段/意象复读] 「{mh['name']}」近30章内重复 {mh['c']} 次")

    conn.close()
    print(f"=== 十二维记忆深层体检 (截至第{cur_ch}章) ===")
    if not issues:
        print("  [PASS] 暂未发现逾期承诺、事实冲突、节拍器卡死或关键角色失联。")
    else:
        for i, msg in enumerate(issues, 1):
            print(f"  {i}. {msg}")


def cmd_assemble_context(args):
    conn = connect(args.db)
    target_ch = args.chapter
    ent_names = [x.strip() for x in args.entities.split(",") if x.strip()] if args.entities else []
    keywords = [x.strip() for x in args.keywords.split(",") if x.strip()] if args.keywords else []
    budget = args.budget_chars

    sections: List[str] = []

    # 1. L3 大卷圣经 + L2 近期弧摘要
    l3_rows = conn.execute("SELECT volume, ch_range, content FROM summaries WHERE level='L3' ORDER BY volume ASC").fetchall()
    if l3_rows:
        lines = ["### [L3 大卷圣经]"]
        for r in l3_rows:
            lines.append(f"- 卷{r['volume']}({r['ch_range']}): {r['content']}")
        sections.append("\n".join(lines))

    l2_rows = conn.execute("SELECT volume, arc, ch_range, content FROM summaries WHERE level='L2' ORDER BY id DESC LIMIT 3").fetchall()
    if l2_rows:
        lines = ["### [L2 近期弧摘要]"]
        for r in reversed(l2_rows):
            lines.append(f"- 卷{r['volume']}弧{r['arc']}({r['ch_range']}): {r['content']}")
        sections.append("\n".join(lines))

    # 2. 最近 5 章节奏轨迹 & 最近 3 章 L1 状态差量 & 上一章末尾原文
    recent_chs = conn.execute(
        "SELECT chapter_num, title, story_time, emotion_gear, conflict_type, ending_type, delta_summary, tail_excerpt FROM chapters WHERE chapter_num < ? ORDER BY chapter_num DESC LIMIT 5",
        (target_ch,),
    ).fetchall()
    if recent_chs:
        lines = ["### [L1 近期节奏与收尾防节拍器轨迹]"]
        for r in reversed(recent_chs):
            lines.append(f"- 第{r['chapter_num']}章《{r['title']}》[{r['story_time']}] 档位={r['emotion_gear']} | 冲突={r['conflict_type']} | 收尾={r['ending_type']}")
        lines.append("\n### [L1 最近3章状态差量]")
        for r in reversed(recent_chs[:3]):
            if r["delta_summary"]:
                lines.append(f"- 第{r['chapter_num']}章: {r['delta_summary']}")
        last = recent_chs[0]
        if last["tail_excerpt"]:
            lines.append(f"\n### [L4 上一章末尾原文 (第{last['chapter_num']}章)]")
            lines.append(last["tail_excerpt"])
        sections.append("\n".join(lines))

    # 3. 读者心智快照
    rs = conn.execute("SELECT * FROM reader_state WHERE chapter_num < ? ORDER BY chapter_num DESC LIMIT 1", (target_ch,)).fetchone()
    if rs:
        sections.append(
            f"### [读者心智模型 (截至第{rs['chapter_num']}章)]\n"
            f"- 读者以为: {rs['believes']}\n"
            f"- 读者想看: {rs['wants']}\n"
            f"- 欠兑现承诺: {rs['owed_payoff']}\n"
            f"- 审美疲劳提示: {rs['fatigue_note']} | 定时炸弹: {rs['bomb_hint']}"
        )

    # 4. 精准召回出场人物深层心理/声线/认知边界 + 不对称关系网
    matched_ids = []
    if ent_names:
        ent_lines = ["### [出场人物深层档案 (心理/声线/认知边界)]"]
        for q in ent_names:
            rows = conn.execute(
                "SELECT * FROM entities WHERE name LIKE ? OR id = ? OR aliases LIKE ? LIMIT 2",
                (f"%{q}%", q, f"%{q}%"),
            ).fetchall()
            for e in rows:
                if e["id"] in matched_ids:
                    continue
                matched_ids.append(e["id"])
                ent_lines.append(
                    f"- **{e['name']}** ({e['id']}, {e['role']}, 状态={e['status']}, 位置={e['location']}, 伤势={e['physical_state']})\n"
                    f"  - 表层目标: {e['want_goal']} | 深层缺口: {e['deep_need']} | 误信谎言: {e['core_lie']} | 旧伤: {e['old_wound']}\n"
                    f"  - 声线指纹: {e['voice_print']}\n"
                    f"  - 已知: {e['knows']} | **不知(防读心!)**: {e['not_knows']}"
                )
        if len(ent_lines) > 1:
            sections.append("\n".join(ent_lines))

    if len(matched_ids) >= 2:
        ph = ",".join("?" for _ in matched_ids)
        rels = conn.execute(
            f"SELECT * FROM relations WHERE src_id IN ({ph}) AND dst_id IN ({ph})",
            matched_ids + matched_ids,
        ).fetchall()
        if rels:
            rel_lines = ["### [有向不对称关系网]"]
            for r in rels:
                rel_lines.append(
                    f"- {r['src_id']} → {r['dst_id']} ({r['public_label']}): 信任={r['trust']}/猜忌={r['suspicion']} | 把柄={r['leverage']} | 暗心={r['private_note']}"
                )
            sections.append("\n".join(rel_lines))

    # 5. 地点固定摆件与通勤耗时
    if args.location:
        locs = conn.execute("SELECT * FROM locations WHERE name LIKE ? OR id = ? LIMIT 2", (f"%{args.location}%", args.location)).fetchall()
        if locs:
            loc_lines = ["### [空间拓扑与通勤]"]
            for l in locs:
                loc_lines.append(f"- {l['name']}: 摆件={l['fixtures']} | 权限={l['access_control']} | 通勤={l['travel_notes']}")
            sections.append("\n".join(loc_lines))

    # 6. 活跃物品状态 & 高优先级/临期伏笔与承诺 & 未定区禁区
    objs = conn.execute("SELECT name, kind, state, holder, location FROM objects ORDER BY last_ch DESC LIMIT 8").fetchall()
    if objs:
        sections.append("### [关键物品当前物理状态]\n" + "\n".join(
            f"- {o['name']}({o['kind']}): 状态={o['state']} | 持有人={o['holder']} | 位置={o['location']}" for o in objs
        ))

    threads = conn.execute(
        "SELECT id, kind, title, summary, planted_ch, due_ch, priority FROM threads WHERE status IN ('planted','progressing') ORDER BY priority DESC, COALESCE(due_ch, 99999) ASC LIMIT 8"
    ).fetchall()
    if threads:
        sections.append("### [活跃伏笔与读者承诺 (优先级Top8)]\n" + "\n".join(
            f"- {t['id']} [{t['kind']}] 《{t['title']}》(埋{t['planted_ch']}/限{t['due_ch'] or '-'}): {t['summary']}" for t in threads
        ))

    gaps = conn.execute("SELECT id, question, boundary FROM open_gaps WHERE status='open' LIMIT 6").fetchall()
    if gaps:
        sections.append("### [刻意留白区 (严禁擅自烧穿!)]\n" + "\n".join(
            f"- {g['id']}: {g['question']} | 边界: {g['boundary']}" for g in gaps
        ))

    # 7. FTS5 远古原文精确召回
    if keywords:
        hit_lines = ["### [L0 跨卷原文精确召回]"]
        seen_chunks = set()
        for kw in keywords:
            for h in search_chunks(conn, kw, limit=2):
                key = (h["chapter_num"], h["chunk_index"])
                if key in seen_chunks or h["chapter_num"] >= target_ch:
                    continue
                seen_chunks.add(key)
                sn = h["content"].replace("\n", " ")[:220]
                hit_lines.append(f"- [命中「{kw}」@ 第{h['chapter_num']}章]: {sn}")
        if len(hit_lines) > 1:
            sections.append("\n".join(hit_lines))

    conn.close()

    header = f"# 第 {target_ch} 章 · 动态冻结上下文包 (预算 ≤ {budget} 字)\n"
    out_parts = [header]
    used = len(header)
    for sec in sections:
        if used + len(sec) + 2 > budget:
            remain = max(0, budget - used - 20)
            if remain > 120:
                out_parts.append(sec[:remain] + "\n…[已按预算裁剪]")
            break
        out_parts.append(sec)
        used += len(sec) + 2
    print("\n\n".join(out_parts))


def cmd_stats(args):
    conn = connect(args.db)
    title = conn.execute("SELECT value FROM meta WHERE key='title'").fetchone()
    ch_cnt, total_wc = conn.execute("SELECT COUNT(*), COALESCE(SUM(word_count),0) FROM chapters").fetchone()
    chunk_cnt = conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
    counts = {
        tbl: conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
        for tbl in ["entities", "facts", "relations", "threads", "events", "objects", "locations", "summaries", "reader_state", "motifs", "open_gaps"]
    }
    db_size_kb = Path(args.db).stat().st_size / 1024.0 if Path(args.db).exists() else 0.0
    conn.close()
    print(f"=== 记忆库容量统计: 《{title['value'] if title else ''}》 ===")
    print(f"章节: {ch_cnt} 章 | 累计纯正文: {total_wc:,} 字 | 全文索引块: {chunk_cnt} | 库文件大小: {db_size_kb:.1f} KB")
    print("十二维表行数: " + " | ".join(f"{k}={v}" for k, v in counts.items()))


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="300万字+ 十二维超持久记忆引擎")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("init")
    s.add_argument("--db", required=True)
    s.add_argument("--title", default="未命名作品")
    s.set_defaults(func=cmd_init)

    s = sub.add_parser("ingest-chapter")
    s.add_argument("--db", required=True)
    s.add_argument("--chapter", type=int, required=True)
    s.add_argument("--file", required=True)
    s.add_argument("--title", default="")
    s.add_argument("--volume", type=int, default=1)
    s.add_argument("--arc", type=int, default=1)
    s.add_argument("--story-time", default="")
    s.add_argument("--pov", default="")
    s.add_argument("--emotion", default="")
    s.add_argument("--conflict", default="")
    s.add_argument("--ending", default="")
    s.add_argument("--tension", type=int, default=5)
    s.add_argument("--novelty", default="")
    s.add_argument("--delta", default="")
    s.set_defaults(func=cmd_ingest_chapter)

    s = sub.add_parser("put-entity")
    s.add_argument("--db", required=True)
    s.add_argument("--id", required=True)
    s.add_argument("--name", required=True)
    s.add_argument("--role", default="supporting")
    s.add_argument("--aliases", default="")
    s.add_argument("--status", default="active")
    s.add_argument("--location", default="")
    s.add_argument("--physical", default="")
    s.add_argument("--want", default="")
    s.add_argument("--need", default="")
    s.add_argument("--lie", default="")
    s.add_argument("--wound", default="")
    s.add_argument("--break-point", default="")
    s.add_argument("--voice", default="")
    s.add_argument("--knows", default="")
    s.add_argument("--not-knows", default="")
    s.add_argument("--economy", default="")
    s.add_argument("--arc-stage", default="")
    s.add_argument("--chapter", type=int, default=0)
    s.set_defaults(func=cmd_put_entity)

    s = sub.add_parser("put-fact")
    s.add_argument("--db", required=True)
    s.add_argument("--topic", required=True)
    s.add_argument("--content", required=True)
    s.add_argument("--truth-level", default="CANON_FACT", choices=["CANON_FACT", "CHARACTER_BELIEF", "READER_KNOWN", "AUTHOR_SECRET", "RETRACTED"])
    s.add_argument("--valid-from", type=int, default=1)
    s.add_argument("--valid-to", type=int, default=None)
    s.add_argument("--story-time", default="")
    s.add_argument("--source-ch", type=int, default=0)
    s.add_argument("--note", default="")
    s.set_defaults(func=cmd_put_fact)

    s = sub.add_parser("put-relation")
    s.add_argument("--db", required=True)
    s.add_argument("--src", required=True)
    s.add_argument("--dst", required=True)
    s.add_argument("--public-label", default="")
    s.add_argument("--trust", type=int, default=5)
    s.add_argument("--suspicion", type=int, default=0)
    s.add_argument("--leverage", default="")
    s.add_argument("--debt", default="")
    s.add_argument("--note", default="")
    s.add_argument("--chapter", type=int, default=0)
    s.set_defaults(func=cmd_put_relation)

    s = sub.add_parser("put-thread")
    s.add_argument("--db", required=True)
    s.add_argument("--id", required=True)
    s.add_argument("--kind", default="foreshadow", choices=["foreshadow", "promise", "subplot", "red_herring", "motif_seed"])
    s.add_argument("--title", required=True)
    s.add_argument("--summary", default="")
    s.add_argument("--status", default="planted", choices=["planted", "progressing", "resolved", "overdue", "dropped"])
    s.add_argument("--planted-ch", type=int, default=0)
    s.add_argument("--progress-ch", type=int, default=0)
    s.add_argument("--due-ch", type=int, default=None)
    s.add_argument("--resolved-ch", type=int, default=None)
    s.add_argument("--priority", type=int, default=5)
    s.add_argument("--redefine-hint", default="")
    s.set_defaults(func=cmd_put_thread)

    s = sub.add_parser("put-event")
    s.add_argument("--db", required=True)
    s.add_argument("--id", required=True)
    s.add_argument("--chapter", type=int, required=True)
    s.add_argument("--story-time", default="")
    s.add_argument("--summary", required=True)
    s.add_argument("--participants", default="")
    s.add_argument("--outcome", default="unresolved")
    s.add_argument("--witnesses", default="")
    s.add_argument("--triggers", default="", help="逗号分隔的前置事件 ID")
    s.add_argument("--consequences", default="")
    s.set_defaults(func=cmd_put_event)

    s = sub.add_parser("put-object")
    s.add_argument("--db", required=True)
    s.add_argument("--id", required=True)
    s.add_argument("--name", required=True)
    s.add_argument("--kind", default="原件")
    s.add_argument("--state", default="完好")
    s.add_argument("--holder", default="")
    s.add_argument("--location", default="")
    s.add_argument("--value-note", default="")
    s.add_argument("--chapter", type=int, default=0)
    s.set_defaults(func=cmd_put_object)

    s = sub.add_parser("put-location")
    s.add_argument("--db", required=True)
    s.add_argument("--id", required=True)
    s.add_argument("--name", required=True)
    s.add_argument("--fixtures", default="")
    s.add_argument("--access-control", default="")
    s.add_argument("--travel-notes", default="")
    s.add_argument("--chapter", type=int, default=0)
    s.set_defaults(func=cmd_put_location)

    s = sub.add_parser("put-summary")
    s.add_argument("--db", required=True)
    s.add_argument("--level", choices=["L2", "L3"], required=True)
    s.add_argument("--volume", type=int, default=1)
    s.add_argument("--arc", type=int, default=0)
    s.add_argument("--range", required=True)
    s.add_argument("--content", required=True)
    s.set_defaults(func=cmd_put_summary)

    s = sub.add_parser("put-reader-state")
    s.add_argument("--db", required=True)
    s.add_argument("--chapter", type=int, required=True)
    s.add_argument("--believes", default="")
    s.add_argument("--wants", default="")
    s.add_argument("--owed-payoff", default="")
    s.add_argument("--fatigue", default="")
    s.add_argument("--bomb", default="")
    s.set_defaults(func=cmd_put_reader_state)

    s = sub.add_parser("put-motif")
    s.add_argument("--db", required=True)
    s.add_argument("--name", required=True)
    s.add_argument("--kind", default="intentional_echo", choices=["intentional_echo", "recurring_action", "trope_watch"])
    s.add_argument("--chapter", type=int, required=True)
    s.add_argument("--note", default="")
    s.set_defaults(func=cmd_put_motif)

    s = sub.add_parser("put-open-gap")
    s.add_argument("--db", required=True)
    s.add_argument("--id", required=True)
    s.add_argument("--question", required=True)
    s.add_argument("--boundary", default="")
    s.add_argument("--status", default="open", choices=["open", "resolved"])
    s.set_defaults(func=cmd_put_open_gap)

    s = sub.add_parser("search")
    s.add_argument("--db", required=True)
    s.add_argument("--query", required=True)
    s.add_argument("--limit", type=int, default=6)
    s.set_defaults(func=cmd_search)

    s = sub.add_parser("impact")
    s.add_argument("--db", required=True)
    s.add_argument("--event-id", required=True)
    s.set_defaults(func=cmd_impact)

    s = sub.add_parser("audit")
    s.add_argument("--db", required=True)
    s.add_argument("--current-chapter", type=int, default=0)
    s.set_defaults(func=cmd_audit)

    s = sub.add_parser("assemble-context")
    s.add_argument("--db", required=True)
    s.add_argument("--chapter", type=int, required=True)
    s.add_argument("--entities", default="")
    s.add_argument("--location", default="")
    s.add_argument("--keywords", default="")
    s.add_argument("--budget-chars", type=int, default=6000)
    s.set_defaults(func=cmd_assemble_context)

    s = sub.add_parser("stats")
    s.add_argument("--db", required=True)
    s.set_defaults(func=cmd_stats)

    return p


def main():
    args = build_parser().parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
