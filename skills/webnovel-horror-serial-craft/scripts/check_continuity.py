from check_version import need, filled


def change(b, ch):
    """Only compare explicitly asserted preconditions. Never infer hidden knowledge."""
    facts = dict(b['facts'])
    need(isinstance(ch['requires'], dict) and isinstance(ch['changes'], dict), '事实输入须为字典')
    for key, value in ch['requires'].items():
        need(key in facts and facts[key]['value'] == value, '前态冲突或缺证 '+key)
    for key, item in ch['changes'].items():
        need(key.startswith(('物/', '人/', '知/', '能/', '时空/', '关系/', '世界/')) and key.split('/', 1)[1].strip(), '事实类别错误 '+key)
        need(key not in facts or key in ch['requires'], '改动未声明旧值 '+key)
        need(filled(item['value']) and filled(item['quote']) and item['quote'] in ch['text'].split('\n',1)[1], '缺少事实原文 '+key)
        facts[key] = dict(value=item['value'], quote=item['quote'], n=ch['n'])
    need(ch['changes'], '未登记章末事实')
    return facts
