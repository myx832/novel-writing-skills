"""Run as a separate process. Fixed values only, no live model or user book."""
import copy, json, os, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import ExitStack

root = tempfile.TemporaryDirectory()
os.environ['SHIYE_HOME'] = root.name
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import studio as s, library as lib, writer as w, directions, models

cfg=dict(provider='codex',model='M',tip='')
spec=dict(wish='A B',keywords=True,like='',avoid='',count=6,size=500,genre='T')
items=[dict(title=str(i),event=str(i),payoff='P') for i in range(5)]
plan=dict(titles=[dict(name='N',angle='A')],theme='X',hook='H',intro='I',genre='T',
    match=[],world='W',cast=[],outline='X12',volumes=[dict(title='V',plot='P',turn='T',end=6)],
    clues=[],chapters=items,ending='E')

def fixture():
    b=s.create(copy.deepcopy(spec),copy.deepcopy(plan))
    b['plan']['volumes'][0]['start']=1
    b['pages']=[dict(body='AAA000',state='S',model='codex/M',signals=[],radar={})]
    return s.save(b)

def ref(b,**kw):
    return dict(id=b['id'],rev=b['rev'],**kw)

def facts(key):
    with lib.book(key) as c:
        c.executemany('INSERT INTO facts(topic,content,updated_at) VALUES(?,?,?)',
            [('NEEDLE','000','0')]+[('OTHER',str(i)+'Z'*120,'0') for i in range(85)])
        c.execute("INSERT INTO facts(topic,content,updated_at,valid_to_ch) VALUES('NEEDLE','EXPIRED','0',1)")

