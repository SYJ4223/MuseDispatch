"""Local approval queue. Only request and status functions are registered on MCP."""
import asyncio, hashlib, json, os, re, shutil, subprocess, sys, time, uuid
from contextlib import closing
from pathlib import Path
from typing import Literal
import engine as e, v3

BASE=Path(__file__).resolve().parent
CONFIG=BASE/'local-plugins.json'
FILES={'document':['.pdf','.docx','.xlsx','.pptx'],'image':['.png','.jpg','.jpeg','.webp'],'media':['.wav','.mp3','.mp4','.webm']}
ACTIONS=['minimize','maximize','restore','focus','invoke']
def init(c):
    c.execute("create table if not exists local_actions(id text primary key, job text, expires integer, payload text, state text, result text)")
    c.execute("update local_actions set state='unknown' where state='executing' and expires<?",(int(time.time())-120,))

def presets():
    if not CONFIG.exists():return {}
    data=json.loads(CONFIG.read_text('utf-8-sig'))
    if not isinstance(data,dict):raise ValueError('invalid plugin config')
    for name,p in data.items():
        if not re.fullmatch('local-[a-z0-9_-]{1,40}',name) or set(p)!={'exe','args','tool','arguments'}:raise ValueError('invalid preset')
        exe=Path(p['exe'])
        if not re.fullmatch('[A-Za-z]:',exe.drive) or not exe.is_absolute() or exe.suffix.lower()!='.exe' or not exe.is_file() or exe.resolve()!=exe:raise ValueError('invalid local executable')
        if not isinstance(p['args'],list) or not all(isinstance(a,str) for a in p['args']) or not isinstance(p['arguments'],dict) or not re.fullmatch(r'[\w.-]{1,100}',p['tool']):raise ValueError('invalid MCP tool')
    return data

def plugin_catalog()->dict:
    """Local file inspectors and administrator-defined stdio MCP presets. Approval required per invocation."""
    try:local={k:v['tool'] for k,v in presets().items()}
    except Exception:local={'error':'check local-plugins.json locally'}
    return dict(files=FILES,ffprobe=bool(shutil.which('ffprobe.exe')),local_mcp=local,desktop=ACTIONS,approval='本机授权 → 桌面与插件，每次确认，10 分钟有效')

def inspect_input(c,job,data):
    root=v3.workspace(c,job)
    name=data['plugin']
    if name in FILES:
        path=v3.checked(root,data['file'])
        if path.suffix.lower() not in FILES[name] or path.stat().st_size>32*1024**2:raise ValueError('unsupported file or over 32 MiB')
        return path.read_bytes()
    if name=='desktop':return b''
    return json.dumps(presets()[name],sort_keys=True).encode()

def queue(job,data):
    now=int(time.time())
    with closing(e.db()) as c:
        c.execute('begin immediate')
        data['sha256']=hashlib.sha256(inspect_input(c,job,data)).hexdigest()
        payload=json.dumps(data,sort_keys=True,ensure_ascii=False)
        old=c.execute("select id from local_actions where job=? and payload=? and state='pending' and expires>?",(job,payload,now)).fetchone()
        if old:
            c.commit()
            return action_status(old[0])
        if c.execute("select count(*) from local_actions where state='pending' and expires>?",(now,)).fetchone()[0]>=24:raise ValueError('approval queue full')
        key=uuid.uuid4().hex
        c.execute("insert into local_actions values(?,?,?,?,'pending','')",(key,job,now+600,payload))
        c.commit()
    return action_status(key)

def desktop_control(job_id:str,action:Literal['minimize','maximize','restore','focus','invoke'],app:str,button:str='')->dict:
    """Request a window action by process basename (no .exe). For invoke supply exact accessible button name. User selects window locally."""
    if action not in ACTIONS or not re.fullmatch(r'[A-Za-z0-9_.-]{1,64}',app) or bool(button)!=(action=='invoke') or len(button)>100 or not all(ch.isprintable() for ch in button):raise ValueError('invalid desktop action')
    if action=='invoke' and app.casefold() not in ('notepad','calculatorapp','mspaint'):raise ValueError('unsupported app for invoke')
    return queue(job_id,dict(plugin='desktop',action=action,app=app,button=button))

