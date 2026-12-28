"""Personal taste memory and evidence-based prose checks."""
import collections, re, difflib

VOICE = """写人时先想他今天原打算干什么。即使主角不在，这些人也会办自己的事。
同一请求，亲人、同事、陌生人话说到哪里就停？别全靠口头禅。允许嘴硬、避答、答非所问和有意思的闲谈。
把职业经验藏在省下的动作里，情绪可以由一个具体的小决定承担，别用整齐的反问、对仗、鸡汤和心理诊断收尾。
不要机械发任务，配角不排队问答、惊叹。去掉反复试规则、重复验证、总结式预告、万能幕后组织、强行打脸。
重要损失有后效。不要让每次小胜立即被新响声推翻。若危机移除后没人值得牵挂，重新设计人物间的旧账和选择。
逐场比较前章的事件发动方式、转折和最后一拍，不能只换地点。保留生活气、地域细节和作者明确喜欢的非标准表达。"""
FLAGS=[
 ('替读者下结论',r'不是[^。！？\n]{1,23}，(?:也不是[^，。\n]+，)?而是|这意味着|真正的.{1,10}才刚刚开始'),
 ('套用身体反应',r'倒吸一口凉气|瞳孔(?:骤然|猛地)一缩|脊背发凉|心中一凛|嘴角勾起一抹|眼底闪过一丝|不由得浑身一颤'),
 ('旁白预告',r'命运的齿轮|暴风雨前的宁静|殊不知|他不知道的是|她不知道的是|故事[，,]?才刚刚开始'),
 ('说明书式表达',r'综上所述|显而易见|毋庸置疑|众所周知|由此可见|首先[，,].{1,70}其次'),
 ('批量比喻',r'(?:宛如|仿佛|犹如|像是).{2,18}(?:一般|一样|似的)')]
def audit(body,pages):
    hits=[]
    parts=[x.strip() for x in body.splitlines() if x.strip()]
    seen=collections.Counter()
    old={s.strip() for p in pages[-8:] for s in p['body'].splitlines() if len(s.strip())>15}
    for i,s in enumerate(parts,1):
        tags=[title for title,pattern in FLAGS if re.search(pattern,s)]
        seen[s[:5]]+=1
        if len(s)>=10 and seen[s[:5]]>=3:
            tags.append('重复句首')
        if s in old:
            tags.append('照搬前章')
        if tags:
            hits.append(dict(line=i,quote=s[:120],problem='、'.join(tags)))
    if len(pages)>=2 and all(re.search('响了|敲门|电话|铃声',s[-70:]) for s in [body]+[p['body'] for p in pages[-2:]]):
        hits.append(dict(line=len(parts),quote=body[-80:],problem='连续三章用声音收尾'))
    return hits[:18]

def learn_diffs(before,after):
    def parts(t):
        return [i.strip() for i in t.splitlines() if i.strip()]
    a,b=parts(before),parts(after)
    result=[]
    for tag,i,j,x,y in difflib.SequenceMatcher(None,a,b,autojunk=False).get_opcodes():
        if tag=='replace':
            for left,right in zip(a[i:j],b[x:y]):
                if 3<=len(right)<=200 and len(left)<=200:
                    result.append('作者将「'+left+'」改为「'+right+'」。借鉴表达上的取舍，不搬人名事件。')
                    if len(result)>=5:
                        return result
    return result

def learn_diff(before,after):
    return next(iter(learn_diffs(before,after)),'')

def recall(memory,book,model):
    active=[m for m in memory if m['active'] and m['scope'] in ('all',book) and m['model'] in ('all',model)]
    recent=sorted(active,key=lambda m:(m['scope']==book,m['model']==model,m['count'],m['time']),reverse=True)
    return [m['rule'] for m in recent[:12]]
