"""Two counterbalanced runs using the six public style pairs in the repository."""
import re, time
import library, reader, writer

writer.SCHEMAS['calibrate']=writer.obj(rows=writer.many(writer.obj(
    key=writer.TEXT,pick={'type':'string','enum':['A','B','相当']},
    reason=writer.TEXT,left=writer.TEXT,right=writer.TEXT)))

def samples():
    text=(library.SKILL/'references/04-anti-ai-and-living-human.md').read_text(encoding='utf8')
    pairs=[]
    for line in text.splitlines():
        if line.startswith('| **'):
            parts=[s.strip() for s in line.strip('|').split('|')]
            if len(parts)==3:
                pairs.append(parts)
    if len(pairs)!=6:
        raise ValueError('校准资料已变化，未发送。')
    return pairs

def run(cfg,stop,progress):
    pairs=samples()
    prompt="""你只评读匿名片段，禁止调用工具或读取文件。不改写、不续写。每组两个片段，偏好让人感到具体、有自然的人物声音和动作动机、少用空泛套话且读起来流畅的一侧，不因字数长短或位置做选择。也可以判断相当。
按输入 key 分别给出 pick、具体理由 reason。left 和 right 分别逐字摘录 A、B 的一小段连续原文作为依据。按 JSON 返回。"""
    passes=[]
    start=time.monotonic()
    for turn in range(2):
        progress('公开样本评读 · 第 %d 遍，共两遍'%(turn+1))
        source={}
        for i,(_,a,b) in enumerate(pairs):
            source[str(i+1)]=dict(zip(('A','B'),(a,b) if (i+turn)%2 else (b,a)))
        result=reader.call('calibrate',cfg,stop,prompt,source)
        rows={r['key']:r for r in result['rows']}
        if rows.keys()!=source.keys() or len(result['rows'])!=len(source):
            raise ValueError('评读条数不符，未计入结果。')
        values=[]
        for i,key in enumerate(source):
            r=rows[key]
            if r['left'] not in source[key]['A'] or r['right'] not in source[key]['B']:
                raise ValueError('评读引证与公开样本不符。')
            values.append(dict(pick='相当' if r['pick']=='相当' else
                '参考版' if source[key][r['pick']]==pairs[i][2] else '对照版',reason=r['reason']))
        passes.append(values)
    return dict(seconds=round(time.monotonic()-start,2),stable=sum(a['pick']==b['pick'] for a,b in zip(*passes)),
                match=sum(x['pick']=='参考版' for p in passes for x in p),
                cases=[dict(name=p[0].strip('*'),results=[x[i] for x in passes]) for i,p in enumerate(pairs)])
