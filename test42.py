import tempfile,sys,subprocess,socket,os
from unittest.mock import patch
from pathlib import Path
import wizard as w
from client import NoRedirect

def refuse(fn,*args):
    try:fn(*args)
    except w.Problem:return
    raise AssertionError('expected safe refusal')

host='test.example.ts.net'
target='http://127.0.0.1:18797/mcp'
def route(path,proxy):
    return {'TCP':{'443':{'HTTPS':True}},'Web':{host+':443':{'Handlers':{path:{'Proxy':proxy}}}}}
assert w.route_exists(route('/mcp',target),host,target)
assert not w.route_exists(route('/','http://127.0.0.1:3000'),host,target)
for config in [route('/mcp','http://127.0.0.1:9000'),route('/mcp/',target),{'TCP':{'443':{'TCPForward':'other'}}},{'AllowFunnel':{host+':443':True}},{'Foreground':{'x':{}}}]:
    refuse(w.route_exists,config,host,target)
assert NoRedirect().redirect_request(None) is None
with tempfile.TemporaryDirectory(dir=w.BASE) as d,patch.object(w,'BASE',Path(d)):
    p=Path(d)
    (p/'token.txt').write_text('fake-test-token')
    assert 'fake-test-token' not in w.prompt(host) and 'https://'+host+'/mcp' in w.prompt(host)
    with socket.socket() as s:
        s.bind(('127.0.0.1',0));s.listen()
        port=s.getsockname()[1]
        refuse(w.owns_port,port)
    (p/'port.txt').write_text(str(port))
    (p/'host.txt').write_text(host)
    def status(*args):
        if args[0]=='status':return {'Self':{'DNSName':host+'.'},'BackendState':'Running'}
        if args[1]=='status':return route('/mcp',f'http://127.0.0.1:{port}/mcp')
        raise AssertionError('unexpected route change')
    with patch.object(w,'tailscale',side_effect=status),patch.object(w,'owns_port',return_value=True),patch.object(w,'probe',return_value={}) as probe:
        w.connect(port,host,lambda x:None)
        assert probe.call_count==2
        (p/'host.txt').write_text('other.example.ts.net')
        refuse(w.device)
        assert (p/'host.txt').read_text()=='other.example.ts.net'
    (p/'host.txt').write_text(host)
    with patch.object(w,'tailscale',side_effect=[status('status'),{}, {},None,status('serve','status')]) as ts,patch.object(w,'owns_port',return_value=True),patch.object(w,'probe',return_value={}):
        w.connect(port,host,lambda x:None)
        assert ts.call_args_list[3].args==('serve','--bg','--https=443','--set-path=/mcp',f'http://127.0.0.1:{port}/mcp')
print('PASS wizard: route creation, reuse, conflicts, Funnel, port, domain, redirection, token-free prompt')

from client import unpack
assert unpack({'structuredContent':{'ok':1}})==unpack({'content':[{'text':'{"ok":1}'}]})
with patch('client.call') as call:
    from urllib.error import HTTPError
    call.side_effect=[
        HTTPError('url',401,'unauthorized',{},None),{},
        {'tools':[{'name':n} for n in ['submit','health','recent','capabilities','collaborate']+list(map(str,range(22)))]},
        {'content':[{'text':'{"version":"6.3.0","workers":{"codex":true,"deepseek":true}}'}]},
        {'structuredContent':{'result':[]}},
        {'content':[{'text':'{"codex":{"cli_found":true}}'}]}]
    assert w.probe('https://test.example.ts.net/mcp')['codex']['cli_found']
print('PASS read-only probe with text and structured MCP results')
