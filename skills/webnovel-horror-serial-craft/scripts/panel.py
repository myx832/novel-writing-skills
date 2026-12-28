"""Prepare exact prompts locally. Record returned evidence without impersonating reviewers."""
import argparse
import sys
from pathlib import Path
from check_version import code, encode, read, filled, need
from check_review import slots, review, targets
from run_pipeline import load_job, inspect


def packet(root, folder, stage, role):
    need(role in slots(stage), '岗位不符')
    head,b,job = load_job(root, folder, stage)
    prior = {'1': None, '2':'1', '3':'2', 'reader':'3'}[stage]
    reviews = review(folder, head, job, b['rules']['score'], prior) if prior else {}
    if stage in ('3','reader'):
        inspect(root, folder)
    instruction = read(Path(__file__).resolve().parents[1]/'agents'/(role+'.md'))
    if role == 'reader':
        # Do not send even a version label or the book's settings to this context.
        body = job['chapter']['text']
        return code(body), instruction.rstrip() + '\n' + body
    key = code(head + encode(job['context']) + job['plan'])
    msg = instruction + '\n执行第'+stage+'轮。标明检查范围、原文依据、建议和修改风险。\n'
    msg += job['context'] + '\n' + job['plan']
    if prior:
        msg += '\n本岗位上轮记录\n' + reviews[prior+'-'+role]['report']
        msg += '\n初稿\n' + job['draft']
        key = code(key + job['draft'])
    if stage == '3':
        msg += '\n终稿\n' + job['chapter']['text']
        key = targets(head, job)['3']
    return key, msg


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('book',type=Path)
    p.add_argument('job',type=Path)
    p.add_argument('stage',choices=['1','2','3','reader'])
    p.add_argument('role')
    p.add_argument('--report',type=Path)
    p.add_argument('--session')
    p.add_argument('--pin')
    p.add_argument('--score',type=float)
    p.add_argument('--isolated',action='store_true')
    a = p.parse_args()
    pin, msg = packet(a.book,a.job,a.stage,a.role)
    if a.report is None:
        print(pin,file=sys.stderr)
        print(msg)
        return
    need(pin == a.pin and filled(a.session), '输入已变或缺少会话代号')
    result = read(a.report)
    need(filled(result), '空报告')
    record = dict(pin=pin,role=a.role,stage=a.stage,session=a.session,report=result)
    if a.stage == 'reader':
        need(a.isolated and a.score is not None and 0 <= a.score <= 10, '缺独立声明或分数')
        record.update(isolated=True,score=a.score)
    path = a.job / (a.stage+'-'+a.role+'.json')
    with path.open('x',encoding='utf8') as f:
        f.write(encode(record))
    print(path)


if __name__ == '__main__':
    try:
        main()
    except (OSError,ValueError,TypeError,KeyError,AttributeError,IndexError) as e:
        sys.exit('待审或阻塞 '+str(e))
