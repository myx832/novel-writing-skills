from check_version import need, filled


def reminders(threads, n):
    return {k: ('超期' if n > t['end'] else '窗口内' if n >= t['start'] else '临近')
            for k, t in threads.items() if t['status'] == '开放' and n + 2 >= t['start']}


def update(b, ch):
    threads = dict(b['threads'])
    n = ch['n']
    need(isinstance(ch['threads'], dict), '伏笔记录须为字典')
    for k, t in ch['threads'].items():
        prev = threads.get(k)
        need(filled(k) and (not prev or prev['status'] == '开放'), '不可重开已结伏笔 '+k)
        need(t['status'] in ('开放', '回收', '取消') and filled(t['reason']), '记录推进或结案理由 '+k)
        need(prev or t['status'] == '开放', '不可结算未埋伏笔')
        if t['status'] != '取消':
            need(filled(t['quote']) and t['quote'] in ch['text'].split('\n', 1)[1], '伏笔缺证 '+k)
        if t['status'] == '开放':
            need(type(t['start']) is type(t['end']) is int and n <= t['start'] <= t['end'], '窗口错误 '+k)
        threads[k] = dict(t, first=prev['first'] if prev else n, last=n)
    return threads
