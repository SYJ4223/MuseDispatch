from pathlib import Path
from contextlib import closing
from unittest.mock import patch
import hashlib
import json
import sqlite3
import tempfile

import engine as e
import maintenance as m
import plans
import remote_artifacts as f
import team
import wizard

def rejected(fn, error):
    try:fn()
    except error:return
    raise AssertionError('expected refusal')

with tempfile.TemporaryDirectory(dir=e.BASE) as d:
    base=Path(d)/'old'
    base.mkdir()
    ws=base/'workspaces'
    with patch.multiple(e,DB=base/'queue.sqlite',ROOT=ws),patch.object(e.threading.Thread,'start'):
        e.init()
        e.WORKERS.clear()
        from types import SimpleNamespace
        e.WORKERS.update({key:SimpleNamespace(is_alive=lambda:True) for key in e.AGENTS})
        caps={name:dict(cli_found=True,enabled=True) for name in e.AGENTS}
        with patch.object(e,'capabilities',return_value=caps):
            key=plans.plan_submit('写简短报告','verify-plan-1',max_calls=4,failover=True)['id']
            assert plans.plan_submit('写简短报告','verify-plan-1',max_calls=4,failover=True)['id']==key
            def finish(name, result, status='done'):
                with closing(e.db()) as c:
                    c.execute('update jobs set result=?,finished=5,status=? where id=?',(result,status,key+'-'+name))
            plans.tick()
            finish('outline','["收集资料"]')
            plans.tick()
            plans.tick()
            first=plans.plan_status(key)['jobs']['step1']
            finish('step1','error','failed')
            plans.tick()
            assert plans.plan_status(key)['jobs']['step1-retry']['agent']!=first['agent']
            finish('step1-retry','done')
            plans.tick()
            finish('final','result')
            plans.tick()
            data=plans.plan_status(key)
            assert data['stage']=='reviewing' and data['calls_used']==4
            assert len(plans.notifications()['events'])==4
            assert plans.plan_submit('写简短报告','verify-plan-1',max_calls=4,failover=True)['id']==key
        parent=key+'-final'
        team.project_memory(parent,'原记录')
        notes=team.project_memory(parent,'追加',append=True)
        assert '原记录' in notes['note'] and '追加' in notes['note']
        project=e.status(parent)['project']
        root=ws/project
        root.mkdir()
        (root/'report.txt').write_text('artifact test')
        (root/'token.txt').write_text('fake key')
        with patch.object(f,'FLAG',base/'share'):
            rejected(lambda:f.read(parent,'report.txt',False),PermissionError)
            f.FLAG.touch()
            assert f.read(parent,'report.txt',True)[:2]==(b'artifact test','text/plain')
            assert f.read(parent,'report.txt',False)[2].startswith('attachment;')
            rejected(lambda:f.read(parent,'../report.txt',False),ValueError)
            rejected(lambda:f.read(parent,'token.txt',False),ValueError)
    new=Path(d)/'new'
    new.mkdir()
    with patch.multiple(m,BASE=new,ROOT=new/'workspaces'),patch.object(wizard,'local_port',return_value=18895):
        m.import_previous(base,ws)
        with closing(sqlite3.connect(new/'queue.sqlite')) as copy:
            assert copy.execute('select count(*) from jobs').fetchone()[0]==4
        assert (new/'workspaces'/project/'report.txt').read_text()=='artifact test'
        rejected(lambda:m.import_previous(base,ws),ValueError)

version='99.0.0'
exe='MuseDispatch-'+version+'-Setup.exe'
raw='https://raw.githubusercontent.com/SYJ4223/MuseDispatch/'+'1'*40+'/'
remote=dict(tag_name='v'+version,body=f'[{exe}]({raw+exe}) [SHA]({raw}SHA256SUMS.txt)')
data=b'MZtest bytes'
sha=hashlib.sha256(data).hexdigest()
def pretend(url,_):
    return {m.LATEST:json.dumps(remote).encode(),raw+exe:data,raw+'SHA256SUMS.txt':f'{sha}  {exe}\n'.encode()}[url]
with tempfile.TemporaryDirectory() as temp,patch.object(m,'download',side_effect=pretend),patch.object(m.tempfile,'mkdtemp',return_value=temp):
    assert m.prepare_update(m.update_info()).read_bytes()==data
print('PASS bounded workflow, retry, memory, file sharing, import and update verification')
