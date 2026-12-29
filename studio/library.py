"""One directory, SQLite database and feedback store per project."""
from pathlib import Path
import re, sys, json, tempfile, os, zlib, sqlite3, hashlib
import writer

BASE=Path(os.getenv('SHIYE_HOME') or Path.home()/'Library/Application Support/Shiye')
SKILL=next((p/'novel-workbench-ultra' for p in writer.TOOLS
            if (p/'novel-workbench-ultra/scripts/memory_engine.py').is_file()),None)
if not SKILL:
    raise SystemExit('缺少 novel-workbench-ultra，请保留仓库的 skills 目录。')
sys.dont_write_bytecode=True
sys.path.insert(0,str(SKILL/'scripts'))
import memory_engine as engine
import novel_radar
from contextlib import contextmanager

def path(key):
    if not re.fullmatch('b-[a-f0-9]{20}',key):
        raise ValueError('作品编号错误')
    return BASE/'books'/key/'data/novel_memory.db'

def keys():
    return [f.parent.parent.name for f in (BASE/'books').glob('b-*/data/novel_memory.db')]

@contextmanager
def book(key,new=False):
    dbpath=path(key)
    if not new and not dbpath.is_file():
        raise ValueError('本机找不到这本书。')
    if new:
        dbpath.parent.mkdir(parents=True,exist_ok=False,mode=0o700)
    c=engine.connect(str(dbpath))
    try:
        with c:
            if new:
                c.executescript(engine.SCHEMA_SQL)
                c.executescript('CREATE TABLE editions(rev INTEGER PRIMARY KEY,data BLOB); CREATE TABLE feedback(data TEXT);')
                c.executemany('INSERT INTO meta(key,value) VALUES (?,?)',[('book_id',key),('schema_version','2.0'),('created_at',engine.now_iso())])
            row=c.execute("SELECT value FROM meta WHERE key='book_id'").fetchone()
            if not row or row[0]!=key:
                raise ValueError('作品标识与记忆库不一致，拒绝访问。')
            yield c
    finally:
        c.close()

