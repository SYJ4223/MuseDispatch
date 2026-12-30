"""Per-installation choices, no credentials in JSON or MCP responses."""
from pathlib import Path
import json,os,shutil,sys,subprocess,time,uuid
import win32crypt
BASE=Path(__file__).resolve().parent
BOTH=('codex','deepseek')
MODELS=('qwen3.8-flash','deepseek-v4.1-flash-1214')
ENV='QWEN_TOKEN_PLAN_INDIVIDUAL_CN_API_KEY'

def load():
    try:p=json.loads((BASE/'preferences.json').read_text('utf8'))
    except FileNotFoundError:return dict(agents=list(BOTH),deepseek=MODELS[0],codex='default')
    if p['agents'] not in (list(BOTH),['codex'],['deepseek']) or p['deepseek'] not in MODELS:raise ValueError('检查 preferences.json')
    return p

def codex_path():
    exe=shutil.which('codex.exe')
    if exe:return exe
    shim=shutil.which('codex.cmd')
    if shim:
        root=Path(shim).parent/'node_modules/@openai'
        for pkg in ('codex/node_modules/@openai/codex-win32-x64','codex-win32-x64','codex'):
            p=root/pkg/'vendor/x86_64-pc-windows-msvc/codex/codex.exe'
            if p.is_file():return str(p)
    return None

def ready(agent):
    if agent=='codex':return bool(codex_path())
    dsh=shutil.which('dsh.cmd')
    return bool(dsh and (Path(dsh).parent/'node_modules/@deepseek-ai/dsh/lib/bin.js').is_file()
        and (shutil.which('node.exe') or Path(dsh).with_name('node.exe').is_file()))

def save(agents,model,codex,key='',clear=False):
    if agents not in (list(BOTH),['codex'],['deepseek']) or model not in MODELS:raise ValueError('请选择有效配置')
    if clear and key:raise ValueError('清除密钥前请先清空输入框')
    data=json.dumps(dict(agents=agents,deepseek=model,codex=codex))
    p=BASE/'provider.dpapi'
    if key:
        if len(key)>2048 or not key.isascii() or any(ord(x)<33 or ord(x)>126 for x in key):raise ValueError('密钥格式无效')
        tmp=p.with_suffix('.tmp')
        tmp.write_bytes(win32crypt.CryptProtectData(key.encode(),'MuseDispatch',None,None,None,1))
        tmp.replace(p)
    elif clear:p.unlink(missing_ok=True)
    tmp=BASE/'preferences.tmp'
    tmp.write_text(data,'utf8')
    tmp.replace(BASE/'preferences.json')

def inject(env,agent):
    if agent=='deepseek':
        p=BASE/'provider.dpapi'
        if p.exists():env[ENV]=win32crypt.CryptUnprotectData(p.read_bytes(),None,None,None,1)[1].decode()

def test_jobs(tool,agents,report):
    jobs={}
    for agent in agents:
        if not ready(agent):
            report(agent+' 缺少执行器，请打开「配置」安装后重启助手。')
            continue
        marker='MUSE_'+uuid.uuid4().hex[:10]
        task='仅回复以下字符串，不加标点，不使用工具，不读写文件。'+marker
        job=tool('submit',agent=agent,task=task,timeout_minutes=5,request_id='check-'+uuid.uuid4().hex)
        jobs[job['id']]=(agent,marker)
        report(agent+' 已提交 '+job['id'])
    end=time.monotonic()+330
    while jobs and time.monotonic()<end:
        for jid,(agent,marker) in list(jobs.items()):
            row=tool('status',job_id=jid)
            if row.get('finished'):
                ok=row['status']=='done' and (row.get('result') or '').strip()==marker
                report(agent+(' 返回值核验通过' if ok else ' 未通过，请检查账号、模型权限和任务记录')+' '+jid)
                del jobs[jid]
        if jobs:time.sleep(2)
    for jid in jobs:report('尚未完成，请在监控中查看 '+jid)

def options(root,refresh):
    from tkinter import Toplevel,StringVar,BooleanVar,ttk,messagebox
    import v3
    win=Toplevel(root)
    win.title('执行器与模型')
    win.transient(root)
    win.grab_set()
    f=ttk.Frame(win,padding=18)
    f.pack()
    def label(s):ttk.Label(f,text=s,wraplength=510).pack(anchor='w',pady=4)
    def choice(title,items,default):
        label(title)
        var=StringVar(value=default)
        ttk.Combobox(f,textvariable=var,values=items,state='readonly',width=43).pack(anchor='w')
        return var
    p=load()
    modes={'仅 Codex':['codex'],'仅 DeepSeek Harness':['deepseek'],'双执行器':list(BOTH)}
    mode=choice('1   允许接单的执行器',list(modes),next(n for n,x in modes.items() if x==p['agents']))
    cx=choice('Codex · 复用本机 CLI 登录',list(v3.catalog()['codex']),p['codex'])
    ds=choice('DeepSeek Harness · 模型由千问 Token Plan 中国区个人版提供',MODELS,p['deepseek'])
    label('可选 API Key · 仅供以上 Harness 供应商使用，留空保持原配置')
    entry=ttk.Entry(f,show='●',width=45)
    entry.pack(anchor='w')
    clear=BooleanVar()
    ttk.Checkbutton(f,text='移除本安装保存的密钥',variable=clear).pack(anchor='w')
    label('Windows 当前用户加密保存。执行任务的 Harness 及其子进程可能读取此密钥。')
    label('2   缺少组件时，点击下方入口。安装后重新打开连接助手。')
    links=ttk.Frame(f)
    links.pack(anchor='w')
    for name,url in [('Codex','https://developers.openai.com/codex/cli/'),('Node.js','https://nodejs.org/'),('Harness','https://www.npmjs.com/package/@deepseek-ai/dsh'),('Tailscale','https://tailscale.com/download/windows')]:
        ttk.Button(links,text=name,command=lambda url=url:os.startfile(url)).pack(side='left')
    label('Windows 终端安装命令（先安装 Node.js）')
    for cmd in ['npm install -g @openai/codex','npm install -g @deepseek-ai/dsh']:
        def copy(cmd=cmd):
            root.clipboard_clear()
            root.clipboard_append(cmd)
        ttk.Button(f,text='复制   '+cmd,command=copy).pack(anchor='w')
    label('Codex 登录请运行 codex login。Harness 可用 dsh.cmd web 管理账号。\n切换前请等现有任务结束，已提交的任务不会撤销。')
    def commit():
        try:
            from wizard import owns_port,local_port
            if owns_port(local_port()):
                from client import tool
                h=tool('health')
                if h['running'] or h['queued'] or any(x['stage'] in ('drafts','review','merge') for x in tool('workflow_status')['flows']):
                    raise ValueError('请等任务完成后再保存。')
            save(modes[mode.get()],ds.get(),cx.get(),entry.get().strip(),clear.get())
        except ValueError as ex:messagebox.showerror('未保存',str(ex),parent=win);return
        except Exception:messagebox.showerror('未保存','请检查服务、端口与目录权限。',parent=win);return
        entry.delete(0,'end')
        win.destroy()
        refresh()
    ttk.Button(f,text='保存配置',command=commit).pack(anchor='e',pady=6)
