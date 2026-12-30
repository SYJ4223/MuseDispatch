from client import *
import subprocess, time, socket, os
try:
    with socket.create_connection(('127.0.0.1',PORT),timeout=2): pass
except (ConnectionRefusedError, TimeoutError):
    with (BASE/'server.err').open('ab') as log:
        p=subprocess.Popen([sys.executable,'-B',str(BASE/'server.py')],cwd=BASE,
            creationflags=subprocess.CREATE_NO_WINDOW,stdin=subprocess.DEVNULL,stdout=log,stderr=log)
    for _ in range(30):
        if p.poll()!=None: raise SystemExit('Startup failed. See server.err')
        time.sleep(.5)
        try:
            with socket.create_connection(('127.0.0.1',PORT),timeout=1): break
        except OSError: pass
call('tools/list',{})
if '--desk' in sys.argv:
    child=Path(sys.executable).with_name('pythonw.exe')
    subprocess.Popen([str(child),'-B',str(BASE/'progress.pyw')],cwd=BASE,creationflags=subprocess.CREATE_NO_WINDOW)
elif '--web' in sys.argv:
    os.startfile(LOCAL[:-3]+'monitor')
elif '--check' not in sys.argv:
    sys.exit(subprocess.call([sys.executable,'-X','utf8',str(BASE/'client.py')]))
print('ready')
