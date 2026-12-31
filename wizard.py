"""Windows first-run connection assistant. Never registers a remote approval tool."""
from pathlib import Path
import json, os, queue, re, shutil, socket, subprocess, sys, threading, urllib.error
import tkinter as tk
from tkinter import ttk, messagebox
import psutil, preferences as prefs


BASE=Path(__file__).resolve().parent
class Problem(Exception):pass

def read(name):
    p=BASE/name
    return p.read_text('utf-8-sig').strip() if p.exists() else ''

def local_port():
    saved=read('port.txt')
    if saved:
        if not saved.isascii() or not saved.isdigit() or not 1024<=int(saved)<=65535:raise Problem('请检查 port.txt 中的端口。')
        return int(saved)
    if (BASE/'server.lock').exists():return 18797
    for n in range(18797,18897):
        with socket.socket() as s:
            try:s.bind(('127.0.0.1',n))
            except OSError:continue
            return n
    raise Problem('请在 port.txt 中指定一个空闲端口。')

def tailscale(*args):
    exe=shutil.which('tailscale.exe')
    if not exe:raise Problem('未找到 Tailscale。安装并登录后，重新打开 Connect.cmd。')
    p=subprocess.run([exe,*args],capture_output=True,timeout=20,creationflags=subprocess.CREATE_NO_WINDOW)
    if p.returncode:raise Problem('Tailscale 操作未完成，请检查登录、HTTPS 和 Serve 权限。')
    if 'status' in args:
        data=json.loads(p.stdout)
        if not isinstance(data,dict):raise Problem('无法识别 Tailscale 状态。')
        return data

def device():
    info=tailscale('status','--json')
    host=info.get('Self',{}).get('DNSName','').lower().rstrip('.')
    if info.get('BackendState')!='Running' or info.get('Self',{}).get('Online') is False:
        raise Problem('请先登录并连接 Tailscale，再重试。')
    if not re.fullmatch('[a-z0-9-]+[.][a-z0-9-]+[.]ts[.]net',host):raise Problem('未检测到有效的 Tailscale 设备域名。')
    if read('host.txt') and read('host.txt').lower()!=host:
        raise Problem('现有 host.txt 与本机域名不同。请检查原配置，未覆盖。')
    return host

def route_exists(cfg,host,target):
    if cfg.get('AllowFunnel') and any(cfg['AllowFunnel'].values()):
        raise Problem('检测到 Funnel 公网配置，请先检查隔离情况。向导不会更改公网设置。')
    if cfg.get('Foreground'):raise Problem('检测到临时 Serve 配置，请先检查 tailscale serve status。')
    tcp=(cfg.get('TCP') or {}).get('443')
    if tcp is not None and tcp!={'HTTPS':True}:raise Problem('443 已用于其他协议，未修改。')
    for domain,web in (cfg.get('Web') or {}).items():
        if not domain.endswith(':443'):continue
        if domain!=host+':443':raise Problem('443 已关联其他域名，请检查原配置。')
        handlers=web.get('Handlers') or {}
        for path,rule in handlers.items():
            if path.lower().rstrip('/')=='/mcp' and (path!='/mcp' or rule!={'Proxy':target}):
                raise Problem('/mcp 已用于其他服务，未覆盖。请核对 tailscale serve status。')
        return '/mcp' in handlers
    return False

def owns_port(port):
    for c in psutil.net_connections(kind='tcp4'):
        if c.status!='LISTEN' or c.laddr.port!=port or c.laddr.ip not in ('127.0.0.1','0.0.0.0'):continue
        try:
            proc=psutil.Process(c.pid) if c.pid else None
            if proc and c.laddr.ip=='127.0.0.1' and any(Path(a)==BASE/'server.py' for a in proc.cmdline()[1:]):return True
        except psutil.Error:pass
        raise Problem('本机端口已被其他程序使用，未向其发送密钥。请检查 port.txt。')
    return False

