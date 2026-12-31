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
            with patch.object(f,'GRANTS',base/'delivery.sqlite'):
                f.grant(parent,'report.txt')
                assert f.read(parent,'report.txt',False)[0]==b'artifact test'
                rejected(lambda:f.read(parent,'token.txt',False),PermissionError)
                rejected(lambda:f.read(key+'-step1-retry','report.txt',False),PermissionError)
                (root/'report.txt').write_text('changed')
                rejected(lambda:f.read(parent,'report.txt',False),PermissionError)
                (root/'report.txt').write_text('artifact test')
                with patch.object(f.time,'time',return_value=9999999999):
                    rejected(lambda:f.read(parent,'report.txt',False),PermissionError)
                f.revoke(parent)
                rejected(lambda:f.read(parent,'report.txt',False),PermissionError)
            f.FLAG.touch()
            assert f.read(parent,'report.txt',True)[:2]==(b'artifact test','text/plain')
            assert f.read(parent,'report.txt',False)[2].startswith('attachment;')
            rejected(lambda:f.read(parent,'../report.txt',False),ValueError)
            rejected(lambda:f.read(parent,'token.txt',False),ValueError)
        with patch.object(e,'capabilities',return_value=caps):
            stopped=plans.plan_submit('html可以打开','ask-first')
            assert stopped['stage']=='blocked' and not stopped['jobs']
            args=dict(task='修复网页',request_id='resume-test',resume_from=stopped['id'],sources={parent:['report.txt']})
            key=plans.plan_submit(**args)['id']
            assert plans.plan_submit(**args)['id']==key
            rejected(lambda:plans.plan_submit(**dict(args,request_id='second-try')),ValueError)
            plans.tick()
            finish('outline','["写网页","检查网页"]')
            plans.tick()
            plans.tick()
            work=Path(e.status(key+'-step1')['workspace'])
            assert (work/'inputs'/parent/'report.txt').read_text()=='artifact test'
            (work/'index.html').write_text('hello')
            finish('step1','ready')
            plans.tick()
            assert Path(e.status(key+'-step2')['workspace'])==work
            finish('step2','need input','blocked')
            plans.tick()
            key=plans.plan_submit('补充检查网页','resume-last',resume_from=key)['id']
            plans.tick()
            with closing(e.db()) as c:
                assert '检查网页' in c.execute('select task from jobs where id=?',(key+'-step1',)).fetchone()[0]
            assert Path(e.status(key+'-step1')['workspace'])==work
            finish('step1','verified')
            plans.tick()
            finish('final','verified')
            plans.tick()
            assert any(x['name']=='index.html' for x in plans.plan_status(key)['artifacts']['files'])
            assert not (root/'index.html').exists()
            assert not plans.needs_input('新建一个可打开的 HTML')
    new=Path(d)/'new'
    new.mkdir()
    with patch.multiple(m,BASE=new,ROOT=new/'workspaces'),patch.object(wizard,'local_port',return_value=18895):
        m.import_previous(base,ws)
        with closing(sqlite3.connect(new/'queue.sqlite')) as copy:
            assert copy.execute('select count(*) from jobs').fetchone()[0]==9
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
