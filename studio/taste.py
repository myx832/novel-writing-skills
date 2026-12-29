"""Readers decide which lessons to retain. Never share evidence between books."""
import secrets, time, collections
import library, reader

LENSES={
 '期待':'给读者留一件自己想等的事。也可以只是想再见一个人。',
 '人物':'想想没有主线任务时这个人会怎么选，让他有舍不得放下的事。',
 '声音':'留意谁会对谁改口，谁在回避，谁敢把话说完。允许自然的闲话。',
 '因果':'看看这次变化是否由当事人有理由做出的选择引起。',
 '套路':'如果只剩熟悉的套路，可以试试改变一次选择的动机或影响，不必硬拗反转。',
 '余味':'试试把解释止于读者自己能感受到的地方，保留必要的交代。',
 '口味':'回看本书最初的阅读愿望，优先保留读者亲自认可的趣味。'
}

def log(key):
    return library.local_read(key,'votes',[])

def vote(b,lens,model,stage,sample,value,origin,reason=''):
    if lens not in LENSES or type(value)!=int or value not in (-1,0,1):
        raise ValueError('请选择一个有效维度和反馈。')
    if not isinstance(reason,str) or len(reason)>240:
        raise ValueError('个人偏好说明限 240 字。')
    rows=log(b['id'])
    rows=[r for r in rows if (r['model'],r['stage'],r['lens'],r['sample'])!=(model,stage,lens,sample)]
    if value:
        rows.append(dict(id=secrets.token_hex(8),time=int(time.time()),lens=lens,value=value,
                         stage=stage,model=model,sample=sample,origin=origin,reason=reason.strip()))
    library.local_write(b['id'],'votes',rows)

def undo(key,uid):
    rows=log(key)
    if not any(v['id']==uid for v in rows):
        raise ValueError('反馈已撤回。')
    library.local_write(key,'votes',[v for v in rows if v['id']!=uid])

def trends(key):
    groups=collections.defaultdict(list)
    for v in reversed(log(key)):
        groups[v['stage'],v['model'],v['lens']].append(v)
    muted=library.local_read(key,'muted',[])
    result=[]
    for (stage,model,lens),group in groups.items():
        sample=group[:6]
        yes=sum(v['value']==1 for v in sample)
        no=len(sample)-yes
        uid=reader.digest([stage,model,lens])
        state=('停用' if uid in muted else '观察' if len(sample)<2 else
               '暂缓' if no>=yes or sample[0]['value']<0 else '参考' if yes-no>=2 else '观察')
        reasons=list(dict.fromkeys(v['reason'] for v in sample if v.get('reason') and v['value']==1))
        hint='。'.join(reasons[:2]) if reasons else LENSES[lens]
        trials=[x for x in group if x['origin'].startswith('已试用反馈')]
        result.append(dict(trials=len(trials),wins=sum(x['value']==1 for x in trials),id=uid,stage=stage,model=model,lens=lens,yes=yes,no=no,
                           state=state,hint=hint))
    return result

def toggle(key,uid):
    if not any(r['id']==uid for r in trends(key)):
        raise ValueError('偏好不存在。')
    muted=set(library.local_read(key,'muted',[]))
    muted.symmetric_difference_update([uid])
    library.local_write(key,'muted',list(muted))

def guidance(key,stage,model):
    if not key or stage=='review':
        return []
    return [r for r in trends(key) if r['stage']==stage and r['model']==model and r['state']=='参考'][:2]

def report(b,i):
    r=library.local_read(b['id'],'reader.'+str(i),None)
    return r if r and r['token']==reader.token(b,i) else None

def assess(b,i,cfg,stop,progress,commit):
    src=reader.sources(b,i)
    tag=b.get('planner','') if i<0 else b['pages'][i]['model']
    r=dict(index=i,token=reader.token(b,i),author=tag,reviewer=cfg['provider']+'/'+(cfg['model'] or '默认'),
           scope=list(src),stamp=int(time.time()))
    progress('匿名初读 · 不带大纲提示或作者偏好')
    r['first']=reader.evaluate('impression',src,cfg,stop)
    commit(r)
    progress('独立复核 · 检查人物、情节与阅读要求')
    r['second']=reader.evaluate('critique',src,cfg,stop,reader.brief(b))
    commit(r)

def respond(b,i,uid,j,value,reason=''):
    r=report(b,i)
    if not r or r['token']!=uid or 'second' not in r:
        raise ValueError('资料已变化，请重新评审。')
    if type(j)!=int or not 0<=j<len(r['second']['findings']):
        raise ValueError('该条意见已变化。')
    x=r['second']['findings'][j]
    vote(b,x['lens'],r['author'],'plan' if i<0 else 'draft',reader.digest(reader.sources(b,i)),value,'大纲评审' if i<0 else f'第{i+1}章评审',reason)

def excerpt(b,i):
    return b['plan']['outline'] if i<0 else b['pages'][i]['body']

def pair(b,i):
    current=excerpt(b,i)
    rev,other=library.previous_excerpt(b['id'],b['rev'],i,current)
    versions=[b['rev'],rev]
    if secrets.randbelow(2):
        versions.reverse()
    return dict(versions=versions,texts=[current if n==b['rev'] else other for n in versions])

def choose(b,i,versions,choice,lens,reason=''):
    if len(versions)!=2 or b['rev'] not in versions or choice not in (0,1):
        raise ValueError('对照已变化。')
    if len(set(versions))!=2 or any(type(v)!=int or v<1 or v>b['rev'] for v in versions):
        raise ValueError('请选择不同的版本。')
    old,_=library.previous_excerpt(b['id'],b['rev'],i,excerpt(b,i))
    if old not in versions:
        raise ValueError('对照版本已变化。')
    books=[library.query(b['id'],n) for n in versions]
    if excerpt(books[0],i)==excerpt(books[1],i):
        raise ValueError('内容相同，不计入偏好。')
    winner=books[choice]
    sample=reader.digest(sorted(excerpt(x,i) for x in books))
    model=b.get('planner','默认') if i<0 else b['pages'][i]['model']
    newer=winner['rev']==b['rev']
    applied=b.get('applied',[]) if i<0 else b['pages'][i].get('applied',[])
    trial=lens in applied
    # A preference for an older revision only contradicts a tried intervention.
    if newer or trial or reason.strip():
        vote(b,lens,model,'plan' if i<0 else 'draft',sample,1 if newer or (reason.strip() and not trial) else -1,
             ('已试用反馈' if trial else '对照偏好')+f" · 版本 {winner['rev']}",reason)
    return dict(winner=winner['rev'],recorded=bool(newer or trial or reason.strip()),trial=trial)