def probe(url):
    from client import call,unpack
    try:call('tools/list',{},url,False)
    except urllib.error.HTTPError as err:
        if err.code!=401:raise
    else:raise Problem('未授权请求未被拒绝，请检查服务地址和鉴权。')
    call('initialize',{'protocolVersion':'2025-06-18','capabilities':{},'clientInfo':{'name':'setup','version':'6.3'}},url)
    tools={t['name'] for t in call('tools/list',{},url)['tools']}
    if len(tools)!=27 or not {'submit','health','recent','capabilities','collaborate'}<=tools:raise Problem('工具清单不匹配，请检查服务版本。')
    def invoke(name):
        r=call('tools/call',dict(name=name,arguments={}),url)
        if r.get('isError'):raise Problem(name+' 调用失败。')
        return unpack(r)
    health=invoke('health')
    if health['version']!='6.3.0' or not all(health['workers'].get(k) for k in ['codex','deepseek']):raise Problem('版本或工作线程异常，请检查 server.err。')
    invoke('recent')
    return invoke('capabilities')

def prompt(host):
    if not re.fullmatch(r'[a-z0-9-]+[.][a-z0-9-]+[.]ts[.]net',host):
        raise Problem('无效的 Tailscale 域名。')
    template=Path(__file__).with_name('MusePrompt.txt').read_text('utf8')
    return template.format(mcp=f'https://{host}/mcp',agents=', '.join(prefs.load()['agents']))


def connect(port,host,report,*,allow_create=True):
    if local_port()!=port:raise Problem('端口已变化，请重试。')
    running=owns_port(port)
    if host:
        if device()!=host:raise Problem('设备域名已变化，请重试。')
        if not read('host.txt') and running:raise Problem('当前为本机模式。请先在空闲时停止本目录的 server.py，再重新连接。')
        target=f'http://127.0.0.1:{port}/mcp'
        def exists():return route_exists(tailscale('serve','status','--json'),host,target)
        if not exists() and not allow_create:raise Problem('已有路由已变化，请返回确认后重试。')
        if not read('host.txt'):(BASE/'host.txt').write_text(host,'utf8')
    if not read('port.txt'):(BASE/'port.txt').write_text(str(port),'utf8')
    if not running:
        report('正在启动本机调度器…')
        r=subprocess.run([str(Path(sys.executable).with_name('python.exe')),'-B',str(BASE/'open_dispatch.py'),'--check'],cwd=BASE,
                         capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW,timeout=45)
        if r.returncode or not owns_port(port):raise Problem('启动失败，请查看安装目录下的 server.err。')
    caps=probe(f'http://127.0.0.1:{port}/mcp')
    report('本机鉴权与 27 个工具通过。')
    if host:
        if not exists():
            if not allow_create:raise Problem('已有路由已变化，请返回确认后重试。')
            report('正在创建私网 /mcp 路由…')
            tailscale('serve','--bg','--https=443','--set-path=/mcp',target)
        if not exists():raise Problem('未确认私网路由，请查看 tailscale serve status。')
        report('正在验证私网 HTTPS 地址…')
        probe('https://'+host+'/mcp')
    return caps

def executors(caps=None):
    dsh=shutil.which('dsh.cmd')
    ok=bool(dsh and (Path(dsh).parent/'node_modules/@deepseek-ai/dsh/lib/bin.js').is_file()
            and (shutil.which('node.exe') or Path(dsh).with_name('node.exe').is_file()))
    def label(name,detected):
        if not detected:return '缺少组件'
        if caps is not None and not caps[name]['cli_found']:return '服务未找到'
        return '已找到'
    return 'Codex  '+label('codex',prefs.codex_path())+'     /     DeepSeek Harness  '+label('deepseek',ok)

