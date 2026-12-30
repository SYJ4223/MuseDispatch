from pathlib import Path
import re
BASE=Path(__file__).resolve().parent
def setting(name,default):
    path=BASE/name
    return path.read_text('utf-8-sig').strip() if path.exists() else default
PORT=int(setting('port.txt','18797'))
HOST=setting('host.txt','').lower()
if not 1024<=PORT<=65535:raise ValueError('Invalid port.txt')
if HOST and not re.fullmatch(r'[a-z0-9-]+[.][a-z0-9-]+[.]ts[.]net',HOST):raise ValueError('Expected machine.tailnet.ts.net in host.txt')
LOCAL=f'http://127.0.0.1:{PORT}/mcp'
REMOTE='https://'+HOST+'/mcp' if HOST else None
ROOT=BASE/'workspaces'
