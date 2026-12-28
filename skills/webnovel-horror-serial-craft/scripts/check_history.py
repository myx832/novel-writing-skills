"""Advisory recall. Match declared action chains, never score similarity as quality."""
from check_version import filled, need


def recall(chapters, chapter=None):
    chains, corrections, voices = {}, {}, []
    for ch in chapters + ([chapter] if chapter else []):
        n = ch['n']
        if 'chain' in ch:
            need(filled(ch['chain']), '需填核心动作链')
            chains.setdefault(''.join(ch['chain'].split()), []).append((n, ch['arc']))
        if 'sample' in ch:
            need(filled(ch['sample']) and ch['sample'] in ch['text'], '文风样本缺证')
            voices.append(n)
        need(isinstance(ch.get('feedback',{}),dict), '纠错须为字典')
        for key, entry in ch.get('feedback',{}).items():
            need(filled(key) and filled(entry['test']) and filled(entry['source'])
                 and entry['status'] in ('生效','复现','替代','解决'), '纠错记录无依据')
            record = corrections.setdefault(key,dict(count=0))
            if entry['status'] == '复现':
                record['count'] += 1
            record.update(entry,last=n)
    return {'相似行动链':{k:v for k,v in chains.items() if len({arc for _,arc in v})>1},
            '纠错':corrections,'样稿定位':voices,'二十章回看':bool(chapters) and len(chapters)%20==0}