NAME=BASE/'space-name.txt'
DEFAULT='MuseDispatch'
def save_name(value):
    value=value.strip() or DEFAULT
    if len(value)>32 or not value.isprintable():raise Problem('请输入最多 32 个可显示字符。')
    tmp=NAME.with_suffix('.tmp')
    tmp.write_text(value,'utf8')
    tmp.replace(NAME)
    return value

def view_key():
    value=read('viewer.txt')
    if not re.fullmatch(r'[A-Za-z0-9_-]{32}',value):raise Problem('请先启动本机模式，生成只读查看码。')
    return value

def monitor_url():
    from client import opener
    from urllib.request import Request
    port=local_port()
    if not owns_port(port):raise Problem('请先启动本机模式，再打开监控。')
    url=f'http://127.0.0.1:{port}/monitor'
    req=Request(url,method='POST',headers={'X-View-Key':view_key()})
    with opener.open(req,timeout=3) as res:ticket=json.load(res)['ticket']
    if not re.fullmatch(r'[A-Za-z0-9_-]{32}',ticket):raise Problem('请检查监控服务版本。')
    return url+'#once='+ticket

def start_tray():
    subprocess.Popen([str(Path(sys.executable).with_name('pythonw.exe')),'-E','-s','-B',str(BASE/'tray.py')],cwd=BASE,creationflags=subprocess.CREATE_NO_WINDOW)

