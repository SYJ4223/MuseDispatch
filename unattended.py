"""Optional per-user supervisor. No remote controls or Windows power-plan changes."""
import ctypes,json,msvcrt,os,subprocess,sys,time
from pathlib import Path
import psutil
from settings import BASE,PORT

MODE=BASE/'unattended.mode'
STATE=BASE/'unattended.state'
PYW=Path(sys.executable).with_name('pythonw.exe')
SCRIPT=BASE/'unattended.py'
ARGS=f'-E -s -B "{SCRIPT}" --watch'

def mode():
    try:return MODE.read_text('ascii').strip()
    except FileNotFoundError:return 'off'

def info():
    result=dict(enabled=False,watching=False,keep_awake=False,power='unknown',service='unknown')
    try:
        result['enabled']=mode() in ('ac','normal')
        if result['enabled'] and 0<=time.time()-STATE.stat().st_mtime<20:
            state=json.loads(STATE.read_text('ascii'))
            result.update(watching=True,keep_awake=bool(state['awake']),power=state['power'],service=state['service'])
    except (OSError,ValueError,KeyError,TypeError):pass
    return result

def shortcut(enable,folder=None):
    from win32com.client.dynamic import Dispatch
    shell=Dispatch('WScript.Shell')
    link=(folder or Path(shell.SpecialFolders('Startup')))/f'MuseDispatch-{PORT}.lnk'
    item=shell.CreateShortcut(str(link))
    if link.exists():
        if Path(item.TargetPath)!=PYW or item.Arguments!=ARGS:
            raise ValueError('同名启动项属于其他安装，请先核对。')
        if not enable:link.unlink()
    elif enable:
        item.TargetPath=str(PYW)
        item.Arguments=ARGS
        item.WorkingDirectory=str(BASE)
        item.Description='MuseDispatch 登录时启动与异常恢复'
        item.Save()
        if not link.is_file():raise OSError('未创建启动项')
    return link

def apply(value):
    if value not in ('off','normal','ac'):raise ValueError('未知模式')
    if value!='off' and not all((BASE/n).is_file() for n in ('token.txt','server.lock','queue.sqlite')):
        raise ValueError('请先使用连接助手完成一次本机或私网自检。')
    link=shortcut(value!='off')
    tmp=MODE.with_suffix('.tmp')
    tmp.write_text(value,'ascii')
    tmp.replace(MODE)
    if value!='off':
        subprocess.Popen([str(PYW),'-E','-s','-B',str(SCRIPT),'--watch'],cwd=BASE,creationflags=subprocess.CREATE_NO_WINDOW)
    return link

def power():
    status=(ctypes.c_ubyte*12)()
    if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(status)):
        return {0:'battery',1:'ac'}.get(status[0],'unknown')
    return 'unknown'

def request(active):
    return bool(ctypes.windll.kernel32.SetThreadExecutionState(ctypes.c_uint(0x80000000 | int(active))))

def listener():
    for c in psutil.net_connections(kind='tcp4'):
        if c.status!='LISTEN' or c.laddr.port!=PORT or c.laddr.ip not in ('127.0.0.1','0.0.0.0'):continue
        if c.pid and c.laddr.ip=='127.0.0.1':
            try:
                proc=psutil.Process(c.pid)
                if any(Path(a)==BASE/'server.py' for a in proc.cmdline()[1:]):return 'online'
            except psutil.Error:pass
        return 'conflict'
    return 'missing'

def log(msg):
    with (BASE/'unattended.log').open('a',encoding='utf8') as f:
        print(time.strftime('%Y-%m-%d %H:%M:%S'),msg,file=f)

def launch():
    with (BASE/'server.err').open('ab') as f:
        subprocess.Popen([str(PYW.with_name('python.exe')),'-E','-s','-B',str(BASE/'server.py')],
            stdin=subprocess.DEVNULL,stdout=f,stderr=f,cwd=BASE,creationflags=subprocess.CREATE_NO_WINDOW)

def watch():
    with (BASE/'unattended.lock').open('a+b') as lock:
        lock.seek(0)
        try:msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:return
        awake=False
        retry=0
        delay=10
        previous=None
        try:
            while (value:=mode()) in ('ac','normal'):
                source=power()
                wanted=value=='ac' and source=='ac'
                if wanted!=awake:
                    if request(wanted):awake=wanted
                    else:log('power request failed')
                try:
                    current=listener()
                    if current=='online':delay=10
                    elif current=='missing' and time.monotonic()>=retry:
                        retry=time.monotonic()+delay
                        delay=min(delay*2,300)
                        launch()
                        log('started server')
                except (psutil.Error,OSError) as ex:current=type(ex).__name__
                status=dict(power=source,awake=awake,service=current,pid=os.getpid())
                if status!=previous:
                    temp=STATE.with_suffix('.new')
                    temp.write_text(json.dumps(status),'ascii')
                    temp.replace(STATE)
                    if current!='online':log(current)
                    previous=status
                else:os.utime(STATE,None)
                time.sleep(5)
        finally:
            request(False)
            STATE.unlink(missing_ok=True)

def panel(test=False):
    import tkinter as tk
    from tkinter import ttk,messagebox
    root=tk.Tk()
    if test:root.withdraw()
    root.title('MuseDispatch · 无人值守')
    root.option_add('*Font',('Microsoft YaHei UI',10))
    f=ttk.Frame(root,padding=22)
    f.pack(fill='both',expand=True)
    ttk.Label(f,text='无人值守',font=('Microsoft YaHei UI',16,'bold')).pack(anchor='w')
    status=ttk.Label(f)
    status.pack(anchor='w',pady=12)
    setting=tk.StringVar(value=mode())
    for key,title in [('ac','登录后启动，异常退出自动重启，接电时防自动休眠'),('normal','登录后启动，异常退出自动重启，不干预休眠'),('off','关闭自动启动和守护，保留当前调度服务')]:
        ttk.Radiobutton(f,text=title,value=key,variable=setting).pack(anchor='w',pady=5)
    ttk.Label(f,text='电池供电时遵循系统设置。仍允许关屏、锁屏和手动睡眠。\n中断的任务不会重派。桌面和插件继续逐次本机确认。',foreground='#466079').pack(anchor='w',pady=14)
    def save():
        try:
            apply(setting.get())
            messagebox.showinfo('已保存','新设置将在数秒内生效。',parent=root)
        except Exception as ex:messagebox.showerror('设置失败',str(ex),parent=root)
    def refresh():
        s=info()
        status.configure(text=('守护运行中' if s['watching'] else '守护未响应或启动中' if s['enabled'] else '守护关闭')+
                         '  ·  '+('正在防自动休眠' if s['keep_awake'] else '系统默认休眠策略'))
        root.after(2500,refresh)
    ttk.Button(f,text='保存设置',command=save).pack(anchor='e')
    refresh()
    if test:root.update();root.destroy()
    else:root.mainloop()

if __name__=='__main__':
    if '--watch' in sys.argv:
        if mode() in ('ac','normal') and (BASE/'tray.py').exists():
            from wizard import start_tray
            start_tray()
        watch()
    elif len(sys.argv)==3 and sys.argv[1]=='--set':print(apply(sys.argv[2]))
    else:panel('--test' in sys.argv)
