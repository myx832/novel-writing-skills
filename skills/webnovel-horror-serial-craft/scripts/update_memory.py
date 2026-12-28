"""Immutable UTF-8 snapshots, atomic HEAD, cooperative writer lock."""
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path
from check_version import code, encode, need, snapshot, read


@contextmanager
def exclusive(root):
    lock = root / '.writer'
    lock.mkdir()
    try:
        yield
    finally:
        lock.rmdir()


def store(root, old, state):
    body = encode(state)
    key = code(body)
    path = root / (key+'.json')
    if not path.exists():
        with path.open('x', encoding='utf8') as f:
            f.write(body)
            f.flush()
            os.fsync(f.fileno())
    need(read(path) == body, '快照写回失败')
    with tempfile.NamedTemporaryFile('w', dir=root, delete=False) as f:
        f.write(key+'\n')
        f.flush()
        os.fsync(f.fileno())
    tmp = Path(f.name)
    try:
        if old:
            need(snapshot(root)[0] == old, '出现新版本')
        else:
            need(not (root/'HEAD').exists(), '已建档')
        os.replace(tmp, root/'HEAD')
    finally:
        tmp.unlink(missing_ok=True)
    need(snapshot(root) == (key, state), '读回不一致')
    return key
