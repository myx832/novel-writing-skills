#!/usr/bin/env python3
"""拾页 本地写作服务。Python 3.9+，仅监听回环接口。"""
import json, os, secrets, sqlite3, sys, threading, time, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import writer, craft, models, library, directions, reader, taste, calibration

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

def save(book,confirm=False,feedback=None):
    book.update(rev=book.get('rev',0)+1,time=stamp())
    library.write(book,confirm,feedback)
    return book

def prefs():
    return get('prefs',dict(like='',avoid='',routes={k:dict(provider='codex',model='',tip='') for k in ['plan','draft','review']},learn=True))

def updated_memory(rule,scope,model):
    if not rule.strip():
        raise ValueError('请填写反馈。')
    rule=rule.strip()
    if len(rule)>5000:
        raise ValueError('反馈超过 5000 字，请分条保存。')
    memory=library.memory(scope) if scope!='all' else get('memory',[])
    for row in memory:
        if (row['rule'],row['scope'],row['model'])==(rule,scope,model):
            if row['active']:
                row.update(count=row['count']+1,time=stamp())
            break
    else:
        memory.append(dict(rule=rule,scope=scope,model=model,time=stamp(),active=True,count=1,id=secrets.token_hex(6)))
    return memory

def remember(rule,scope,model):
    memory=updated_memory(rule,scope,model)
    if scope=='all': put('memory',memory)
    else: library.set_memory(scope,memory)

