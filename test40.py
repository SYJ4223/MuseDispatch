import engine as e,team as t,tempfile,sys,time,threading,json
from pathlib import Path
from contextlib import closing
from unittest.mock import patch

def finish(fid):
    for _ in range(160):
        t.tick()
        d=t.workflow_status(fid)
        if d['stage'] not in t.ACTIVE:return d
        time.sleep(.05)
    raise AssertionError(d)
def cli(agent):
    return [sys.executable,'-c','import sys,json,pathlib;p=sys.stdin.buffer.read();pathlib.Path("final.html").write_text("<button>OK</button>");print(json.dumps(dict(type="final",text="received" if b"saved-memo" in p else "ok")))']
with tempfile.TemporaryDirectory(dir=e.BASE) as tmp:
    e.ROOT=Path(tmp)/'data'
    e.DB=Path(tmp)/'test.db'
    e.init()
    with patch.object(e,'command',cli),patch.object(e,'capabilities',lambda:{n:{'cli_found':True} for n in e.AGENTS}):
        assert t.route('开发网页')['agent']=='codex' and t.route('资料整理')['agent']=='deepseek'
        f=t.collaborate('test','final.html','flow-test')['id']
        assert f==t.collaborate('test','final.html','flow-test')['id']
        d=finish(f)
        assert d['stage']=='reviewing' and len(d['jobs'])==4,d
        j=f+'-final'
        assert len(e.artifacts(j)['files'])==3
        e.task_review(j,'completed')
        assert t.workflow_status(f)['stage']=='completed'
        t.project_memory(j,'saved-memo')
        k=e.submit('deepseek','resume',follow_up=j)['id']
        for _ in range(80):
            if e.status(k)['finished']:break
            time.sleep(.05)
        assert e.status(k)['result']=='received'
        assert not t.project_memory(f+'-a')['note']
        fail=finish(t.collaborate('test','missing.html','flow-fail')['id'])
        assert fail['stage']=='blocked' and 'review' not in fail['jobs']
        cancel=t.collaborate('test','final.html','flow-stop')['id']
        assert t.workflow_cancel(cancel)['stage']=='cancelled'
        assert not finish(cancel)['jobs']
        try:t.collaborate('test','../x.md','bad-file')
        except ValueError:pass
        else:raise AssertionError('path validation')
        print('PASS routing, 4-stage collaboration, idempotency, handoff memory, blocking, cancel, scope')
    for _ in range(60):
        if not e.health()['running']:break
        time.sleep(.05)

    import v3,panel,backup
    x=Path(tmp)/'readme.md'
    x.write_text('local note')
    job=panel.snapshot([x])
    assert v3.desktop_request(job,'readme.md')['action']=='preview_text'
    try:panel.decide(job,True,(0,''))
    except ValueError:pass
    else:raise AssertionError('stale approval')
    panel.decide(job,False)
    archive=Path(tmp)/'snapshot.db'
    backup.copy_data(e.DB,e.ROOT,archive,Path(tmp)/'work-copy')
    with closing(e.sqlite3.connect(archive)) as c:
        assert c.execute('select count(*) from approvals').fetchone()[0]==0
        assert c.execute('select note from notes').fetchone()[0]=='saved-memo'
    print('PASS preview confirmation, local archive')
