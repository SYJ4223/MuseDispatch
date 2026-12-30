import tempfile,sys,json,wave,shutil
from pathlib import Path
from contextlib import closing
from unittest.mock import patch
import engine as e,extensions as x,panel,v3,windows_local

def read(req):
    key=req['request_id']
    with closing(e.db()) as c:return key,c.execute('select payload from local_actions where id=?',(key,)).fetchone()[0]
def deny(fn,*args):
    try:fn(*args)
    except (ValueError,OSError):return
    raise AssertionError('unexpected approval')

with tempfile.TemporaryDirectory(dir=e.BASE) as tmp:
    p=Path(tmp)
    e.DB=p/'test.db'
    e.ROOT=p/'ws'
    x.CONFIG=p/'local-plugins.json'
    e.init()
    f=p/'a.wav'
    with wave.open(str(f),'wb') as w:
        w.setparams((1,2,8000,0,'NONE','NONE'))
        w.writeframes(bytes(16000))
    job=panel.snapshot([f])
    with closing(e.db()) as c:root=v3.workspace(c,job)
    name='a.wav'
    deny(x.plugin_request,job,'media','../a.wav')
    deny(x.plugin_request,job,'local-fake')
    deny(x.desktop_control,job,'invoke','chrome','send')
    assert windows_local.windows('nonexistent_process_12345')=={}
    k,s=read(x.desktop_control(job,'restore','notepad'))
    assert read(x.desktop_control(job,'restore','notepad'))==(k,s)
    with patch.object(x,'execute',return_value='ok') as run:
        x.decide(k,s,False)
        deny(x.decide,k,s,True)
        assert not run.called and x.action_status(k)['state']=='denied'
        k,s=read(x.desktop_control(job,'focus','notepad'))
        x.decide(k,s,True)
        deny(x.decide,k,s,True)
        assert run.call_count==1
    k,s=read(x.plugin_request(job,'media',name))
    with closing(e.db()) as c:c.execute('update local_actions set expires=0 where id=?',(k,))
    deny(x.decide,k,s,True)
    assert x.action_status(k)['state']=='expired'
    k,s=read(x.plugin_request(job,'media',name))
    if shutil.which('ffprobe.exe'):
        x.decide(k,s,True)
        assert '8000' in x.action_status(k)['result'],x.action_status(k)
        print('PASS ffprobe')
    k,s=read(x.plugin_request(job,'media',name))
    (root/name).write_bytes(b'changed')
    deny(x.decide,k,s,True)
    mock=p/'mock.py'
    mock.write_text("from mcp.server.fastmcp import FastMCP\nm=FastMCP('demo')\n@m.tool()\ndef echo(value:str)->str:return value\nm.run()\n",'utf8')
    config={'local-demo':dict(exe=sys.executable,args=['-I','-B',str(mock)],tool='echo',arguments={'value':'pong'})}
    x.CONFIG.write_text(json.dumps(config),'utf8')
    assert x.plugin_catalog()['local_mcp']=={'local-demo':'echo'},x.plugin_catalog()
    k,s=read(x.plugin_request(job,'local-demo'))
    x.CONFIG.write_text(json.dumps(config).replace('pong','changed'),'utf8')
    deny(x.decide,k,s,True)
    x.CONFIG.write_text(json.dumps(config),'utf8')
    x.decide(k,s,True)
    assert x.action_status(k)['result']=='pong',x.action_status(k)
    print('PASS local approvals, replay, expiry, changed inputs, stdio MCP')
