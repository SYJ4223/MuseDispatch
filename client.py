from pathlib import Path
import sys,json,ssl,urllib.request,urllib.error
BASE=Path(__file__).resolve().parent
from settings import LOCAL,REMOTE,PORT,setting
_DEFAULT=object()
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
def call(method,params,url=_DEFAULT,auth=True):
    if url is _DEFAULT:
        port=int(setting('port.txt',str(PORT)))
        if not 1024<=port<=65535:raise ValueError('Invalid port.txt')
        url=f'http://127.0.0.1:{port}/mcp' 
    headers={'Content-Type':'application/json','Accept':'application/json, text/event-stream'}
    if not url:raise ValueError('configure host.txt before remote checks')
    if auth: headers['Authorization']='Bearer '+(BASE/'token.txt').read_text().strip()
    body={'jsonrpc':'2.0','id':1,'method':method,'params':params}
    with opener.open(urllib.request.Request(url,json.dumps(body).encode(),headers),timeout=20) as r:
        data=json.load(r)
    if 'error' in data: raise ValueError(data['error'])
    return data['result']
def tool(name,**kw):
    r=call('tools/call',{'name':name,'arguments':kw})
    return unpack(r)
def unpack(r):
    if r.get('isError'): raise ValueError(r['content'][0]['text'])
    if 'structuredContent' in r: return r['structuredContent']
    return json.loads(r['content'][0]['text'])
if __name__=='__main__':
    argv=sys.argv[1:]
    if not argv:
        print('输入 codex 或 deepseek 派单，输入任务编号查结果，直接回车查看最近任务，q 退出。')
    while True:
        cmd=argv[0] if argv else input('> ').strip()
        if cmd=='q': break
        try:
            if cmd in ('codex','deepseek'):
                task=' '.join(argv[1:]) if argv else input('任务内容 > ')
                parent='' if argv else input('接力任务编号（新任务直接回车）> ').strip()
                result=tool('submit',agent=cmd,task=task,follow_up=parent)
            elif cmd in ('recent',''): result=tool('recent')
            else: result=tool('status',job_id=cmd)
            print(json.dumps(result,ensure_ascii=False,indent=2))
        except Exception as e: print(str(e))
        if argv: break