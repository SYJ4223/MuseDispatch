"""One notification icon per installation. Exiting never stops the server."""
import os,sys,msvcrt,subprocess
from pathlib import Path
import win32api,win32gui as gui,win32con as c
from settings import BASE,PORT
from wizard import monitor_url

def open_ui(script):
    subprocess.Popen([str(Path(sys.executable).with_name('pythonw.exe')),'-E','-s','-B','-X','utf8',str(BASE/script)],cwd=BASE,creationflags=subprocess.CREATE_NO_WINDOW)

def run(test=False):
    lock=(BASE/'tray.lock').open('a+b')
    lock.seek(0)
    try:msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
    except OSError:return
    def menu(hwnd,msg,w,l):
        if l==c.WM_LBUTTONDBLCLK:open_ui('progress.pyw')
        if l==c.WM_RBUTTONUP:
            m=gui.CreatePopupMenu()
            try:
                for i,name in enumerate(['连接助手','本机监控','无人值守','退出托盘（保持服务）'],1):gui.AppendMenu(m,c.MF_STRING,i,name)
                x,y=gui.GetCursorPos()
                gui.SetForegroundWindow(hwnd)
                choice=gui.TrackPopupMenu(m,c.TPM_RETURNCMD|c.TPM_RIGHTBUTTON,x,y,0,hwnd,None)
                if choice==1:open_ui('wizard.py')
                if choice==2:
                    try:os.startfile(monitor_url())
                    except Exception:open_ui('wizard.py')
                if choice==3:open_ui('unattended.py')
                if choice==4:gui.DestroyWindow(hwnd)
            finally:gui.DestroyMenu(m)
        return 0
    def close(hwnd,*args):
        gui.Shell_NotifyIcon(gui.NIM_DELETE,(hwnd,1))
        gui.PostQuitMessage(0)
        return 0
    def show(hwnd,*args):
        gui.Shell_NotifyIcon(gui.NIM_ADD,(hwnd,1,gui.NIF_ICON|gui.NIF_MESSAGE|gui.NIF_TIP,c.WM_USER+1,gui.LoadIcon(0,c.IDI_APPLICATION),'MuseDispatch 6 · '+str(PORT)))
        return 0
    cls=gui.WNDCLASS()
    cls.hInstance=win32api.GetModuleHandle(None)
    cls.lpszClassName='MuseDispatchTray'
    cls.lpfnWndProc={c.WM_USER+1:menu,c.WM_DESTROY:close,gui.RegisterWindowMessage('TaskbarCreated'):show}
    gui.RegisterClass(cls)
    hwnd=gui.CreateWindow(cls.lpszClassName,'MuseDispatch',0,0,0,0,0,0,0,cls.hInstance,None)
    show(hwnd)
    if test:gui.DestroyWindow(hwnd)
    gui.PumpMessages()
if __name__=='__main__':run('--test' in sys.argv)
