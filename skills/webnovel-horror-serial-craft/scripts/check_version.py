import hashlib
import json
import re
from pathlib import Path


def need(condition, error):
    if not condition:
        raise ValueError(error)


def filled(s):
    return isinstance(s, str) and s.strip() not in ('', '待填', '____', 'TODO', '未审')


def code(s):
    return hashlib.sha256(s.encode('utf8')).hexdigest()


def encode(o):
    return json.dumps(o, sort_keys=True, ensure_ascii=False, allow_nan=False, indent=2) + '\n'


def parse(s):
    def unique(items):
        d = dict(items)
        need(len(d) == len(items), '重复字段')
        return d
    return json.loads(s, object_pairs_hook=unique)


def read(path):
    need(not path.is_symlink(), '拒绝符号链接 '+path.name)
    return path.read_bytes().decode('utf8')


def snapshot(root):
    index = read(root / 'HEAD').strip()
    need(re.fullmatch('[0-9a-f]{64}', index), '状态指针损坏')
    data = read(root / (index + '.json'))
    need(code(data) == index, '状态已被改写')
    b = parse(data)
    need(b['format'] == 2, '不支持的版本')
    return index, b
