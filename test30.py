from contextlib import closing
from pathlib import Path
from unittest.mock import patch
import tempfile,sys,time,os
import engine as e,v3,panel
def reject(fn,*a,**kw):
    try:fn(*a,**kw)
    except (ValueError,OSError):return
    raise AssertionError(fn)
def wait(j):
    for _ in range(100):
        r=e.status(j)
        if r['finished']:return r
        time.sleep(.06)
    raise AssertionError(j)
with tempfile.TemporaryDirectory(dir=e.BASE) as d:
    p=Path(d)
    e.DB=p/'db'
    e.ROOT=p/'ws'
    e.init()
    f=p/'a.html'
    f.write_text('<h1>Test</h1>')
    a=panel.snapshot([f])
    f.write_text('edited')
    b=panel.snapshot([f])
    for name in ['../a.html','a.html:foo','C:/a.html','.env','a.html.','con.txt','token.txt']:
        reject(e.submit,'codex','test',sources={a:[name]})
    reject(e.submit,'codex','test',follow_up=b,sources={a:['a.html']})
    reject(e.submit,'deepseek','test',model='bad')
    reject(e.submit,'deepseek','test',effort='low')
    reject(e.submit,'codex','test',skill='../foo')
    reject(v3.browser_check,a,'https://example.com/a.html')
    with patch.object(e,'command',lambda n:[sys.executable,'-c','import sys;sys.stdout.buffer.write(open(sys.argv[1],"rb").read())',str(e.BASE/(n+'.events'))]):
        kw=dict(sources={a:['a.html'],b:['a.html']},request_id='test-merge')
        j=e.submit('deepseek','merge',**kw)
        r=wait(j['id'])
        assert r['usage']['totalTokens']>0 and r['status']=='done',r['status']
        assert e.submit('deepseek','merge',**kw)['id']==j['id']
        reject(e.submit,'deepseek','merge',**kw,model=v3.DS)
        x=Path(j['workspace'])/'inputs'
        assert (x/a/f.name).read_text()=='<h1>Test</h1>' and (x/b/f.name).read_text()=='edited'
        nxt=wait(e.submit('codex','inspect',follow_up=j['id'])['id'])
        assert nxt['usage'] and v3.project_history(nxt['id'])['runs'][1]['sources']==sorted([a,b])
    with patch.object(os,'startfile') as start:
        v3.desktop_request(a)
        panel.decide(a,False)
        assert not start.called
        v3.desktop_request(a)
        panel.decide(a,True)
        reject(panel.decide,a,True)
        assert start.call_count==1
    print('local snapshot, copies, model/skill limits, replay, usage, history, approval passed')
