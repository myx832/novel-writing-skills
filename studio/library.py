"""One directory, SQLite database and feedback store per project."""
from pathlib import Path
import re, sys, json, tempfile, os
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

def query(key,version=None):
    with book(key) as c:
        r=c.execute('SELECT data FROM editions ORDER BY rev DESC LIMIT 1' if version is None else
                    'SELECT data FROM editions WHERE rev=?',() if version is None else (version,)).fetchone()
        if not r:
            raise ValueError('未找到这个版本。')
        import zlib
        return json.loads(zlib.decompress(r[0]))

def write(b,confirmed=False):
    import zlib
    key=b['id']
    with book(key,b['rev']==1) as c:
        c.execute('INSERT OR REPLACE INTO meta(key,value) VALUES (?,?)',('title',b['name']))
        if confirmed:
            n=b['sealed']
            page=b['pages'][n-1]
            title=b['plan']['chapters'][n-1]['title']
            volume=next(i for i,v in enumerate(b['plan']['volumes'],1) if n<=v['end'])
            c.execute('INSERT INTO chapters(chapter_num,title,volume,word_count,delta_summary,tail_excerpt,updated_at) VALUES(?,?,?,?,?,?,?)',
                      (n,title,volume,engine.pure_word_count(page['body']),page['state'],page['body'][-480:],engine.now_iso()))
            c.executemany('INSERT INTO chunks(chapter_num,chunk_index,content) VALUES(?,?,?)',
                          [(n,i,s) for i,s in enumerate(engine.chunk_text(page['body']))])
        c.execute('INSERT INTO editions VALUES(?,?)',(b['rev'],zlib.compress(json.dumps(b,ensure_ascii=False).encode())))


def memory(key):
    if not key:
        return []
    with book(key) as c:
        row=c.execute('SELECT data FROM feedback').fetchone()
        return json.loads(row[0]) if row else []

def set_memory(key,rows):
    with book(key) as c:
        c.execute('DELETE FROM feedback')
        c.execute('INSERT INTO feedback VALUES (?)',(json.dumps(rows,ensure_ascii=False),))

def recall(key,n,keyword=''):
    with book(key) as c:
        rows=c.execute("""SELECT topic,content FROM facts WHERE truth_level='CANON_FACT'
             AND valid_from_ch<=? AND (valid_to_ch IS NULL OR valid_to_ch>=?) AND source_ch<?
             ORDER BY source_ch DESC LIMIT 60""",(n,n,n)).fetchall()
        recent=c.execute("SELECT chapter_num,delta_summary FROM chapters WHERE chapter_num<? ORDER BY chapter_num DESC LIMIT 5",(n,)).fetchall()
        out=[f'确证：{t} {s}' for t,s in rows]
        out.extend(f'第{i}章：{s}' for i,s in recent)
        if keyword:
            out.extend('原文：'+x['content'] for x in engine.search_chunks(c,keyword,5) if x['chapter_num']<n)
        return '\n'.join(out)[:5500]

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
