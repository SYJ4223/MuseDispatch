import ctypes as ct, os, subprocess,json
from ctypes import wintypes as w
import psutil
u=ct.WinDLL('user32')
callback=ct.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
def windows(app):
    found={}
    @callback
    def visit(hwnd,_):
        h=w.HWND(hwnd)
        pid=w.DWORD()
        u.GetWindowThreadProcessId(h,ct.byref(pid))
        if pid.value==os.getpid() or not u.IsWindowVisible(h):return True
        try:
            p=psutil.Process(pid.value)
            if p.name().casefold()!=app.casefold()+'.exe':return True
            buf=ct.create_unicode_buffer(1024)
            if u.GetWindowTextW(h,buf,1024):found[hwnd]=(pid.value,p.create_time(),buf.value)
        except psutil.Error:pass
        return True
    u.EnumWindows(visit,0)
    return found

INVOKE=r"""
$ErrorActionPreference='Stop'
Add-Type -AssemblyName UIAutomationClient
$d=[Console]::ReadLine() | ConvertFrom-Json
$root=[Windows.Automation.AutomationElement]::FromHandle([IntPtr][long]$d.hwnd)
if($root.Current.ProcessId -ne $d.process -or $root.Current.Name -cne $d.title){throw 'window changed'}
$filter=[Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::NameProperty,$d.name)
$matchesFound=@($root.FindAll([Windows.Automation.TreeScope]::Descendants,$filter) | Where-Object {
 $_.Current.ControlType -eq [Windows.Automation.ControlType]::Button -and $_.Current.IsEnabled -and !$_.Current.IsOffscreen
})
if($matchesFound.Count -ne 1){throw 'need one visible button'}
$matchesFound[0].GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
"""
def control(data,target):
    hwnd,info=target
    if windows(data['app']).get(hwnd)!=info:raise ValueError('window changed')
    action=data['action']
    h=w.HWND(hwnd)
    if action=='invoke':
        exe=os.path.join(os.environ['SystemRoot'],'System32','WindowsPowerShell','v1.0','powershell.exe')
        payload=json.dumps(dict(hwnd=hwnd,process=info[0],title=info[2],name=data['button']))
        subprocess.run([exe,'-NoProfile','-NonInteractive','-Command',INVOKE],input=(payload+'\n').encode('ascii'),capture_output=True,timeout=12,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
    elif action=='focus':
        if not u.SetForegroundWindow(h):raise RuntimeError('focus')
    elif not u.ShowWindowAsync(h,{'maximize':3,'minimize':6,'restore':9}[action]):raise RuntimeError('window')
    return 'Windows 已接收操作，应用内结果需另行核对'