class Strict(unittest.TestCase):
    def setUp(self):
        self.stack=ExitStack()
        self.addCleanup(self.stack.close)
        self.cli=self.stack.enter_context(patch.object(w,'cli',side_effect=AssertionError('unexpected call')))
        self.stack.enter_context(patch('urllib.request.build_opener',side_effect=AssertionError('network')))
        self.stack.enter_context(patch.object(directions,'cli',side_effect=AssertionError('unexpected call')))
        s.stop.clear()
        s.task.clear()
        s.task.update(done=0)
        self.b=fixture()
        self.key=self.b['id']

    def test_01_broken_neighbor(self):
        other=fixture()
        path=lib.path(other['id'])
        old=path.read_bytes()
        try:
            path.write_bytes(b'000')
            st=s.state()
            self.assertIn(self.key,[b['id'] for b in st['books']])
            self.assertEqual(len(st.get('unavailable',[])),1)
        finally:
            path.write_bytes(old)

    def test_02_fact_query(self):
        facts(self.key)
        result=lib.recall(self.key,2,'NEEDLE')
        self.assertIn('NEEDLE',result)
        self.assertNotIn('OTHER',result)
        self.assertNotIn('EXPIRED',result)

    def test_03_chunk_priority(self):
        b=s.api('seal',ref(self.b,i=0))
        facts(self.key)
        self.assertIn('AAA000',lib.recall(self.key,2,'AAA000'))

    def test_04_no_false_hits(self):
        s.api('seal',ref(self.b,i=0))
        self.assertFalse(lib.recall(self.key,2,'NO-HITS'))
        self.assertFalse(lib.recall(self.key,2,'%'))

    def test_05_stopped_feedback(self):
        s.remember('R',self.key,'codex/M')
        s.api('memory',dict(scope=self.key,id=lib.memory(self.key)[0]['id']))
        s.remember('R',self.key,'codex/M')
        self.assertFalse(lib.memory(self.key)[0]['active'])

    def test_06_failed_edit_atomic(self):
        with patch.object(lib,'write',side_effect=OSError('disk')),self.assertRaises(OSError):
            s.api('edit',ref(self.b,i=0,field='body',value='AAA111'))
        self.assertEqual(s.get(self.key),self.b)
        self.assertFalse(lib.memory(self.key))

    def test_07_title_repeat(self):
        self.cli.side_effect=None
        self.cli.return_value=dict(titles=[dict(name='《Ｎ》',angle='A')])
        with self.assertRaises(ValueError):
            w.generate('titles',spec,plan,[],'',s.stop,cfg,[])

    def test_08_direction_repeat(self):
        opts=[dict(title=str(i),story=t,draw='D',risk='R') for i,t in enumerate(['A B。','ＡＢ','C'])]
        with patch.object(directions,'cli',return_value=dict(options=opts)),self.assertRaises(ValueError):
            directions.explore(spec,cfg,s.stop,[])

    def test_09_repeated_batch(self):
        self.cli.side_effect=None
        self.cli.return_value=dict(chapters=items[-1:])
        with self.assertRaises(ValueError):
            w.generate('more',spec,plan,[],'',s.stop,cfg,[])

    def test_10_new_direction_note(self):
        paths=[dict(title=str(i),story=str(i),draw='D',risk='R') for i in range(3)]
        with patch.object(directions,'cli',return_value=dict(options=paths)):
            s.work(dict(kind='paths',spec=spec,note='USER_CHANGE'),None)
        self.assertIn('USER_CHANGE',json.dumps(s.task['spec']))

    def test_11_replan_note(self):
        self.cli.side_effect=None
        self.cli.return_value=copy.deepcopy(plan)
        s.work(dict(kind='plan',note='USER_CHANGE'),self.b)
        new=s.get(s.task['book'])
        self.assertIn('USER_CHANGE',w.prompt('more',new['spec'],new['plan'],[],''))

    def test_12_wrong_review(self):
        self.cli.side_effect=None
        self.cli.return_value=dict(strength='S',fit='F',issues=[dict(quote='BBB',problem='P',fix='F')])
        with self.assertRaises(ValueError):
            w.generate('review',spec,plan,self.b['pages'],'',s.stop,cfg,[])

    def test_13_version_guard(self):
        sealed=s.api('seal',ref(self.b,i=0))
        for cmd,kw in [('restore',dict(version=1)),('edit',dict(i=0,field='body',value='X'))]:
            with self.assertRaises(ValueError):
                s.api(cmd,ref(sealed,**kw))
        with self.assertRaises(ValueError):
            s.api('edit',ref(self.b,field='name',value='N2'))

    def test_14_cancel_before_save(self):
        def reply(*args):
            s.stop.set()
            return copy.deepcopy(plan)
        self.cli.side_effect=reply
        keys=lib.keys()
        with self.assertRaises(ValueError):
            s.work(dict(kind='plan',spec=spec),None)
        self.assertEqual(keys,lib.keys())

    def test_15_partial_batch(self):
        self.b['spec']['count']=16
        self.cli.side_effect=[dict(chapters=[dict(title=str(i),event=str(i),payoff='P') for i in range(5,15)]),ValueError('stop')]
        with self.assertRaises(ValueError):
            s.work(dict(kind='more',all=True),self.b)
        self.assertEqual(len(s.get(self.key)['plan']['chapters']),15)

    def test_16_empty_choice(self):
        self.cli.side_effect=None
        self.cli.return_value=dict(plan,titles=[])
        with self.assertRaises(ValueError):
            w.generate('plan',spec,None,[],'',s.stop,cfg,[])

    def test_17_model_feedback(self):
        s.remember('R',self.key,'codex/M')
        m=lib.memory(self.key)
        self.assertEqual(s.craft.recall(m,self.key,'codex/M'),['R'])
        self.assertFalse(s.craft.recall(m,self.key,'codex/B'))
        self.assertFalse(s.craft.recall(m,fixture()['id'],'codex/M'))

    def test_18_long_rule(self):
        s.remember('X'*700,self.key,'all')
        s.remember('X'*700,self.key,'all')
        self.assertEqual(len(lib.memory(self.key)),1)
        self.assertEqual(len(lib.memory(self.key)[0]['rule']),700)

    def test_19_model_protocols(self):
        schema=w.SCHEMAS['titles']
        result=dict(titles=plan['titles'])
        for name,(_,url,env,_) in models.PROVIDERS.items():
            if name=='codex':
                continue
            with self.subTest(name=name),patch.dict(os.environ,{env:'fake'} if env else {}),patch.dict(models.PROVIDERS,{name:('T',url or 'http://localhost/test',env,'') }):
                config=dict(cfg,provider=name)
                req=models.request_parts(config,'MARKER',schema)
                self.assertIn('MARKER',req.data.decode())
                raw=json.dumps(result)
                payload={'claude':dict(content=[dict(type='tool_use',input=result)]),
                  'gemini':dict(candidates=[dict(content=dict(parts=[dict(text=raw)]))]),
                  'ollama':dict(message=dict(content=raw))}.get(name,dict(choices=[dict(message=dict(content=raw))]))
                with patch('urllib.request.build_opener') as opener:
                    opener.return_value.open.return_value.__enter__.return_value.read.return_value=json.dumps(payload).encode()
                    self.assertEqual(models.call(config,'MARKER',schema),result)

    def test_20_rollback_after_feedback(self):
        import sqlite3
        with lib.book(self.key) as c:
            c.execute("""CREATE TRIGGER test_abort BEFORE INSERT ON editions
                      BEGIN SELECT RAISE(ABORT,'rollback'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            s.api('edit',ref(self.b,i=0,field='body',value='BBB000'))
        self.assertEqual(s.get(self.key),self.b)
        self.assertFalse(lib.memory(self.key))

    def test_21_query_boundary(self):
        self.b['pages'][0]['body']='X'*319+'港湾甲'+'Y'*400
        self.b=s.save(self.b)
        s.api('seal',ref(self.b,i=0))
        self.assertIn('港湾甲',lib.recall(self.key,2,'港湾甲'))

    def test_22_no_future_facts(self):
        with lib.book(self.key) as c:
            c.executemany("""INSERT INTO facts(topic,content,source_ch,truth_level,updated_at)
                VALUES('MARKER',?,?,?,'T')""",[('FUTURE',10,'CANON_FACT'),('DRAFT',1,'RUMOR'),('VALID',1,'CANON_FACT')])
        for q in ('MARKER',''):
            text=lib.recall(self.key,3,q)
            self.assertIn('VALID',text)
            self.assertNotIn('FUTURE',text)
            self.assertNotIn('DRAFT',text)

    def test_23_nonblocking_overlap(self):
        opts=[dict(title=str(i),story=t,draw='D',risk='R') for i,t in enumerate(
            ['甲甲 '+('A1 → B2 → C3 → D4 → E5')+' 戊戊','乙乙 '+('A1 → B2 → C3 → D4 → E5')+' 己己','Z9'])]
        with patch.object(directions,'cli',return_value=dict(options=opts)):
            s.work(dict(kind='paths',spec=spec),None)
        self.assertEqual(len(s.task['options']),3)
        self.assertTrue(s.task.get('warnings'))

    def test_24_no_prose_in_plan(self):
        self.b['pages'][0]['body']='EXCLUDED'
        self.cli.side_effect=None
        self.cli.return_value=copy.deepcopy(plan)
        s.work(dict(kind='plan',note='CHANGE'),self.b)
        self.assertEqual(self.cli.call_count,1)
        self.assertNotIn('EXCLUDED',self.cli.call_args.args[1])

    def test_25_pending_edit_guard(self):
        edited=s.api('edit',ref(self.b,i=0,field='body',value='CCC111'))
        for op in ('draft','more','revise'):
            with patch('threading.Thread.start'),self.assertRaises(ValueError):
                s.api('start',ref(edited,kind=op))
        with self.assertRaises(ValueError):
            s.api('seal',ref(edited,i=0))

    def test_26_unrelated_options(self):
        opts=[dict(title=str(i),story=t,draw='D',risk='R') for i,t in enumerate(
            ['ABCD 012345678910','XYZJ 话题一二三四五六','Test GEOM-QWER'])]
        with patch.object(directions,'cli',return_value=dict(options=opts)):
            s.work(dict(kind='paths',spec=spec),None)
        self.assertFalse(s.task.get('warnings'))

    def test_27_nonexistent_history(self):
        with self.assertRaises(ValueError):
            s.api('restore',ref(self.b,version=500))
        self.assertEqual(self.b,s.get(self.key))

    def test_28_compatible_model(self):
        self.assertEqual(models.hint(dict(cfg,provider='compatible',model='gpt-test'),True,True),
                         models.hint(dict(cfg,provider='openai'),True,True))
        self.assertEqual(models.hint(dict(cfg,provider='compatible',model='deepseek-test'),False,True),'')

    def test_29_early_mentioned_fact(self):
        with lib.book(self.key) as c:
            c.executemany("INSERT INTO facts(topic,content,source_ch,updated_at) VALUES(?,?,?,?)",
                 [('TARGET','UNIQUE_FACT',0,'T')]+[(str(i),'NOISE',1,'T') for i in range(80)])
        self.b['plan']['chapters'][1]['event']='TARGET'
        with patch.object(w,'generate',side_effect=ValueError('capture')) as gen:
            with self.assertRaises(ValueError):
                s.work(dict(kind='draft'),self.b)
            self.assertIn('UNIQUE_FACT',str(gen.call_args.args[-1]))

    def test_30_repeated_action_cancel(self):
        s.task.update(serial=99,status='running')
        s.api('cancel',dict(serial=98))
        self.assertFalse(s.stop.is_set())
        s.api('cancel',dict(serial=99))
        self.assertTrue(s.stop.is_set())

    def test_31_prose_omitted_from_title_request(self):
        self.b['pages'][0]['body']='EXCLUDED'
        self.cli.side_effect=None
        self.cli.return_value=dict(titles=[dict(name='ZZZ',angle='A')])
        s.work(dict(kind='titles'),self.b)
        self.assertEqual(self.cli.call_count,1)
        self.assertNotIn('EXCLUDED',self.cli.call_args.args[1])

    def test_32_inconsistent_id_rejected(self):
        other=fixture()
        path=lib.path(other['id'])
        old=path.read_bytes()
        try:
            path.write_bytes(lib.path(self.key).read_bytes())
            with self.assertRaises(ValueError):
                lib.query(other['id'])
        finally:
            path.write_bytes(old)

if __name__=='__main__':
    try:
        unittest.main(verbosity=2)
    finally:
        s.db.close()
        root.cleanup()
