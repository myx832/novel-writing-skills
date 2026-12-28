#!/usr/bin/env python3
"""拾页 本地写作服务。Python 3.9+，仅监听回环接口。"""
import json, os, secrets, sqlite3, sys, threading, time, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import writer, craft, models, library, directions

ROOT=Path(__file__).resolve().parent
HOME=Path(os.getenv('SHIYE_HOME') or Path.home()/'Library/Application Support/Shiye')
HOME.mkdir(mode=0o700,parents=True,exist_ok=True)
os.umask(0o077)
db=sqlite3.connect(HOME/'studio.sqlite',check_same_thread=False)
db.execute('CREATE TABLE IF NOT EXISTS items(id TEXT PRIMARY KEY, data TEXT)')

lock=threading.RLock()
secret=secrets.token_urlsafe(32)
stop=threading.Event()
task={}
serial=0

def dump(x):
    return json.dumps(x,ensure_ascii=False,allow_nan=False)

def get(key,default=None):
    if key.startswith('b-'):
        return library.query(key)
    row=db.execute('SELECT data FROM items WHERE id=?',(key,)).fetchone()
    if row:
        return json.loads(row[0])
    if default is None:
        raise ValueError('找不到这部作品。')
    return default

def put(key,value):
    db.execute('INSERT OR REPLACE INTO items VALUES (?,?)',(key,dump(value)))
def stamp():
    return int(time.time()*1000)

def save(book,confirm=False):
    book.update(rev=book.get('rev',0)+1,time=stamp())
    library.write(book,confirm)
    return book

def prefs():
    return get('prefs',dict(like='',avoid='',routes={k:dict(provider='codex',model='',tip='') for k in ['plan','draft','review']},learn=True))

def remember(rule,scope,model):
    if not rule.strip():
        return
    memory=library.memory(scope) if scope!='all' else get('memory',[])
    for row in memory:
        if (row['rule'],row['scope'],row['model'])==(rule,scope,model):
            row.update(count=row['count']+1,time=stamp(),active=True)
            break
    else:
        memory.append(dict(rule=rule[:600],scope=scope,model=model,time=stamp(),active=True,count=1,id=secrets.token_hex(6)))
    if scope=='all': put('memory',memory)
    else: library.set_memory(scope,memory)

def state():
    books=[]
    for key in library.keys():
        b=library.query(key)
        books.append(dict(id=b['id'],time=b['time'],name=b['name'],genre=b['plan']['genre'],count=b['spec']['count'],
                          pages=len(b['pages']),intro=b['plan']['hook'],demo=b.get('demo',False)))
    available=models.available()
    available['codex']['ready']=bool(writer.CODEX)
    return dict(books=sorted(books,key=lambda b:-b['time']),prefs=prefs(),providers=available,
                memory=sorted(get('memory',[]),key=lambda m:-m['time']),task=task)

def check_book(data):
    key=data['id']
    if not key.startswith('b-'):
        raise ValueError('作品编号错误')
    book=get(key)
    if book['rev']!=data['rev']:
        raise ValueError('已有新版本，请重开这本书后再操作。')
    return book

def validate_spec(s):
    if not s['wish'].strip() or type(s["count"]) is not int or type(s["size"]) is not int or not 1<=s['count']<=1500 or not 500<=s['size']<=6000:
        raise ValueError('请填写阅读愿望，章数范围 1–1500，章长范围 500–6000。')
    if s.get('keywords') and not directions.words(s['wish']):
        raise ValueError('请输入至少一个关键词。')
    for key in ['like','wish','avoid','genre']:
        if not isinstance(s[key],str) or len(s[key])>5000:
            raise ValueError('输入过长，请缩短至 5000 字以内。')

def create(spec,plan,demo=False):
    return dict(id='b-'+secrets.token_hex(10),name=plan['titles'][0]['name'],spec=spec,plan=plan,pages=[],demo=demo)

