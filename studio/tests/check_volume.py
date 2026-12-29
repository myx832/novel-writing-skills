import os,sys,time,tempfile,random
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory() as root:
    os.environ['SHIYE_HOME']=root
    import studio as s, library as lib
    from time import perf_counter as now
    import json,zlib
    t=now()
    spec=dict(count=1000,genre='T')
    plan=dict(titles=[dict(name="T")],genre="T",hook="T")
    b=s.save(s.create(spec,plan))
    rng=random.Random(121)
    with lib.book(b['id']) as c:
        for i in range(1,1001):
            token='K%04dA'%i
            v=token+''.join(chr(0x4e00+rng.randrange(900)) for j in range(3000-len(token)))
            b['pages'].append(dict(body=v,state='Z'))
            c.execute("INSERT INTO chapters(chapter_num,title,volume,word_count,delta_summary,tail_excerpt,updated_at) VALUES(?,?,?,?,?,?,?)",(i,str(i),1,len(v),'S','V','T'))
            c.executemany("INSERT INTO chunks(chapter_num,chunk_index,content) VALUES(?,?,?)",[(i,k,t) for k,t in enumerate(lib.engine.chunk_text(v))])
    print("ingest",round(now()-t,3))
    t=now()
    s.save(b)
    print("save",round(now()-t,3))
    t=now()
    for i in [12,512,998]:
        key='K%04dA'%i
        assert key in lib.recall(b['id'],1001,key)
    print("3 searches",round(now()-t,3))
    t=now()
    for _ in range(5):
        assert s.state()['books'][0]['pages']==1000
    print("5 shelf reads", round(now()-t,3))
    print("compressed bytes",len(zlib.compress(json.dumps(b,ensure_ascii=False).encode())))
    t=now()
    for i in range(10):
        b['name']=str(i)
        s.save(b)
    with lib.book(b['id']) as c:
        pages,physical=c.execute('SELECT count(*),sum(length(data)) FROM studio_pages').fetchone()
        snapshots=c.execute('SELECT sum(length(data)) FROM editions').fetchone()[0]
        assert pages==1000
        print('10 revisions',round(now()-t,3),'s, shared pages',pages,'payload bytes',physical+snapshots)
    assert lib.query(b['id'],2)['pages']==lib.query(b['id'])['pages']
    s.db.close()
