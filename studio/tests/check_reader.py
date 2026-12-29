"""Offline checks. Run in its own process with synthetic books only."""
import unittest, json, copy, zlib
from unittest.mock import patch
from check_strict import root,s,lib,w,fixture,ref,cfg,spec,plan
import taste,reader,calibration

def quote(k='总纲',q='X12'):
    return dict(source=k,quote=q)
def impression():
    return dict(response='S',keep=[quote()],drift=[])
def finding():
    return dict(lens='声音',observation='A',option='B',tradeoff='C',evidence=[quote()])
def critique():
    return dict(preserve='N',findings=[finding()])

class Reader(unittest.TestCase):
    def setUp(self):
        s.stop.clear()
        s.task.clear()
        s.task.update(done=0)
        self.b=fixture()
        self.b.update(planner='codex/M')
        self.b['spec']['wish']='HIDDEN_WISH'
        self.b=s.save(self.b)
        self.key=self.b['id']
        stub=patch.object(w,'cli',side_effect=AssertionError('No live calls'))
        self.cli=stub.start()
        self.addCleanup(stub.stop)
        block=patch('urllib.request.build_opener',side_effect=AssertionError('No network'))
        block.start()
        self.addCleanup(block.stop)

    def call(self,cmd,**data):
        return s.api(cmd,ref(self.b,**data))

    def assess(self):
        self.cli.side_effect=[impression(),critique()]
        s.work(dict(kind='assess',i=-1),self.b)
        return self.call('insight')['report']

    def record(self,num,value=1,model='codex/M'):
        taste.vote(self.b,'声音',model,'draft',str(num),value,'X')

    def test_01_private_first_pass(self):
        before=copy.deepcopy(self.b)
        self.assess()
        first,second=[c.args[1] for c in self.cli.call_args_list]
        self.assertNotIn('HIDDEN_WISH',first)
        self.assertIn('HIDDEN_WISH',second)
        self.assertNotIn('AAA000',first+second)
        self.assertNotIn('codex/M',first)
        self.assertEqual(before,s.get(self.key))
        self.assertFalse(taste.log(self.key))

    def test_02_wrong_source(self):
        x=impression()
        x['keep']=[quote('简介')]
        self.cli.side_effect=[x]
        with self.assertRaises(ValueError):
            s.work(dict(kind='assess',i=-1),self.b)
        self.assertFalse(taste.report(self.b,-1))

    def test_03_failed_second(self):
        v=critique()
        v['findings'][0]['evidence']=[quote(q='FAKE')]
        self.cli.side_effect=[impression(),v]
        with self.assertRaises(ValueError):
            s.work(dict(kind='assess',i=-1),self.b)
        self.assertEqual(s.task['done'],1)
        self.assertNotIn('second',taste.report(self.b,-1))

    def test_04_stale_result(self):
        r=self.assess()
        self.b=self.call('edit',field='outline',value='Y')
        self.assertFalse(self.call('insight')['report'])
        with self.assertRaises(ValueError):
            self.call('respond',token=r['token'],value=1,row=0)

    def test_05_two_sided(self):
        f=finding()
        f.pop('evidence')
        f.update(left=quote('A'),right=quote('A'))
        self.cli.side_effect=[dict(difference='D',findings=[f])]
        with self.assertRaises(ValueError):
            reader.evaluate('contrast',{'A':'X12','B':'Y'},cfg,s.stop)

    def test_06_repeat_vote(self):
        r=self.assess()
        for _ in range(4):
            self.call('respond',token=r['token'],value=1,row=0)
        self.assertEqual(len(taste.log(self.key)),1)
        self.assertFalse(taste.guidance(self.key,'plan','codex/M'))

    def test_07_promotion_and_scope(self):
        self.record(1)
        self.record(2)
        self.assertTrue(taste.guidance(self.key,'draft','codex/M'))
        self.assertFalse(taste.guidance(self.key,'plan','codex/M'))
        self.assertFalse(taste.guidance(self.key,'draft','codex/Z'))
        self.assertFalse(taste.guidance(fixture()['id'],'draft','codex/M'))

    def test_08_disable_and_undo(self):
        for i in range(4):
            self.record(i)
        self.record(4,-1)
        self.assertEqual(taste.trends(self.key)[0]['state'],'暂缓')
        self.call('undo',uid=taste.log(self.key)[-1]['id'])
        self.assertEqual(taste.trends(self.key)[0]['state'],'参考')
        self.call('mute',uid=taste.trends(self.key)[0]['id'])
        self.record(6)
        self.assertEqual(taste.trends(self.key)[0]['state'],'停用')

    def test_09_learning_off(self):
        self.record(1,model='codex/默认')
        self.record(2,model='codex/默认')
        with patch.object(s,'prefs',return_value=dict(s.prefs(),learn=False)):
            with self.assertRaises(ValueError):
                self.call('respond',token='T',row=0,value=1)
            with patch.object(w,'generate',side_effect=ValueError) as gen,self.assertRaises(ValueError):
                s.work(dict(kind='draft'),self.b)
            self.assertNotIn(taste.LENSES['声音'],str(gen.call_args.args[-1]))

    def test_10_pair_anonymous(self):
        self.b=self.call('edit',field='outline',value='Y')
        pair=self.call('pair')
        self.assertEqual(set(pair['texts']),{'X12','Y'})
        choice=pair['texts'].index('Y')
        self.call('choosePair',versions=pair['versions'],choice=choice,lens='余味',reason='REASON')
        self.assertEqual(taste.trends(self.key)[0]['hint'],'REASON')
        self.assertEqual(self.b,s.get(self.key))

    def test_11_negative_trial(self):
        self.b['pages'][0].update(body='NEW',applied=['声音'])
        self.b=s.save(self.b)
        pair=self.call('pair',i=0)
        r=self.call('choosePair',i=0,versions=pair['versions'],choice=pair['texts'].index('AAA000'),lens='声音')
        self.assertTrue(r['trial'])
        self.assertEqual(taste.log(self.key)[0]['value'],-1)

    def test_12_edit_candidates(self):
        self.b['pages'][0].update(body='111\n222\n333')
        self.b=s.save(self.b)
        self.b=self.call('edit',field='body',value='444\n222\n555',i=0)
        rows=lib.memory(self.key)
        self.assertEqual(len(rows),2)
        self.assertFalse(any(x['active'] for x in rows))

    def test_13_pins(self):
        self.b=self.call('seal',i=0)
        rows=self.call('pin',name='NAME',fact='FIXED',aliases='AL1，AL2',source=1,end=3)
        self.assertFalse(lib.recall(self.key,1,'AL2'))
        self.assertIn('FIXED',lib.recall(self.key,2,'AL2'))
        self.assertIn('FIXED',lib.recall(self.key,3))
        self.assertFalse(lib.recall(self.key,4,'AL2'))
        self.call('pin',pin=rows[0]['id'])
        self.assertFalse(lib.recall(self.key,2,'AL2'))

    def test_14_pin_source(self):
        with self.assertRaises(ValueError):
            self.call('pin',name='N',fact='F',source=1,end=0)

    def test_15_old_format_and_dedupe(self):
        with lib.book(self.key) as c:
            c.execute('UPDATE editions SET data=? WHERE rev=2',(zlib.compress(json.dumps(self.b).encode()),))
        self.assertEqual(lib.query(self.key,2),self.b)
        for n in range(6):
            self.b=self.call('edit',field='name',value=str(n))
        with lib.book(self.key) as c:
            self.assertEqual(c.execute('SELECT count(*) FROM studio_pages').fetchone()[0],1)
        self.assertEqual(self.call('restore',version=2)['pages'],self.b['pages'])

    def test_16_blob_failure(self):
        with lib.book(self.key) as c:
            c.execute('UPDATE studio_pages SET data=?',(zlib.compress(b'{}'),))
        with self.assertRaises(ValueError):
            lib.query(self.key)

    def test_17_position_swap(self):
        seen=[]
        def answer(kind,message,*args):
            self.assertNotIn('HIDDEN_WISH',message)
            data=json.loads(message.splitlines()[-1])
            seen.append(data)
            return dict(rows=[dict(key=k,pick='A',reason='R',left=v['A'][:5],right=v['B'][:5]) for k,v in data.items()])
        self.cli.side_effect=answer
        v=calibration.run(cfg,s.stop,lambda msg:None)
        self.assertEqual((v['stable'],v['match']),(0,6))
        self.assertEqual(seen[0]['1']['A'],seen[1]['1']['B'])

    def test_18_probe(self):
        self.cli.side_effect=[dict(answer='SHIYE_OK'),dict(answer='NO')]
        s.work(dict(kind='probe',stage='draft'),None)
        self.assertNotIn('AAA000',self.cli.call_args.args[1])
        with self.assertRaises(ValueError):
            s.work(dict(kind='probe',stage='draft'),None)

    def test_19_invalid_dimension(self):
        v=finding()
        v['lens']='UNKNOWN'
        self.assertFalse(w.verify(v,reader.F))

    def test_20_learning_used(self):
        for n in (1,2):
            self.record(n,model='codex/默认')
        with patch.object(w,'generate',side_effect=ValueError) as gen,self.assertRaises(ValueError):
            s.work(dict(kind='draft'),self.b)
        self.assertIn(taste.LENSES['声音'],str(gen.call_args.args[-1]))

if __name__=='__main__':
    try:
        unittest.main(verbosity=2)
    finally:
        s.db.close()
        root.cleanup()