def _pack(c,b):
    # Keep old inline versions readable. New long books share immutable pages.
    if not b['pages']:
        return zlib.compress(json.dumps(b,ensure_ascii=False).encode())
    c.execute('CREATE TABLE IF NOT EXISTS studio_pages(hash TEXT PRIMARY KEY, data BLOB)')
    refs=[]
    existing={r[0] for r in c.execute('SELECT hash FROM studio_pages')}
    for page in b['pages']:
        raw=json.dumps(page,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
        digest=hashlib.sha256(raw).hexdigest()
        if digest not in existing:
            c.execute('INSERT INTO studio_pages VALUES (?,?)',(digest,zlib.compress(raw)))
            existing.add(digest)
        refs.append(digest)
    data={k:v for k,v in b.items() if k!='pages'}
    data['_page_refs']=refs
    return zlib.compress(json.dumps(data,ensure_ascii=False).encode())

def _unpack(c,raw,summary=False):
    b=json.loads(zlib.decompress(raw))
    if '_page_refs' in b:
        refs=b.pop('_page_refs')
        if summary:
            b['pages']=refs
            return b
        data={}
        for start in range(0,len(refs),500):
            batch=refs[start:start+500]
            for digest,blob in c.execute('SELECT hash,data FROM studio_pages WHERE hash IN ('+','.join('?' for _ in batch)+')',batch):
                payload=zlib.decompress(blob)
                if hashlib.sha256(payload).hexdigest()!=digest:
                    raise ValueError('章节存储校验失败。')
                data[digest]=payload
        if any(k not in data for k in refs):
            raise ValueError('章节数据缺失，拒绝打开不完整的版本。')
        b['pages']=[json.loads(data[k]) for k in refs]
    return b

def query(key,version=None,summary=False):
    with book(key) as c:
        r=c.execute('SELECT data FROM editions ORDER BY rev DESC LIMIT 1' if version is None else
                    'SELECT data FROM editions WHERE rev=?',() if version is None else (version,)).fetchone()
        if not r:
            raise ValueError('未找到这个版本。')
        return _unpack(c,r[0],summary)

def shelf():
    books,unavailable=[],[]
    for key in keys():
        try:
            b=query(key,summary=True)
            books.append(dict(id=b['id'],time=b['time'],name=b['name'],genre=b['plan']['genre'],
                count=b['spec']['count'],pages=len(b['pages']),intro=b['plan']['hook'],demo=b.get('demo',False)))
        except (sqlite3.Error, OSError, zlib.error, ValueError, TypeError, KeyError):
            # Keep damaged books on disk, readable via a restored copy.
            unavailable.append(key)
    return sorted(books,key=lambda b:-b['time']),unavailable

def write(b,confirmed=False,feedback=None):
    key=b['id']
    with book(key,b['rev']==1) as c:
        c.execute('INSERT OR REPLACE INTO meta(key,value) VALUES (?,?)',('title',b['name']))
        if feedback is not None:
            _replace_memory(c,feedback)
        if confirmed:
            n=b['sealed']
            page=b['pages'][n-1]
            title=b['plan']['chapters'][n-1]['title']
            volume=next(i for i,v in enumerate(b['plan']['volumes'],1) if n<=v['end'])
            c.execute('INSERT INTO chapters(chapter_num,title,volume,word_count,delta_summary,tail_excerpt,updated_at) VALUES(?,?,?,?,?,?,?)',
                      (n,title,volume,engine.pure_word_count(page['body']),page['state'],page['body'][-480:],engine.now_iso()))
            c.executemany('INSERT INTO chunks(chapter_num,chunk_index,content) VALUES(?,?,?)',
                          [(n,i,s) for i,s in enumerate(engine.chunk_text(page['body']))])
        c.execute('INSERT INTO editions VALUES(?,?)',(b['rev'],_pack(c,b)))


def memory(key):
    if not key:
        return []
    with book(key) as c:
        row=c.execute('SELECT data FROM feedback').fetchone()
        return json.loads(row[0]) if row else []

def _replace_memory(c,rows):
    c.execute('DELETE FROM feedback')
    c.execute('INSERT INTO feedback VALUES (?)',(json.dumps(rows,ensure_ascii=False),))

def set_memory(key,rows):
    with book(key) as c:
        _replace_memory(c,rows)

def _search(c,n,q):
    # Literal matching keeps short tokens and SQL wildcards meaningful.
    rows=c.execute("""SELECT topic,content,source_ch FROM facts
        WHERE truth_level='CANON_FACT' AND valid_from_ch<=? AND (valid_to_ch IS NULL OR valid_to_ch>=?)
        AND source_ch<? AND (instr(topic,?) OR instr(content,?))
        ORDER BY source_ch DESC,id DESC LIMIT 12""",(n,n,n,q,q)).fetchall()
    def excerpt(value):
        start=max(0,value.find(q)-80)
        return value[start:start+len(q)+180]
    out=[f'确证（来源第{chapter}章） {excerpt(t)} {excerpt(content)}' for t,content,chapter in rows]
    # Consecutive chunks may split a word. Match across their boundary, too.
    hits=c.execute("""SELECT chapter_num,content,following FROM (
        SELECT chapter_num,content,coalesce(lead(content) OVER
          (PARTITION BY chapter_num ORDER BY chunk_index),'') following
        FROM chunks WHERE chapter_num<?)
        WHERE instr(content,?) OR (instr(content||following,?) BETWEEN 1 AND length(content))
        ORDER BY chapter_num DESC LIMIT 8""",(n,q,q)).fetchall()
    out.extend(f'原文（第{chapter}章） {excerpt(body+following)}' for chapter,body,following in hits)
    return '\n'.join(out)

def recall(key,n,keyword='',focus=''):
    pinned='\n'.join(pin_text(x) for x in applicable(key,n,focus,keyword.strip()))
    with book(key) as c:
        if keyword.strip():
            return (pinned+'\n'+_search(c,n,keyword.strip())).strip()
        rows=c.execute("""SELECT topic,content FROM facts WHERE truth_level='CANON_FACT'
             AND valid_from_ch<=? AND (valid_to_ch IS NULL OR valid_to_ch>=?) AND source_ch<?
             ORDER BY CASE WHEN length(trim(topic))>=2 AND instr(?,topic)>0 THEN 0 ELSE 1 END,
                      source_ch DESC,id DESC LIMIT 60""",(n,n,n,focus)).fetchall()
        recent=c.execute("SELECT chapter_num,delta_summary FROM chapters WHERE chapter_num<? ORDER BY chapter_num DESC LIMIT 5",(n,)).fetchall()
        facts='\n'.join(f'确证：{t[:80]} {v[:500]}' for t,v in rows)
        summaries='\n'.join(f'第{i}章：{v[:350]}' for i,v in recent)
        return (pinned+'\n'+summaries+'\n'+facts).strip()[:7500]

def guidance(provider,genre,model):
    tag={'codex':'gpt','openai':'gpt','ollama':'local'}.get(provider,provider)
    if tag=='compatible':
        tag=next((x for x in ('claude','gemini','gpt','deepseek','kimi','qwen','glm','grok') if x in model.lower()),'')
    tags=['claude','gemini','gpt','deepseek','kimi','qwen','glm','grok','local']
    text=(SKILL/'references/03-model-optimization-profiles.md').read_text(encoding='utf8')
    chunks=re.split(r'(?m)^### \d+\. ',text)
    patch=chunks[1+tags.index(tag)].split('\n## ')[0] if tag in tags else ''
    # Exclude the model rankings, diagnoses and unrelated settings.
    blocks=re.findall(r'```(?:text)?\s*(.*?)```',patch,re.S)
    patch=blocks[0].strip() if blocks else ''
    extra=[]
    for line in (SKILL/'memory/evolution_ledger.jsonl').read_text(encoding='utf8').splitlines():
        if not line.strip():
            continue
        r=json.loads(line)
        if r['status']=='active' and r['model'] in ('all',tag) and r['genre'] in ('all','通用',genre):
            extra.append(r['rule'])
    return tag,patch+'\n'+'\n'.join(extra[:8])

def radar(body,model):
    with tempfile.TemporaryDirectory() as folder:
        f=Path(folder)/'draft.txt'
        f.write_text(body,encoding='utf8')
        res=novel_radar.audit_file(str(f),model)
        return {k:res[k] for k in ['red_flags','yellow_flags','status','metrics']}

def local_read(key,name,default):
    with book(key) as c:
        row=c.execute('SELECT value FROM meta WHERE key=?',('studio.'+name,)).fetchone()
        return json.loads(row[0]) if row else default

def local_write(key,name,value):
    with book(key) as c:
        c.execute('INSERT OR REPLACE INTO meta(key,value) VALUES (?,?)',
                  ('studio.'+name,json.dumps(value,ensure_ascii=False)))

def pins(key):
    return local_read(key,'pins',[])

def applicable(key,n,focus='',query=''):
    result=[]
    for x in pins(key):
        if not x['active'] or x['source']>=n or (x['end'] and x['end']<n):
            continue
        if query and not any(query in s for s in [x['name'],x['fact']]+x['aliases']):
            continue
        relevant=any(s in focus for s in [x['name']]+x['aliases'])
        result.append((relevant,x['source'],x))
    return [r[2] for r in sorted(result,key=lambda r:r[:2],reverse=True)]

def pin_text(x):
    where='作者设定' if not x['source'] else '定稿第%d章'%x['source']
    return f"固定 · {where} · {x['name']} {' / '.join(x['aliases'])}　{x['fact']}"

def pin_change(b,data):
    import secrets
    key=b['id']
    rows=pins(key)
    if 'pin' in data:
        x=next((r for r in rows if r['id']==data['pin']),None)
        if not x:
            raise ValueError('未找到该记录。')
        x['active']=not x['active']
    else:
        name,fact=data['name'].strip(),data['fact'].strip()
        aliases=list(dict.fromkeys(s for s in re.split('[、，,；;\\n]+',data.get('aliases','').strip()) if s.strip()))
        start,end=data['source'],data['end']
        if not name or not fact or len(name)>60 or len(fact)>300 or len(''.join(aliases))>120:
            raise ValueError('请填写主题和事实，主题最多 60 字，别名合计 120 字，事实 300 字。')
        if type(start)!=int or type(end)!=int or not 0<=start<=b.get('sealed',0) or (end and end<=start):
            raise ValueError('来源只能是设定或定稿章，截止章需晚于来源。')
        rows.append(dict(id=secrets.token_hex(6),name=name,fact=fact,aliases=[s.strip() for s in aliases],
                         source=start,end=end,active=True))
    if sum(len(pin_text(x))+1 for x in rows if x['active'])>3000:
        raise ValueError('固定内容超过 3000 字，请先停用不再需要的条目。')
    local_write(key,'pins',rows)
    return rows

def previous_excerpt(key,rev,index,current):
    """Find the previous distinct excerpt without expanding every chapter."""
    with book(key) as c:
        last=None
        for version,blob in c.execute('SELECT rev,data FROM editions WHERE rev<? ORDER BY rev DESC',(rev,)):
            data=json.loads(zlib.decompress(blob))
            if index<0:
                text=data['plan']['outline']
            elif '_page_refs' in data:
                if index>=len(data['_page_refs']):
                    continue
                digest=data['_page_refs'][index]
                if digest==last:
                    continue
                last=digest
                found=c.execute('SELECT data FROM studio_pages WHERE hash=?',(digest,)).fetchone()
                if not found:
                    raise ValueError('历史章节缺失。')
                raw=zlib.decompress(found[0])
                if hashlib.sha256(raw).hexdigest()!=digest:
                    raise ValueError('历史章节校验失败。')
                text=json.loads(raw)['body']
            else:
                if index>=len(data['pages']):
                    continue
                text=data['pages'][index]['body']
            if text.strip()!=current.strip():
                return version,text
    raise ValueError('暂无内容不同的上一版，请在手改或精修后再比较。')