def safe_pages(pages):
    return [dict(state=p['state'],body=p['body']) for p in pages]

def route_id(config):
    return config['provider']+'/'+(config['model'] or '默认')

def work(data,b):
    action=data['kind']
    spec=dict(b['spec'] if b else data['spec'])
    if action=='plan' and data.get('repitch'):
        spec.pop('selected',None)
    with lock:
        settings=prefs()
    note=data.get('note','')
    if spec.get('keywords'):
        spec['keywords']=directions.words(spec['wish'])
    if action=='paths':
        cfg=settings['routes']['plan']
        with lock:
            task.update(message='比较三个不同的故事方向',model=route_id(cfg))
            rules=craft.recall(get('memory',[]),'',route_id(cfg))
        paths=directions.explore(spec,cfg,stop,rules,data.get('previous'),note)
        if stop.is_set():
            raise ValueError('已停止。')
        with lock:
            task.update(options=paths,spec=spec)
        return
    if action=='plan' and data.get('selected'):
        spec['selected']=data['selected']
    def run(kind,extra=''):
        stage={'review':'review','draft':'draft','revise':'draft'}.get(kind,'plan')
        config=settings['routes'][stage]
        key=route_id(config)
        with lock:
            if stop.is_set():
                raise ValueError('已取消，已完成的内容保留。')
            task['message']=dict(plan='构思书名与全书大纲',titles='重拟书名',draft='写第 %d 章'%((len(b['pages']) if b else 0)+1),
                more='展开后续章纲',revise='修改人物语言与场景',review='逐段审读与核对偏好')[kind]
            task['model']=key
            rules=craft.recall(get('memory',[])+library.memory(b['id'] if b else ''),b['id'] if b else '',key)
            if spec.get('guidance') and kind in ('draft','review','revise'):
                _,guide=library.guidance(config['provider'],spec['genre'],config['model'])
                rules.append('下列条目只供有需要时参考，所有节拍和数字建议均可舍弃。'+guide)
            if b and kind in ('draft','revise','review','more'):
                rules.append(library.recall(b['id'],len(b['pages'])+int(kind!='review' and kind!='revise')))
        pages=safe_pages(b['pages']) if b and kind!='plan' else []
        plan=dict(b['plan'],selectedTitle=b['name']) if b else None
        v=writer.generate(kind,spec,plan,pages,note+'\n'+extra,stop,config,rules)
        if stop.is_set():
            raise ValueError('已取消，已完成的内容保留。')
        return v,key
    def checkpoint():
        with lock,db:
            if stop.is_set():
                raise ValueError('已停止。')
            if b.get('rev',0) and get(b['id'])['rev']!=b['rev']:
                raise ValueError('已有其他修改，停止覆盖。')
            save(b)
            task.update(book=b['id'],done=task['done']+1)
    def expand():
        v,_=run('more')
        b['plan']['chapters'].extend(v['chapters'])
        checkpoint()
    def review():
        page=b['pages'][-1]
        v,key=run('review','本地检测提示，仅供参考：'+dump(page['signals'])+dump(page.get('radar',{})))
        page.update(review=v,editor=key)
        checkpoint()
    def page(rewrite=False):
        p=b['pages']
        if not rewrite and len(p)>=spec['count']:
            raise ValueError('已达到全书计划章数。')
        if not rewrite and len(p)>=len(b['plan']['chapters']):
            expand()
        extra=''
        if rewrite:
            extra=dump(dict(审稿=p[-1].get('review'),提示=p[-1]['signals']))
        v,key=run('revise' if rewrite else 'draft',extra)
        if len(v['body'])<spec['size']*.55:
            v['length_note']='篇幅明显短于预期，请检查是否完整。'
        if rewrite:
            p.pop()
        cfg=settings['routes']['draft']
        tag,_=library.guidance(cfg['provider'],spec['genre'],cfg['model'])
        v.update(model=key,signals=craft.audit(v['body'],p),radar=library.radar(v['body'],tag),tag=tag)
        p.append(v)
        checkpoint()
    if action=='plan':
        result,key=run('plan')
        if b and data.get('repitch') and result['outline'].strip()==b['plan']['outline'].strip():
            raise ValueError('总纲与原版相同，未新增副本，请重试。')
        b=create(spec,result)
        b['planner']=key
        b['instruction']=note
        checkpoint()
    elif action=='titles':
        v,_=run('titles')
        b['plan']['titles']=v['titles']
        checkpoint()
    elif action=='more':
        if len(b['plan']['chapters'])<spec['count']:
            expand()
        while data.get('all') and len(b['plan']['chapters'])<spec['count']:
            expand()
    elif action=='review':
        review()
    elif action in ('draft','revise'):
        for i in range(max(1,min(int(data.get('amount',1)),spec['count']-len(b['pages']),10))):
            page(action=='revise')
            if data.get('polish'):
                review()
                if b['pages'][-1]['review']['issues']:
                    page(True)
                    review()
                    if b['pages'][-1]['review']['issues']:
                        raise ValueError('复核仍有疑点，保留候选并暂停。请查看审稿。')

