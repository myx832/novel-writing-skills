"""Offline regression checks. No live model calls or real book data."""
import os, sys, tempfile, time
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

def run(root):
    os.environ['SHIYE_HOME']=root
    import studio as app, writer, directions, library, models
    spec=dict(wish='A B，C、A\nD',keywords=True,count=12,size=1500,genre='T',like='',avoid='',guidance=False)
    calls=[]
    def answer(kind,message,*args):
        calls.append(kind)
        if kind=='paths':
            return dict(options=[dict(title=str(i),story=str(i),draw='D',risk='R') for i in range(3)])
        assert kind in ('plan','more'), kind
        chapters=[dict(title=str(i+5 if kind=='more' else i),event='E',payoff='P') for i in range(7 if kind=='more' else 5)]
        if kind=='more':
            return dict(chapters=chapters)
        return dict(genre='T',theme='T',hook='H',intro='I',match=[],world='W',cast=[],clues=[],
                    titles=[dict(name='T',angle='A')],outline=str(len(calls)),ending='X',chapters=chapters,
                    volumes=[dict(title=str(i),plot='P',turn='T',end=i) for i in (2,12)])
    def submit(kind,**kw):
        with app.lock,app.db:
            app.api('start',dict(kind=kind,**kw))
        until=time.monotonic()+10
        while app.task['status']=='running' and time.monotonic()<until:
            time.sleep(.01)
        assert app.task['status']=='done',app.task
        if app.task['book']:
            return app.get(app.task['book'])
        return app.task.copy()
    with patch.object(writer,'cli',answer),patch.object(directions,'cli',answer),patch.object(models,'call',side_effect=AssertionError):
        options=submit('paths',spec=spec)
        assert not library.keys() and options['spec']['keywords']==list('ABCD')
        a=submit('plan',spec=spec,selected=options['options'][1],first=True,polish=True)
        assert not a['pages'] and a['plan']['volumes'][1]['start']==3
        assert a['spec']['selected']['title']=='1'
        b=submit('plan',repitch=True,id=a['id'],rev=a['rev'])
        assert b['id']!=a['id'] and 'selected' not in b['spec'] and app.get(a['id'])==a
        c=submit('plan',spec=dict(spec,keywords=False),first=True,polish=True)
        d=submit('more',id=c['id'],rev=c['rev'],all=True)
        assert len(d['plan']['chapters'])==12 and not d['pages']
        assert calls==['paths','plan','plan','plan','more']
        assert len(list(Path(root).glob('books/*/data/novel_memory.db')))==3
        updated=app.api('edit',dict(id=a['id'],rev=a['rev'],field='guidance',value='on'))
        assert updated['spec']['guidance'] and not app.get(b['id'])['spec']['guidance']
        app.remember('R',a['id'],'codex/A')
        assert library.memory(a['id']) and not library.memory(b['id'])
        for ends in [[],[0,12],[2,2,12],[3,2,12],[5,11],[True,12]]:
            try:
                writer.ranges(12,[dict(end=n) for n in ends])
            except ValueError:
                continue
            raise AssertionError(ends)
        for provider in models.PROVIDERS:
            cfg=dict(provider=provider,model='M',tip='U')
            assert models.hint(cfg,False,True)=='U'
            assert models.hint(cfg,True,True)!=models.hint(cfg,True,False)
    app.db.close()
    print('OK: compare, select, replan, no prose, batch, per-book isolation, volume validation, model hints')

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as folder:
        run(folder)
