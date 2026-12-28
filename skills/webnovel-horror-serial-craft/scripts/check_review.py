import re
from check_version import code, encode, filled, need, read, parse

ROLES = ('structure', 'horror', 'voice', 'continuity', 'transfer', 'challenge')


def targets(head, job, through="reader"):
    plan = code(head + encode(job['context']) + job['plan'])
    if through == '1':
        return {'1':plan}
    draft = code(plan + job['draft'])
    if through == '2':
        return {'1':plan,'2':draft}
    final = code(draft + encode(job['chapter']))
    return {'1': plan, '2': draft, '3': final, 'reader': code(job['chapter']['text'])}


def slots(stage):
    return ('reader',) if stage == 'reader' else ROLES


def review(folder, head, job, threshold, through='reader'):
    seen, records = {}, {}
    for stage, pin in targets(head, job, through).items():
        for role in slots(stage):
            name = stage + '-' + role
            path = folder / (name+'.json')
            item = parse(read(path))
            need(item['pin'] == pin and item['role'] == role and item['stage'] == stage, '过期或错位 '+name)
            sid = item['session']
            need(filled(sid) and seen.setdefault(sid, role) == role, '不同岗位必须独立 '+name)
            need(filled(item['report']), '缺少报告 '+name)
            need(item['report'].strip() not in (r['report'].strip() for r in records.values()), '重复报告 '+name)
            if stage == 'reader':
                need(item['isolated'] is True, '须独立试读')
                score = item['score']
                need(type(score) in (float, int) and 0 <= score <= 10 and score >= threshold, '冷读未达标或分数错误')
                totals = re.findall(r'(?:总分|总体评分|综合评分)[^0-9\n]{0,18}([0-9]+(?:\.[0-9]+)?)', item['report'])
                need(totals and all(float(v) == score for v in totals), '试读原文总分与登记不一致')
            records[name] = item
        if stage == through:
            return records
    raise ValueError('轮次错误')
