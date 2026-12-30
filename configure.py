"""Optional first-run setup. Never starts services or modifies system networking."""
from pathlib import Path
import sys,shutil,re,socket,importlib.util,os
base=Path(__file__).resolve().parent
def check():
    for name in ['codex.exe','dsh.cmd','node.exe','tailscale.exe','ffmpeg.exe']:
        print(name,shutil.which(name) or '未找到')
    for name in ['tkinter','psutil','mcp','uvicorn','playwright']:
        print(name,'已安装' if importlib.util.find_spec(name) else '未安装')
    print('Edge', '已检测到' if any((Path(os.environ.get(k,''))/'Microsoft/Edge/Application/msedge.exe').is_file() for k in ['ProgramFiles(x86)','ProgramFiles','LOCALAPPDATA']) else '未检测到默认安装位置')
    print('只检查程序与模块，不检查登录、网络或余额。')
def configure(port,host):
    if not port.isascii() or not port.isdigit() or not 1024<=int(port)<=65535:raise ValueError('端口应为 1024 至 65535')
    if host and not re.fullmatch(r'[a-z0-9-]+[.][a-z0-9-]+[.]ts[.]net',host):raise ValueError('请填写完整的 Tailscale 设备域名，或留空')
    if (base/'server.lock').exists():raise ValueError('仅限首次启动前配置，已有实例请按说明维护')
    with socket.socket() as s:s.bind(('127.0.0.1',int(port)))
    for n,value in [('port.txt',str(int(port))),('host.txt',host)]:
        (base/n).write_text(value,encoding='utf8')
if __name__=='__main__':
    check()
    if '--check' not in sys.argv:
        port=input('本机端口 [18797] > ').strip() or '18797'
        host=input('可选 Tailscale 设备域名，留空仅本机 > ').strip().lower()
        if input('输入 YES 保存到此项目（不更改 Tailscale 路由） > ').strip()=='YES':
            configure(port,host)
            print('已保存，请运行 Start.cmd')
