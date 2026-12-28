"""Synthetic cases only. No external calls or assertions about literary quality."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from run_pipeline import (code, count, parse, encode, read, snapshot, start,
                          inspect, commit, order, change, update, reminders, signals)
from check_review import slots
from panel import packet
from check_history import recall


def save(p, obj):
    p.write_text(encode(obj), encoding='utf8')


def chapter(n, arc='旧站', **params):
    text = f'第{n}章\n第{n}个人提灯过河'
    return dict(n=n, arc=arc, text=text, sha=code(text), event='抵达对岸', **params)


class Gates(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        root = Path(d.name)
        self.r, self.j = root/'book', root/'job'
        self.j.mkdir()
        self.rules = dict(min=4, score=8.5, gap=2)
        self.head = start(self.r,self.rules)
        self.job = dict(base=self.head, context='隐情甲', plan='甲走乙留或相反',
            chapter=dict(n=1,arc='渡口',event='交灯',requires={},threads={},changes={
                '物/灯':dict(value='乙',quote='乙接灯')}),
            checks={k:'合成样本' for k in 'sources continuity style variety feedback threads preserve'.split()},
            unresolved=[],decision='合成判定',verified=True)
        save(self.j/'job.json',self.job)
        self.text = '第一章\n甲过桥，乙接灯。'
        (self.j/'draft.txt').write_text('旧桥\n两人过桥。', encoding='utf8')
        (self.j/'final.txt').write_text(self.text, encoding='utf8')

    def fill(self):
        for stage in ('1','2','3','reader'):
            for role in slots(stage):
                pin,msg = packet(self.r,self.j,stage,role)
                if stage == 'reader':
                    self.assertNotIn('隐情甲',msg)
                    self.assertNotIn('8.5',msg)
                    self.assertNotIn('合成意见',msg)
                    self.assertTrue(msg.endswith(self.text))
                save(self.j/(stage+'-'+role+'.json'),dict(stage=stage,role=role,pin=pin,
                    session=role,report='合成意见'+stage+role+(' 总分 8.5' if stage=='reader' else ''),score=8.5,isolated=True))

    def amend(self,name,**changes):
        p = self.j/(name+'.json')
        save(p,dict(parse(read(p)),**changes))
        with self.assertRaises((ValueError,KeyError)):
            inspect(self.r,self.j,True)
        self.assertEqual(snapshot(self.r)[0],self.head)

    def test_fatigue(self):
        cs=[chapter(i,arc='案'+str((i+1)//2),chain='问路 救人' if i%2 else '求援') for i in range(1,21)]
        cs[1]['sample']='提灯过河'
        for i in (0,4,8):
            cs[i]['feedback']={'C1':dict(status='生效' if not i else '复现',test='检查费用',source='练习')}
        out=recall(cs)
        self.assertEqual(len(out['相似行动链']['问路救人']),10)
        self.assertEqual(out['纠错']['C1']['count'],2)
        self.assertTrue(out['二十章回看'])
        self.assertEqual(out['样稿定位'],[2])

    def test_sources(self):
        self.r = self.r.parent/'study'
        self.head = start(self.r, dict(self.rules,sources=2))
        src=dict(kind='原文', work='合成数据',segment='一',location='甲处',mechanism='错位',result='未用')
        self.job.update(base=self.head,sources=[src,src])
        save(self.j/'job.json',self.job)
        self.fill()
        with self.assertRaisesRegex(ValueError,'去重'):
            inspect(self.r,self.j,True)
        self.job['sources'][1]=dict(src,segment='二')
        save(self.j/'job.json',self.job)
        inspect(self.r,self.j,True)

    def test_no_reader_score(self):
        self.fill()
        self.amend('reader-reader',report='只说了几句好话')

    def test_reader_mismatch(self):
        self.fill()
        self.amend('reader-reader',score=9.2,report='本次文本主观总分：8.2/10')

    def test_only_plan(self):
        (self.j/'draft.txt').unlink()
        (self.j/'final.txt').unlink()
        save(self.j/'job.json',dict(base=self.head,context='条件',plan='方案'))
        pin,msg=packet(self.r,self.j,'1','horror')
        self.assertIn('条件',msg)
        self.assertEqual(len(pin),64)

    def test_duplicate(self):
        c=chapter(1)
        d=chapter(2)
        d['text']='第2章\n'+c['text'].split('\n')[1]
        d['sha']=code(d['text'])
        with self.assertRaises(ValueError):
            order(dict(chapters=[c,d]))

    def test_count(self):
        self.assertEqual(count('\ufeff\n  标题\r\n甲𠀀〇 A7。\n'),dict(title='标题',han=3,visible=6))

    def test_order(self):
        for ns in [[1,3],[1,1],[2,1]]:
            with self.assertRaises(ValueError):
                order(dict(chapters=list(map(chapter,ns))))

    def test_gap(self):
        b=dict(chapters=[chapter(1),chapter(2,'现实',complete=True),chapter(3,'现实',complete=False)],rules=self.rules)
        with self.assertRaises(ValueError):
            order(b,chapter(4,'新站'))
        order(b,chapter(4,'新站',urgent='提灯过河'))
        b['chapters'][2]['complete']=True
        order(b,chapter(4,'新站'))

    def test_460(self):
        chapters=[chapter(i) for i in range(1,461)]
        seed=dict(authority='合成记录',chapters=chapters,
            facts={'物/钥匙':dict(value='丢失',quote='第12个人',n=12),
                   '知/丙/交接':dict(value='未见',quote='第37个人',n=37)},
            threads={'F':dict(first=12,last=98,quote='第98个人',status='开放',start=190,end=200)})
        other=self.r.parent/'long'
        start(other,self.rules,seed)
        b=snapshot(other)[1]
        self.assertEqual(b['chapters'][199]['n'],200)
        for key in b['facts']:
            with self.assertRaises(ValueError):
                change(b,dict(requires={key:'擅改'},changes={}))
        self.assertEqual(reminders(b['threads'],187),{})
        for n,label in [(188,'临近'),(195,'窗口内'),(461,'超期')]:
            self.assertEqual(reminders(b['threads'],n)['F'],label)

    def test_recovered(self):
        with self.assertRaises(ValueError):
            update(dict(threads={'A':dict(status='回收')}),dict(n=20,threads={'A':{}}))

    def test_repeated(self):
        s='章题\n临走时他听见柜台底下有人敲门。\n临走时他听见柜台底下有人敲门。'
        self.assertTrue(signals([dict(text=s,n=1)],s)['跨章重段'])
        self.assertTrue(signals([],s)['同章重段'])

    def test_wrong_quote(self):
        self.job['chapter']['changes']['物/灯']['quote']='第一章'
        save(self.j/'job.json', self.job)
        with self.assertRaises(ValueError):
            inspect(self.r,self.j)

    def test_reader(self):
        self.fill()
        self.amend('reader-reader',score=8.4)

    def test_shared_session(self):
        self.fill()
        self.amend('reader-reader',session='horror')

    def test_no_isolation(self):
        self.fill()
        self.amend('reader-reader',isolated=False)

    def test_missing(self):
        self.fill()
        (self.j/'2-transfer.json').unlink()
        with self.assertRaises(OSError):
            inspect(self.r,self.j,True)

    def test_unresolved(self):
        self.fill()
        self.amend('job',unresolved=['物件冲突'])

    def test_altered(self):
        self.fill()
        for name in ['final.txt','draft.txt']:
            p=self.j/name
            old=read(p)
            p.write_text(old+'啊',encoding='utf8')
            with self.assertRaises(ValueError):
                inspect(self.r,self.j,True)
            p.write_text(old,encoding='utf8')

    def test_short(self):
        (self.j/'final.txt').write_text('第一章标题很长\n乙接灯……123',encoding='utf8')
        with self.assertRaises(ValueError):
            inspect(self.r,self.j)

    def test_tamper(self):
        (self.r/(self.head+'.json')).write_text('{}',encoding='utf8')
        with self.assertRaises(ValueError):
            snapshot(self.r)

    def test_approval(self):
        self.fill()
        token=inspect(self.r,self.j,True)[0]['token']
        for approved,t in [(False,token),(True,'其他版本')]:
            with self.assertRaises(ValueError):
                commit(self.r,self.j,dict(approved=approved,token=t,source='合成拒绝'))
        self.assertEqual(self.head,snapshot(self.r)[0])

    def test_interruption(self):
        self.fill()
        approval=dict(token=inspect(self.r,self.j,True)[0]['token'],approved=True,source='仅模拟')
        with patch('update_memory.os.replace',side_effect=OSError('断写')):
            with self.assertRaises(OSError):
                commit(self.r,self.j,approval)
        self.assertEqual(snapshot(self.r)[0],self.head)
        new=commit(self.r,self.j,approval)
        h,b=snapshot(self.r)
        self.assertEqual((h,b['previous'],b['facts']['物/灯']['value']),(new,self.head,'乙'))
        self.assertTrue((self.r/(self.head+'.json')).is_file())
        with self.assertRaises(ValueError):
            commit(self.r,self.j,approval)

    def test_lock(self):
        (self.r/'.writer').mkdir()
        with self.assertRaises(FileExistsError):
            commit(self.r,self.j,{})
        self.assertEqual(snapshot(self.r)[0],self.head)


if __name__ == '__main__':
    unittest.main()
