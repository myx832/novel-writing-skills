from check_version import need, filled, code
from check_word_count import count
import re


def order(b, new=None):
    gap, last, seen = 0, None, set()
    for n, ch in enumerate(b['chapters'] + ([new] if new else []), 1):
        need(type(ch['n']) is int and ch['n'] == n, f'缺章、重号或乱序，期望 {n}')
        text = ch['text']
        info = count(text)
        need(info['title'] and info['han'] and code(text) == ch['sha'], f'空章或版本不符 {n}')
        match = re.match(r'^#*\s*第\s*(\d+)\s*[章节]', info['title'])
        need(not match or int(match[1]) == n, f'标题章号不符 {n}')
        body = ''.join(text.strip().split('\n', 1)[1].split())
        need(body not in seen, f'重复正文 {n}')
        seen.add(body)
        need(filled(ch['event']), f'缺少章末变化 {n}')
        arc = ch['arc']
        need(filled(arc) and arc == arc.strip(), '缺少副本编号或现实标记')
        if arc == '现实':
            if ch.get('complete') is True:
                gap += 1
        else:
            if last and last != arc and gap < b['rules']['gap'] and ch is new:
                need(filled(ch.get('urgent')) and ch['urgent'] in text.lstrip().partition('\n')[2],
                     '完整现实过渡不足，紧急例外需正文引文及技术复核')
            gap, last = 0, arc
    return gap
