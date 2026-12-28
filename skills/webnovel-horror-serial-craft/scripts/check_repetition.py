from collections import Counter
import re


def signals(chapters, text):
    def lines(s):
        return [re.sub(r'\s+', '', p) for p in s.splitlines()[1:] if len(p.strip()) >= 12]
    old = {p: c['n'] for c in chapters for p in lines(c['text'])}
    now = lines(text)
    return {'同章重段': [p[:32] for p, k in Counter(now).items() if k > 1],
            '跨章重段': [(old[p], p[:32]) for p in set(now).intersection(old)],
            '重复句首': [p for p, k in Counter(s[:5] for s in now).items() if k >= 3],
            '高频短语': [p for p, k in Counter(x[i:i+6] for x in re.findall('[一-鿿]+', text)
                     for i in range(len(x)-5)).most_common(10) if k >= 4]}
