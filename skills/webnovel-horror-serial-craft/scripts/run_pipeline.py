#!/usr/bin/env python3
"""Local editorial ledger. No network, model calls, publishing or remote writes."""
import argparse
from pathlib import Path
import sys
from check_version import code, encode, parse, read, need, filled, snapshot
from check_word_count import count
from check_chapter_order import order
from check_continuity import change
from check_foreshadowing import reminders, update
from check_repetition import signals
from check_history import recall
from check_review import targets, review
from update_memory import exclusive, store


def start(root, rules, seed=None):
    need(type(rules['min']) is int and rules['min'] > 0 and type(rules['gap']) is int
         and rules['gap'] >= 0 and type(rules['score']) in (float, int) and 0 <= rules['score'] <= 10,
         '项目参数错误')
    need(type(rules.get('sources',0)) is int and rules.get('sources',0) >= 0, '学习篇段数错误')
    b = dict(format=2, rules=rules, chapters=[], facts={}, threads={}, previous=None)
    if seed:
        need(filled(seed['authority']), '缺少已锁章来源证据')
        b['authority'] = seed['authority']
        b['chapters'] = seed['chapters']
        order(b)
        recall(b["chapters"])
        for field in ['facts','threads']:
            for key, item in seed[field].items():
                pos = item['n' if field == 'facts' else 'last']
                need(type(pos) is int and 1 <= pos <= len(b['chapters']) and filled(item['quote'])
                     and item['quote'] in b['chapters'][pos-1]['text'], '导入缺证 '+key)
                if field == 'threads':
                    need(item['status'] in ('开放','回收','取消') and 1 <= item['first'] <= pos, '伏笔状态')
                    if item['status'] == '开放':
                        need(pos <= item['start'] <= item['end'], '伏笔窗口')
                else:
                    need(filled(item['value']), '事实缺值')
            b[field] = seed[field]
    root.mkdir(mode=0o700)
    with exclusive(root):
        return store(root, None, b)


def load_job(root, folder, phase='3'):
    head, b = snapshot(root)
    job = parse(read(folder/'job.json'))
    need(job['base'] == head, '候选基于旧版，请重新读取')
    need(filled(job['plan']) and filled(job['context']), '缺少方案或前情')
    if phase != '1':
        job['draft'] = read(folder/'draft.txt')
        need(filled(job['draft']), '缺初稿')
    if phase not in ('1', '2'):
        job['chapter']['text'] = read(folder/'final.txt')
        job['chapter']['sha'] = code(job['chapter']['text'])
    return head, b, job


def inspect(root, folder, full=False):
    head, b, job = load_job(root, folder)
    c, rules = job['chapter'], b['rules']
    order(b, c)
    info = count(c['text'])
    need(info['han'] >= rules['min'], '净汉字不足')
    facts = change(b, c)
    threads = update(b, c)
    report = dict(history=recall(b['chapters'], c), base=head, stats=info, sha=c['sha'], pins=targets(head,job),
                  reminders=reminders(threads,c['n']), repeats=signals(b['chapters'],c['text']),
                  status='仅预检')
    if full:
        records = review(folder, head, job, rules['score'])
        need(job['unresolved'] == [] and filled(job['decision']), '硬伤未清或缺取舍')
        need(all(filled(job['checks'][k]) for k in
                 ('sources','continuity','style','variety','feedback','threads','preserve')), '复核缺证')
        need(job['verified'] is True, '须实核报告、评分、隔离与未决项')
        if c.get('urgent'):
            need(filled(job['checks']['urgent']), '例外未经核实')
        if rules.get('sources',0):
            sources = job.get('sources',[])
            need(isinstance(sources,list), '实读记录须为列表')
            distinct = set()
            for entry in sources:
                need(all(filled(entry[k]) for k in ('work','segment','location','mechanism','result'))
                     and entry['kind'] in ('原文','预览正文'), '缺可核查原文记录')
                distinct.add(tuple(''.join(entry[k].split()) for k in ('work','segment')))
            need(len(distinct) >= rules['sources'], '实读原文去重后篇段不足')
        bundle = dict(job=job, reviews=records)
        report.update(status='候选待作者确认', token=code(encode(bundle)))
        b.update(facts=facts, threads=threads, previous=head, audit=bundle)
        b['chapters'].append(c)
    return report, b


def commit(root, folder, approval):
    with exclusive(root):
        result, b = inspect(root, folder, True)
        need(approval['token'] == result['token'] and approval['approved'] is True
             and filled(approval['source']), '作者同意证据缺失或版本不符')
        b['approval'] = approval
        return store(root, result['base'], b)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action', choices=['init','status','read','preflight','check','commit'])
    p.add_argument('book', type=Path)
    p.add_argument('job', nargs='?', type=Path)
    p.add_argument('--min', type=int, default=2000)
    p.add_argument('--gap', type=int, default=2)
    p.add_argument('--score', type=float, default=8.5)
    p.add_argument('--sources',type=int,default=4)
    p.add_argument('--seed', type=Path)
    p.add_argument('--chapter', type=int)
    a = p.parse_args()
    root = a.book
    if a.action == 'init':
        need(not a.job, '建档位置后不可追加任务目录')
        return start(root, dict(min=a.min, gap=a.gap, score=a.score,sources=a.sources), parse(read(a.seed)) if a.seed else None)
    if a.action in ('status','read'):
        h,b = snapshot(root)
        n = len(b['chapters'])
        if a.action == 'read':
            idx = n if a.chapter is None else a.chapter
            need(1 <= idx <= n, '无该章')
            return b['chapters'][idx-1]
        return dict(history=recall(b['chapters']), base=h, rules=b['rules'], locked=n, gap=order(b), facts=b['facts'],
                    threads=b['threads'], due=reminders(b['threads'],n+1),
                    recent=[c['event'] for c in b['chapters'][-10:]])
    need(a.job is not None, '缺少任务目录')
    if a.action == 'commit':
        return commit(root, a.job, parse(read(a.job/'approval.json')))
    return inspect(root, a.job, a.action == 'check')[0]


if __name__ == '__main__':
    try:
        print(encode(main()))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError) as e:
        sys.exit('待审或阻塞 '+str(e))
