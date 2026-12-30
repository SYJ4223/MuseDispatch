import tempfile,os,sys
from pathlib import Path
from unittest.mock import patch
import preferences as p,engine as e,team,wizard
with tempfile.TemporaryDirectory() as tmp,patch.object(p,'BASE',Path(tmp)):
    assert len(p.load()['agents'])==2
    p.save(['codex'],p.MODELS[1],'default','example-test-123')
    assert b'example-test-123' not in (p.BASE/'provider.dpapi').read_bytes()
    env={}
    p.inject(env,'codex')
    assert not env
    p.inject(env,'deepseek')
    assert env[p.ENV]=='example-test-123'
    for fn,args in [(e.submit,('deepseek','check')),(team.collaborate,('test','f.txt','unique-id'))]:
        try:fn(*args)
        except ValueError as ex:assert '执行器' in str(ex)
        else:raise AssertionError()
    p.save(['deepseek'],p.MODELS[0],'default',clear=True)
    assert not (p.BASE/'provider.dpapi').exists()
    result=[]
    def tool(op,**args):
        if op=='submit':
            result.append(args['task'].split('。')[-1])
            return dict(id='job')
        return dict(finished=1,status='done',result=result[0])
    with patch.object(p,'ready',return_value=True):p.test_jobs(tool,['deepseek'],result.append)
    assert '核验通过' in result[-1]
    assert 'example-test' not in wizard.prompt('test.example.ts.net')
print('PASS per-user key, single agent restrictions and challenge response')