def state():
    books,unavailable=library.shelf()
    available=models.available()
    available['codex']['ready']=bool(writer.CODEX)
    return dict(books=books,unavailable=unavailable,prefs=prefs(),providers=available,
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
    if action in ('assess','probe','contrast','calibrate'):
        with lock:
            cfg=prefs()['routes'][data['stage'] if action in ('probe','calibrate') else 'review']
            task['model']=route_id(cfg)
        def progress(msg):
            with lock:
                task.update(message=msg)
        if action=='calibrate':
            result=calibration.run(cfg,stop,progress)
            with lock,db:
                record=dict(result,model=route_id(cfg),time=stamp())
                put('calibration',[record]+get('calibration',[])[:9])
                task.update(calibration=record)
        elif action=='probe':
            progress('测试已保存岗位 · 仅发送固定字段')
            elapsed=reader.probe(cfg,stop)
            with lock:
                task.update(elapsed=elapsed,stage=data['stage'])
        elif action=='contrast':
            progress('比较情节成因、人物选择与后果')
            src={f'方向{i+1}':option['story'] for i,option in enumerate(data['options'])}
            result=reader.evaluate('contrast',src,cfg,stop,{k:data['spec'].get(k) for k in ('wish','genre','like','avoid','feedback')})
            with lock:
                task.update(comparison=result,options=data['options'],spec=data['spec'],warnings=directions.overlaps(data['options']))
        else:
            def commit(result):
                with lock:
                    if stop.is_set():
                        raise ValueError('已停止。')
                    library.local_write(b['id'],'reader.'+str(data['i']),result)
                    task.update(done=task['done']+1,index=data['i'])
            taste.assess(b,data['i'],cfg,stop,progress,commit)
        return
    spec=dict(b['spec'] if b else data['spec'])
    if action=='plan' and data.get('repitch'):
        spec.pop('selected',None)
    with lock:
        settings=prefs()
    note=data.get('note','')
    if spec.get('keywords'):
        spec['keywords']=directions.words(spec['wish'])
    if action in ('plan','paths') and note.strip():
        spec['feedback']=[*spec.get('feedback',[]),note.strip()]
    if action=='paths':
        cfg=settings['routes']['plan']
        with lock:
            task.update(message='比较三个不同的故事方向',model=route_id(cfg))
            rules=craft.recall(get('memory',[]),'',route_id(cfg))
        paths=directions.explore(spec,cfg,stop,rules,data.get('previous'),note)
        if stop.is_set():
            raise ValueError('已停止。')
        with lock:
            task.update(options=paths,spec=spec,warnings=directions.overlaps(paths,data.get('previous')))
        return
    if action=='plan' and data.get('selected'):
        spec['selected']=data['selected']
    used={}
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
            bid=b['id'] if b else ''
            notes=library.memory(bid)
            # Raw edit examples must not leak into planning or review.
            notes=[r for r in notes if (stage=='draft' and settings.get('learn')) or not
                   (r.get('auto') or r['rule'].startswith('作者将「'))]
            rules=craft.recall(get('memory',[])+notes,bid,key)
            signals=taste.guidance(bid,stage,key) if settings.get('learn') and kind!='titles' else []
            used[kind]=[r['lens'] for r in signals]
            for r in signals:
                rules.append('曾获本人认可，仅当适合当前场景时参考。'+r['hint'])
            if spec.get('guidance') and kind in ('draft','review','revise'):
                _,guide=library.guidance(config['provider'],spec['genre'],config['model'])
                rules.append('下列条目只供有需要时参考，所有节拍和数字建议均可舍弃。'+guide)
            if b and kind in ('draft','revise','review','more'):
                chapter=len(b['pages'])+int(kind in ('draft','more'))
                outlines=b['plan']['chapters']
                if kind=='more':
                    chapter=len(outlines)+1
                    focus=outlines[-3:]
                else:
                    focus=outlines[max(0,chapter-1):chapter]
                topic_text=' '.join(x for item in focus for x in item.values() if isinstance(x,str))
                rules.append(library.recall(b['id'],chapter,focus=topic_text))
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
        for c in v['chapters']:
            c['applied']=used.get('more',[])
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
        v.update(applied=used.get('revise' if rewrite else 'draft',[]),model=key,signals=craft.audit(v['body'],p),radar=library.radar(v['body'],tag),tag=tag)
        p.append(v)
        checkpoint()
    if action=='plan':
        result,key=run('plan','另选故事的起因或关系，旧版只用于避重。' if data.get('repitch') else '')
        if b and data.get('repitch') and writer.fingerprint(result['outline'])==writer.fingerprint(b['plan']['outline']):
            raise ValueError('总纲与原版相同，未新增副本，请重试。')
        b=create(spec,result)
        b['planner']=key
        b['applied']=used.get('plan',[])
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
    if command=='calibrations':
        return get('calibration',[])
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
    if command in ('insight','respond','undo','mute','pin','pair','choosePair'):
        b=check_book(data)
        key=b['id']
        i=data.get('i',-1)
        if type(i)!=int or not -1<=i<len(b['pages']):
            raise ValueError('评审范围无效。')
        if command=='pair':
            return taste.pair(b,i)
        if command=='choosePair':
            if not prefs()['learn']:
                raise ValueError('请先开启偏好学习。')
            return taste.choose(b,i,data['versions'],data['choice'],data['lens'],data.get('reason',''))
        if command=='respond':
            if not prefs()['learn']:
                raise ValueError('请先开启偏好学习。')
            taste.respond(b,i,data['token'],data['row'],data['value'],data.get('reason',''))
        if command=='undo':
            taste.undo(key,data['uid'])
        if command=='mute':
            taste.toggle(key,data['uid'])
        if command=='pin':
            return library.pin_change(b,data)
        return dict(report=taste.report(b,i),trends=taste.trends(key),log=taste.log(key)[-60:],
                    pins=library.pins(key),lenses=list(taste.LENSES))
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
            scope=data['scope']
            records=get('memory',[]) if scope=='all' else library.memory(scope)
            if any(not r['active'] and r['model']==data['model'] and r['rule']==data['rule'].strip() for r in records):
                raise ValueError('这条反馈已停用。需要恢复时，请到原记录点击启用。')
            remember(data['rule'],scope,data['model'])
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
        kind=data['kind']
        if kind in ('probe','calibrate') and data.get('stage') not in ('plan','draft','review'):
            raise ValueError('无此岗位')
        if kind=='assess' and (not b or type(data.get('i'))!=int or not -1<=data['i']<len(b['pages'])):
            raise ValueError('评审对象不存在')
        if kind=='contrast' and (len(data['options'])!=3 or not all(isinstance(x.get('story'),str) for x in data['options'])):
            raise ValueError('请选择三个方向。')
        if kind not in ('plan','paths','titles','more','review','revise','draft','assess','probe','contrast','calibrate') or (not b and kind not in ('plan','paths','probe','contrast','calibrate')):
            raise ValueError('请先开书')
        if kind not in ('probe','calibrate'):
            validate_spec(b['spec'] if b else data['spec'])
        if b and data['kind']=='revise' and len(b['pages'])==b.get('sealed',0):
            raise ValueError('已定稿章节不可覆盖。')
        if b and data['kind'] in ('draft','more','revise') and any(p.get('pending') for p in b['pages']):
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
        feedback=None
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
            if field=='outline':
                b['applied']=[]
        elif field in ('event','title','payoff'):
            b['plan']['chapters'][data['i']][field]=value
        elif field in ('body','state'):
            i=data['i']
            p=b['pages'][i]
            if field=='body':
                if prefs()['learn'] and not b.get('demo'):
                    feedback=library.memory(b['id'])
                    for rule in craft.learn_diffs(p['body'],value):
                        if not any(r['rule']==rule and r['model']==p['model'] for r in feedback):
                            feedback.append(dict(id=secrets.token_hex(6),active=False,auto=True,
                                time=stamp(),count=1,scope=b['id'],rule=rule,model=p['model']))
                p.update(signals=craft.audit(value,b['pages'][:i]),pending=True,radar=library.radar(value,p.get('tag','gpt')))
                p.pop('review',None)
                p.pop('length_note',None)
            else:
                p.pop('pending',None)
            if field=='body':
                p['applied']=[]
            p[field]=value
        else:
            raise ValueError('不支持的修改')
        return save(b,feedback=feedback)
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
