"""Read one Shiye 1.1/1.2 book, or compare consecutive user-supplied chapters."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import unicodedata
import zlib
from contextlib import contextmanager
from difflib import SequenceMatcher

ROOT=Path(os.getenv('SHIYE_HOME') or Path.home()/'Library/Application Support/Shiye')/'books'
ID=re.compile(r'b-[a-f0-9]{20}')

@contextmanager
def connect(key):
    if not ID.fullmatch(key):
        raise ValueError('作品编号格式错误')
    path=ROOT/key/'data/novel_memory.db'
    if not path.is_file() or path.resolve()!=ROOT.resolve()/key/'data/novel_memory.db':
        raise ValueError('单书数据库未找到或路径不符')
    db=sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)
    try:
        db.execute('PRAGMA query_only=ON')
        db.execute('BEGIN')
        if db.execute("SELECT value FROM meta WHERE key='book_id'").fetchone()!=(key,):
            raise ValueError('单书编号不符')
        yield db
    finally:
        db.close()

def shelf():
    result=[]
    for f in sorted(ROOT.glob('b-*/data/novel_memory.db')):
        key=f.parent.parent.name
        try:
            with connect(key) as db:
                title=db.execute("SELECT value FROM meta WHERE key='title'").fetchone()
                result.append(dict(id=key,title=title[0] if title else '未命名'))
        except (ValueError,sqlite3.Error,OSError):
            result.append(dict(id=key,unavailable=True))
    return result

def page(db,b,idx):
    if '_page_refs' not in b:
        return b['pages'][idx]
    digest=b['_page_refs'][idx]
    r=db.execute('SELECT data FROM studio_pages WHERE hash=?',(digest,)).fetchone()
    if r:
        raw=zlib.decompress(r[0])
        if hashlib.sha256(raw).hexdigest()==digest:
            return json.loads(raw)
    raise ValueError('章节内容缺失或校验失败，不得推测缺失正文')

def context(key,start=None,end=None,candidates=False):
    with connect(key) as db:
        row=db.execute('SELECT rev,data FROM editions ORDER BY rev DESC LIMIT 1').fetchone()
        if not row:
            raise ValueError('未找到拾页版本')
        rev,blob=row
        b=json.loads(zlib.decompress(blob))
        if b['id']!=key or b['rev']!=rev:
            raise ValueError('版本与单书编号不匹配')
        total=len(b.get('_page_refs',b.get('pages',[])))
        sealed=b.get('sealed',0)
        if not 0<=sealed<=total:
            raise ValueError('定稿范围异常')
        limit=total if candidates else sealed
        end=limit if end is None else end
        start=max(1,end-2) if start is None else start
        if end<0 or end>limit or start<1 or start>max(1,end) or (not end and limit):
            raise ValueError('章节范围不符，请核对定稿与候选范围')
        selected=[]
        for i in range(start-1,end):
            x=page(db,b,i)
            selected.append(dict(chapter=i+1,status='定稿' if i<sealed else '候选',body=x['body'],
                                 state=x.get('state',''),pending=bool(x.get('pending'))))
        n=end+1
        pins=db.execute("SELECT value FROM meta WHERE key='studio.pins'").fetchone()
        pins=[x for x in json.loads(pins[0]) if x['active'] and x['source']<n and
              (not x['end'] or x['end']>=n)] if pins else []
        facts=[dict(topic=t,content=v,source_ch=ch) for t,v,ch in db.execute(
            """SELECT topic,content,source_ch FROM facts WHERE truth_level='CANON_FACT'
            AND source_ch<? AND valid_from_ch<=? AND (valid_to_ch IS NULL OR valid_to_ch>=?)
            ORDER BY source_ch DESC,id DESC""",(n,n,n))]
        plan=b['plan']
        spec=b.get('spec',{})
        pref={k:spec[k] for k in ('wish','keywords','selected','like','avoid','feedback','genre','count','size','guidance') if k in spec}
        feedback=db.execute('SELECT data FROM feedback').fetchone()
        active=[x['rule'] for x in (json.loads(feedback[0]) if feedback else [])
                if x.get('active') and x.get('scope')==key and x.get('model')=='all' and not x.get('auto')]
        flags=[]
        if end<total:
            flags.append('所读范围后另有章节，勿重号或跳过候选')
        if any(p['pending'] for p in selected):
            flags.append('有手改状态待核实，不能直接续写')
        if end>=spec.get('count',end+1):
            flags.append('已达原计划末章，先确认是否扩写')
        return dict(book=key,title=b['name'],revision=rev,sealed=sealed,candidates=total-sealed,
                    warnings=flags,chapters=selected,for_chapter=n,facts=facts,pins=pins,
                    user_request=pref,book_instructions=active,opening_note=b.get('instruction',''),
                    plan_only=dict(outline=plan.get('outline',''),cast=plan.get('cast',[]),
                    volume=[v for v in plan.get('volumes',[]) if v.get('start',1)<=n<=v['end']],
                    world=plan.get('world',''),next_outline=plan.get('chapters',[])[end:end+1]))
def task(key,chapter,revision=None,candidates=False):
    ctx=context(key,candidates=candidates)
    if revision is not None and revision!=ctx['revision']:
        raise ValueError('任务版本过期，请重新读取工作台派单')
    if ctx['warnings']:
        raise ValueError('；'.join(ctx['warnings']))
    if chapter!=ctx['for_chapter']:
        raise ValueError('指定章号与当前可续写章不符，不得越章')
    items=ctx['plan_only']['next_outline']
    if not items or not all(isinstance(items[0].get(k),str) and items[0][k].strip() for k in ('title','event','payoff')):
        raise ValueError('本章缺少工作台章纲，不得从上章自行推定派单')
    ctx['task']=dict(kind='draft',scope=f"{key}/v{ctx['revision']}/ch{chapter}",
        chapter=chapter,chapter_title=items[0]['title'],event=items[0]['event'],
        payoff=items[0]['payoff'],delivery='仅本章候选，另核当次临时派单与格式，不代定稿')
    return ctx

META=re.compile(r'上[一1]章|下[一1]章|本章(?:完|结|目标|小结|看点)|章末状态|读者视角|本段(?:意图|作用)|剧情推进|伏笔回收|第[一二三四五六七八九十百零〇0-9]+章(?!\s*$)')

def units(body):
    parts=[]
    for n,line in enumerate(body.splitlines(),1):
        for raw in re.split(r'[。！？!?；;]',line):
            text=''.join(ch for ch in unicodedata.normalize('NFKC',raw) if ch.isalnum())
            if len(text)>=8:
                parts.append((n,text))
    return parts

def check(chapters):
    if not isinstance(chapters,list) or not chapters or any(not isinstance(t,str) or not t.strip() for t in chapters):
        raise ValueError('请按章提供非空文本数组')
    hits=[]
    for i,body in enumerate(chapters):
        for n,line in enumerate(body.splitlines(),1):
            if re.match(r'^\s*#*\s*第[一二三四五六七八九十百零〇0-9]+章',line):
                continue
            m=META.search(line)
            if m:
                hits.append(dict(kind='检查是否混入作者说明',input=i+1,line=n,term=m[0]))
        if not i:
            continue
        a=units(chapters[i-1][-1800:])[-45:]
        b=units(body[:1800])[:45]
        seen=set()
        for line,y in b:
            options=[(SequenceMatcher(None,x,y,autojunk=False).ratio(),k) for k,x in a
                     if max(len(x),len(y))<=min(len(x),len(y))*1.45 and max(len(x),len(y))<380]
            score,k=max(options,default=(0,0))
            if score>=.83 and (line,k) not in seen:
                hits.append(dict(kind='前章末尾与本章开头近似',previous_input=i,previous_line=k,
                                 input=i+1,line=line,similarity=round(score,2)))
                seen.add((line,k))
    return dict(inputs=len(chapters),review=hits,reminder='仅为定位。重复可有意，人物知情、事实归属、动作与因果须另核。')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='cmd',required=True)
    sub.add_parser('list')
    for cmd in ['context','check','task']:
        q=sub.add_parser(cmd)
        q.add_argument('--book',required=cmd!='check')
        q.add_argument('--candidates',action='store_true')
        if cmd=='task':
            q.add_argument('--chapter',type=int,required=True)
            q.add_argument('--revision',type=int)
        elif cmd=='context':
            q.add_argument('--start',type=int)
            q.add_argument('--end',type=int)
        else:
            q.add_argument('files',type=Path,nargs='*')
    args=p.parse_args()
    if args.cmd=='list':
        result=shelf()
    elif args.cmd=='task':
        result=task(args.book,args.chapter,args.revision,args.candidates)
    elif args.cmd=='context':
        result=context(args.book,args.start,args.end,args.candidates)
    else:
        incoming=[f.read_text(encoding='utf-8-sig') for f in args.files] if args.files else json.load(sys.stdin)
        if not isinstance(incoming,list) or not incoming:
            raise ValueError('请提供待检查章节')
        if args.book:
            ctx=context(args.book,candidates=args.candidates)
            prior=ctx['chapters']
            result=check([x['body'] for x in prior]+incoming)
            result.update(prior_chapters=[x['chapter'] for x in prior],warnings=ctx['warnings'])
        else:
            result=check(incoming)
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':
    try:
        main()
    except (ValueError,TypeError,KeyError,IndexError,sqlite3.Error,OSError,zlib.error) as exc:
        sys.exit('读取或检查未完成。'+str(exc))