def plugin_request(job_id:str,plugin:str,file:str='')->dict:
    """Request document text, image/media metadata from a finished job file, or a fixed local MCP preset without file."""
    if plugin in FILES:
        if not 0<len(file)<=240:raise ValueError('relative file required')
    elif file or plugin not in presets():raise ValueError('unknown preset or unexpected file')
    return queue(job_id,dict(plugin=plugin,file=file))

def action_status(request_id:str)->dict:
    """Check local approval and actual output. Unknown means verify manually before retry."""
    with closing(e.db()) as c:
        now=int(time.time())
        c.execute("update local_actions set state='expired' where id=? and state='pending' and expires<=?",(request_id,now))
        c.execute("update local_actions set state='unknown' where id=? and state='executing' and expires<?",(request_id,now-120))
        row=c.execute('select id as request_id,job,expires,state,result from local_actions where id=?',(request_id,)).fetchone()
        if not row:raise ValueError('unknown request')
        return dict(row)

async def mcp_run(p):
    from mcp import ClientSession,StdioServerParameters
    from mcp.client.stdio import stdio_client
    params=StdioServerParameters(command=p['exe'],args=p['args'],env={})
    with open(os.devnull,'w') as err:
        async with asyncio.timeout(25),stdio_client(params,errlog=err) as pipes:
            async with ClientSession(*pipes) as s:
                await s.initialize()
                r=await s.call_tool(p['tool'],p['arguments'])
                if r.isError:raise ValueError('plugin failed')
                return '\n'.join(x.text for x in r.content if x.type=='text') or 'OK (no text)'

def execute(data,raw,target):
    name=data['plugin']
    if name=='desktop':
        from windows_local import control
        return control(data,target)
    if name not in FILES:return asyncio.run(mcp_run(json.loads(raw)))
    ext=Path(data['file']).suffix.lower()
    if name=='media':
        fmt={'.wav':'wav','.mp3':'mp3','.mp4':'mov','.webm':'matroska'}[ext]
        cmd=[shutil.which('ffprobe.exe'),'-v','error','-protocol_whitelist','pipe','-f',fmt,'-i','pipe:0','-show_entries','stream=codec_name,width,height,sample_rate,channels,duration:format=format_name,duration','-of','json']
    else:cmd=[str(v3.PY),'-I','-B','-X','utf8',str(BASE/'extract_local.py'),ext]
    return subprocess.run(cmd,input=raw,capture_output=True,timeout=25,check=True,creationflags=subprocess.CREATE_NO_WINDOW).stdout.decode('utf8')

def decide(key,expected,allow,target=None):
    with closing(e.db()) as c:
        c.execute('begin immediate')
        r=c.execute("select * from local_actions where id=? and payload=? and state='pending' and expires>?",(key,expected,int(time.time()))).fetchone()
        if not r:raise ValueError('已过期、已处理或请求变更')
        if not allow:
            c.execute("update local_actions set state='denied' where id=?",(key,))
            c.commit()
            return
        data=json.loads(expected)
        raw=inspect_input(c,r['job'],data)
        if hashlib.sha256(raw).hexdigest()!=data['sha256']:raise ValueError('副本或配置已变化，请拒绝并重新申请')
        c.execute("update local_actions set state='executing' where id=?",(key,))
        c.commit()
        try:
            text=execute(data,raw,target)
            state='completed'
            result=text[:4000]+('…' if len(text)>4000 else '')
        except Exception as ex:
            state='unknown' if data['plugin'] not in FILES else 'failed'
            result=type(ex).__name__+'，请本机核查，勿自动重试'
        c.execute('update local_actions set state=?,result=? where id=?',(state,result,key))