def main(test=False):
    root=tk.Tk()
    if test:root.withdraw()
    root.title('MuseDispatch 6.3 · 连接助手')
    root.configure(bg='#f2f6f9')
    root.option_add('*Font',('Microsoft YaHei UI',10))
    top=tk.Frame(root,bg='#163447',padx=24,pady=18)
    top.pack(fill='x')
    tk.Label(top,text='MuseDispatch   /   连接助手',font=('Microsoft YaHei UI',16,'bold'),bg='#163447',fg='white').pack(side='left')
    tk.Label(top,text='6.3.0',bg='#163447',fg='#8cdecd').pack(side='right')
    frame=tk.Frame(root,bg='#f2f6f9',padx=24,pady=15)
    frame.pack(fill='both',expand=True)
    def label(text,bold=False):
        w=tk.Label(frame,text=text,anchor='w',justify='left',wraplength=630,bg='#f2f6f9',fg='#15344b' if bold else '#375268',
            font=('Microsoft YaHei UI',12 if bold else 10,'bold' if bold else 'normal'))
        w.pack(fill='x',pady=(9 if bold else 2,3))
        return w
    def row():
        f=tk.Frame(frame,bg='#f2f6f9')
        f.pack(fill='x',pady=7)
        return f
    def button(f,text,fn):
        b=ttk.Button(f,text=text,command=fn,padding=(10,6))
        b.pack(side='left',padx=(0,10))
        return b
    label('1   检查本机环境',True)
    agents=label('')
    def detect():
        agents.config(text=executors()+'  ·  启用 '+', '.join(prefs.load()['agents']))
    detect()
    def saved():
        detect()
        write('配置已保存。请重新连接以更新提示词。')
        copybtn.config(state='disabled')
        state.config(text='配置已保存。')
    results=[]
    def diagnose():
        detect()
        if not messagebox.askyesno('真实任务测试','将启动或检查本机服务，并为每个已启用且已安装的执行器派一条短回复任务。会调用模型、消耗额度，并留下任务记录。继续吗？',default='no',parent=root):return
        results.clear()
        diag.config(state='disabled')
        def run():
            try:
                connect(local_port(),'',lambda s:events.put(('status',s)))
                from client import tool
                prefs.test_jobs(tool,prefs.load()['agents'],lambda s:events.put(('result',s)))
            except Problem as err:events.put(('result',str(err)))
            except Exception:events.put(('result','检查失败，请检查端口、账号和 server.err。'))
            finally:events.put(('finish',None))
        threading.Thread(target=run,daemon=True).start()
    tools=row()
    button(tools,'配置与安装指引',lambda:prefs.options(root,saved))
    diag=button(tools,'真实接单测试',diagnose)
    def repair():
        detect()
        try:
            port=local_port()
            if not owns_port(port):start(False);return
            from client import tool
            h=tool('health')
            msg='服务正常' if all(h['workers'].values()) else '工作线程异常，请等待任务结束后重启'
            missing=[a for a in h['enabled'] if not prefs.ready(a)]
            if missing:msg+=' · 缺少 '+', '.join(missing)+'，请点「配置与安装指引」'
            if h['unattended']['enabled'] and not h['unattended']['watching']:
                subprocess.Popen([str(Path(sys.executable).with_name('pythonw.exe')),'-B',str(BASE/'unattended.py'),'--watch'],cwd=BASE)
                msg+=' · 已尝试恢复守护'
            state.config(text=msg)
        except Problem as err:state.config(text=str(err))
        except Exception:state.config(text='服务未响应，请查看 server.err，未中断任何任务。')
    button(tools,'诊断与恢复',repair)
    button(tools,'显示托盘',start_tray)
    def maintenance_window():
        from desktop_pages import open_maintenance
        open_maintenance(root)
    button(tools,'更新与迁移',maintenance_window)
    button(tools,'首次配置',lambda:subprocess.Popen(
        [str(Path(sys.executable).with_name('pythonw.exe')),'-E','-s','-B',str(BASE/'first_run.py')],cwd=BASE))
    label(('Tailscale 已找到' if shutil.which('tailscale.exe') else '未找到 Tailscale，仅私网需要')+'  ·  缺少组件请看教程，命令检测不验证登录和额度。')
    label('2   选择连接方式',True)
    label('远程使用前，请在电脑和 Muse 中分别登录同一 Tailscale 网络。')
    actions=row()
    view=row()
    ttk.Label(view,text='监控名称').pack(side='left')
    name=ttk.Entry(view,width=16)
    name.pack(side='left',padx=8)
    name.insert(0,read(NAME.name) or DEFAULT)
    def action(kind):
        try:
            if kind=='save':
                title=save_name(name.get())
                name.delete(0,'end')
                name.insert(0,title)
                msg='已保存，刷新监控页生效。Muse 空间名称需在 Muse 内修改。'
            elif kind=='copy':
                code=view_key()
                root.clipboard_clear()
                root.clipboard_append(code)
                msg='已复制只读查看码，请勿公开分享。'
            else:
                os.startfile(monitor_url())
                msg='已打开本机监控。刷新或锁定后可从这里重新进入。'
            state.config(text=msg,fg='#006b60')
        except Problem as ex:state.config(text=str(ex),fg='#a13425')
        except Exception:state.config(text='操作失败，请检查本机服务、目录权限及默认浏览器。',fg='#a13425')
    button(view,'保存名称',lambda:action('save'))
    button(view,'复制查看码',lambda:action('copy'))
    button(view,'打开本机监控',lambda:action('open'))
    state=label('首次使用请先启动本机模式或连接私网。')
    state.config(height=2,fg='#006b60')
    label('3   把连接提示词发给 Muse',True)
    label('提示词不含令牌。只在可信连接器的 Bearer 密钥框内填写 token.txt 内容。')
    box=tk.Text(frame,width=64,height=3,wrap='word',padx=10,pady=8,relief='flat',state='disabled')
    box.pack(fill='both',expand=True,pady=5)
    buttons=row()
    events=queue.SimpleQueue()
    def write(s):
        box.config(state='normal')
        box.delete('1.0','end')
        box.insert('1.0',s)
        box.config(state='disabled')
    def copy():
        root.clipboard_clear()
        root.clipboard_append(box.get('1.0','end-1c'))
        state.config(text='提示词已复制。发送给 Muse 后按提示授权，最后在空间里核对实际工具返回。')
    def start(remote):
        for b in (local,private,copybtn,key,desk):b.config(state='disabled')
        write('')
        state.config(text='正在检查端口和设备…',fg='#006b60')
        threading.Thread(target=work,args=(remote,),daemon=True).start()
    def work(remote):
        try:
            port=local_port()
            host=device() if remote else ''
            if host:
                target=f'http://127.0.0.1:{port}/mcp'
                if not route_exists(tailscale('serve','status','--json'),host,target):
                    response=queue.Queue()
                    events.put(('confirm',(host,target,response)))
                    if not response.get():raise Problem('已取消。未添加私网路由。')
            caps=connect(port,host,lambda s:events.put(('status',s)))
            events.put(('ok',(host,port,caps)))
        except Problem as ex:events.put(('error',str(ex)))
        except urllib.error.HTTPError as ex:events.put(('error',f'HTTP {ex.code}，请检查 host.txt、路由与本机密钥。'))
        except Exception as ex:events.put(('error',type(ex).__name__+'，请核对端口、网络、目录权限和 GUIDE.md 后重试。'))
    def poll():
        while not events.empty():
            kind,data=events.get()
            if kind=='finish':
                diag.config(state='normal')
                state.config(text='测试结束，结果见弹窗或任务监控。')
                messagebox.showinfo('接单测试','\n'.join(results),parent=root)
            elif kind=='result':
                results.append(data)
                state.config(text=data)
            elif kind=='confirm':
                host,target,response=data
                response.put(messagebox.askyesno('新增 Tailscale 私网路由',f'https://{host}/mcp\n→ {target}\n\n仅在私网创建持久路由。可访问设备仍需派单密钥。继续吗？',parent=root,default='no'))
            elif kind=='status':state.config(text=data)
            else:
                for b in (local,private):b.config(state='normal')
                if kind=='error':state.config(text=data,fg='#a13425')
                else:
                    host,port,caps=data
                    agents.config(text=executors(caps)+'  ·  启用 '+', '.join(prefs.load()['agents']))
                    desk.config(state='normal')
                    if host:
                        state.config(text=f'本机与私网自检通过 · 27 个工具 · 端口 {port}\n仍需在 Muse 端验证连接。',fg='#006b60')
                        write(prompt(host))
                        copybtn.config(state='normal')
                        key.config(state='normal')
                    else:
                        state.config(text=f'本机自检通过 · 27 个工具 · http://127.0.0.1:{port}/mcp',fg='#006b60')
                        write('本机模式下可直接打开控制台。需要远程连接时，请按 GUIDE.md 切换到私网。')
        root.after(130,poll)
    local=button(actions,'启动本机模式',lambda:start(False))
    private=button(actions,'一键连接 Tailscale 私网',lambda:start(True))
    button(actions,'无人值守',lambda:subprocess.Popen([str(Path(sys.executable).with_name('pythonw.exe')),'-B',str(BASE/'unattended.py')],cwd=BASE))
    button(actions,'查看教程',lambda:os.startfile(str(BASE/'GUIDE.md')))
    copybtn=button(buttons,'复制 Muse 提示词',copy)
    key=button(buttons,'定位密钥文件',lambda:subprocess.Popen(['explorer.exe','/select,',str(BASE/'token.txt')]))
    desk=button(buttons,'打开控制台',lambda:subprocess.Popen([str(Path(sys.executable).with_name('pythonw.exe')),'-B',str(BASE/'progress.pyw')],cwd=BASE))
    for b in (copybtn,key,desk):b.config(state='disabled')
    poll()
    if test:
        root.update()
        prefs.options(root,saved)
        root.update()
        assert copybtn.instate(['disabled'])
        events.put(('ok',('test.example.ts.net',18797,{'codex':{'cli_found':False},'deepseek':{'cli_found':False}})))
        poll()
        assert not copybtn.instate(['disabled']) and 'test.example.ts.net/mcp' in box.get('1.0','end')
        root.destroy()
    else:
        start_tray()
        root.mainloop()

if __name__=='__main__':main('--test' in sys.argv)