def worker(data,b):
    try:
        work(data,b)
        with lock:
            task['status']='done'
    except Exception as e:
        with lock:
            task.update(status='error',message=str(e) if type(e)==ValueError else '生成中断，请核对输入和模型设置。')

def api(command,data):
    global serial
    if command=='state':
        return state()
    if command=='poll':
        return task
    if command=='notes':
        return library.memory(data['id'])
    if command=='search':
        b=check_book(data)
        return dict(result=library.recall(b['id'],len(b['pages'])+1,data.get('query','').strip()))
    if command=='open':
        if not data['id'].startswith('b-'):
            raise ValueError('编号无效')
        b=get(data['id'])
        if 'version' in data:
            b=library.query(b['id'],data['version'])
        return b
    if command=='cancel':
        if data['serial']==task.get('serial'):
            stop.set()
            task['message']='正在停止，当前调用可能仍计费'
        return task
    if task.get('status')=='running':
        raise ValueError('生成进行中，完成或停止后再修改。')
    if command=='prefs':
        for stage in ['plan','draft','review']:
            c=data['routes'][stage]
            if c['provider'] not in models.PROVIDERS or (c['provider']!='codex' and not c['model'].strip()):
                raise ValueError('请填入服务商控制台显示的准确模型 ID。')
            if c['model'].startswith('-') or len(c['model'])>150:
                raise ValueError('模型 ID 无效')
        put('prefs',data)
    elif command=='memory':
        if 'rule' in data:
            if data['scope']!='all':
                get(data['scope'])
            remember(data['rule'],data['scope'],data['model'])
        else:
            scope=data['scope']
            records=get('memory',[]) if scope=='all' else library.memory(scope)
            for m in records:
                if m['id']==data['id']:
                    m['active']=not m['active']
            if scope=='all': put('memory',records)
            else: library.set_memory(scope,records)
    elif command=='start':
        b=check_book(data) if data.get('id') else None
        if data['kind'] not in ('plan','paths','titles','more','review','revise','draft') or (not b and data['kind'] not in ('plan','paths')):
            raise ValueError('请先开书')
        validate_spec(b['spec'] if b else data['spec'])
        if b and data['kind']=='revise' and len(b['pages'])==b.get('sealed',0):
            raise ValueError('已定稿章节不可覆盖。')
        if b and data['kind'] in ('draft','more') and any(p.get('pending') for p in b['pages']):
            raise ValueError('正文有改动，请先核对并保存修改章的章末状态。')
        if data['kind'] in ('review','revise') and not b['pages']:
            raise ValueError('请先生成正文')
        serial+=1
        task.clear()
        stop.clear()
        task.update(serial=serial,status='running',message='准备资料',model='',done=0,book=b['id'] if b else '',kind=data['kind'],time=stamp())
        threading.Thread(target=worker,args=(data,b),daemon=True).start()
        return task
    elif command=='seal':
        b=check_book(data)
        n=b.get('sealed',0)
        if data['i']!=n or n>=len(b['pages']) or b['pages'][n].get('pending'):
            raise ValueError('请按顺序定稿并核实章末状态。')
        b['sealed']=n+1
        return save(b,True)
    elif command=='edit':
        b=check_book(data)
        field=data['field']
        value=data['value'].strip()
        if not value:
            raise ValueError('内容不能为空')
        if field in ('body','state','title','event','payoff') and (type(data['i']) is not int or data['i']<b.get('sealed',0)):
            raise ValueError('不能改动已定稿章节。')
        if field=='guidance' and value in ('on','off'):
            b['spec']['guidance']=value=='on'
        elif field=='name':
            b['name']=value[:120]
        elif field in ('intro','hook','outline','ending','theme','world'):
            b['plan'][field]=value
        elif field in ('event','title','payoff'):
            b['plan']['chapters'][data['i']][field]=value
        elif field in ('body','state'):
            i=data['i']
            p=b['pages'][i]
            if field=='body':
                if prefs()['learn'] and not b.get('demo'):
                    rule=craft.learn_diff(p['body'],value)
                    remember(rule,b['id'],p['model'])
                p.update(signals=craft.audit(value,b['pages'][:i]),pending=True,radar=library.radar(value,p.get('tag','gpt')))
                p.pop('review',None)
                p.pop('length_note',None)
            else:
                p.pop('pending',None)
            p[field]=value
        else:
            raise ValueError('不支持的修改')
        return save(b)
    elif command=='restore':
        b=check_book(data)
        old=api('open',data)
        if old.get('sealed',0)!=b.get('sealed',0):
            raise ValueError('该版本跨过定稿记录，禁止回退。')
        old['rev']=b['rev']
        return save(old)
    else:
        raise ValueError('未知操作')
    return state()

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*a):
        pass
    def respond(self,status,mime,body):
        self.send_response(status)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(body)
    def do_GET(self):
        name=self.path.split('?')[0][1:] or 'index.html'
        if name not in ('index.html','app.js','app.css','coast.svg','mark.svg'):
            return self.send_error(404)
        mime={'html':'text/html','js':'application/javascript','css':'text/css','svg':'image/svg+xml'}[name.split('.')[-1]]
        self.respond(200,mime,(ROOT/'web'/name).read_bytes())
    def do_POST(self):
        if (self.headers.get('Host')!=address or self.headers.get('Origin')!='http://'+address
            or not secrets.compare_digest(self.headers.get('X-Studio',''),secret)):
            return self.send_error(403)
        try:
            size=int(self.headers.get('Content-Length',0))
            if not 0<size<=2000000:
                raise ValueError('请求过大')
            data=json.loads(self.rfile.read(size))
            with lock,db:
                out=dump(api(self.path.strip('/'),data))
            self.respond(200,'application/json',out.encode())
        except Exception as e:
            self.respond(400,'application/json',dump({'error':str(e) if type(e)==ValueError else '请检查输入或本机存储。'}).encode())

if __name__=='__main__':
    import fcntl
    single=(HOME/'app.lock').open('a+')
    try:
        fcntl.flock(single,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:
        single.seek(0)
        url=single.read().strip()
        if url.startswith('http://127.0.0.1:'):
            webbrowser.open(url)
        sys.exit()
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    address='127.0.0.1:'+str(server.server_port)
    url='http://'+address+'/#'+secret
    single.seek(0)
    single.truncate()
    single.write(url)
    single.flush()
    def terminate(*_):
        stop.set()
        time.sleep(1.1)
        raise SystemExit()
    import signal
    signal.signal(signal.SIGTERM,terminate)
    if '--native' in sys.argv:
        print(url,flush=True)
    else:
        webbrowser.open(url)
    try:
        server.serve_forever()
    finally:
        stop.set()
