"""Validate task bookkeeping and literal evidence. Not a semantic quality score."""
import json
import sys
from collections import Counter

def string(x):
    return isinstance(x,str) and bool(x.strip())

def verify(data):
    task,out,checks=data['task'],data['result'],data['checks']
    issues=[]
    for f in ('kind','scope'):
        if not string(task.get(f)) or task[f]!=out.get(f):
            issues.append(f+' 不一致或缺失')
    text=out['text']
    if not string(text):
        raise ValueError('交付内容为空')
    rules=task['rules']
    if not isinstance(rules,list) or not rules or not isinstance(checks,list):
        raise ValueError('任务或核对记录缺失')
    for label,rows in [('任务',rules),('核对',checks)]:
        if not all(isinstance(x,dict) and string(x.get('id')) for x in rows):
            raise ValueError(label+'编号无效')
        if any(n!=1 for n in Counter(x['id'] for x in rows).values()):
            issues.append(label+'编号重复')
    ids={x['id'] for x in rules}
    counted={x['id']:x for x in checks}
    if counted.keys()-ids:
        issues.append('多出原单没有的核对项')
    for r in rules:
        key,kind=r['id'],r.get('type')
        c=counted.get(key,{})
        if not string(r.get('source')) or kind not in ('must','avoid','stop'):
            issues.append(key+' 缺少原文要求或类别不明')
            continue
        if c.get('status')!='met' or not string(c.get('reason')):
            issues.append(key+' 缺项、未完成或没有核对理由')
        q=c.get('quote')
        if kind!='avoid' and not string(q):
            issues.append(key+' 缺少正文证据')
        elif q is not None and (not string(q) or q not in text):
            issues.append(key+' 引文无法在正文定位')
        elif kind=='stop' and not text.rstrip().endswith(q.rstrip()):
            issues.append(key+' 截止引文后仍有内容')
        if 'literal' in r:
            word=r['literal']
            if not string(word):
                issues.append(key+' 字面条件为空')
            elif (kind=='avoid')==(word in text):
                issues.append(key+' 字面条件不符')
    return issues

if __name__=='__main__':
    try:
        problems=verify(json.load(sys.stdin))
    except (ValueError,TypeError,KeyError,AttributeError) as e:
        problems=['记录无效 '+str(e)]
    print(json.dumps(dict(issues=problems,semantic_check='须另行复核原单、人物与因果'),ensure_ascii=False))
    sys.exit(1 if problems else 0)
