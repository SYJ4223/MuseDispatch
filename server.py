from monitor import monitor
from pathlib import Path
import secrets, msvcrt, sys, logging
import uvicorn
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from starlette.responses import Response
import extensions, engine, v3, team, plans, threading

BASE=engine.BASE
lock=(BASE/'server.lock').open('a+b')
msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
key=BASE/'token.txt'
if not key.exists():
    with key.open('x') as f: f.write(secrets.token_urlsafe(40))
token=key.read_text().strip()
if len(token)<48: raise ValueError('invalid token')
from settings import PORT, HOST as host
mcp=FastMCP('MuseDispatch',stateless_http=True,json_response=True,max_request_body_size=65536,
    transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=True,
    allowed_hosts=[f'127.0.0.1:{PORT}']+([host+':443',host] if host else []),allowed_origins=['https://'+host] if host else []))
for fn in (engine.submit,engine.status,engine.recent,engine.health,engine.capabilities,engine.task_logs,engine.task_cancel,engine.artifacts,engine.task_review,engine.task_progress,v3.catalog,v3.project_history,v3.desktop_request,v3.browser_check,team.route,team.project_memory,team.collaborate,team.workflow_status,team.workflow_cancel,extensions.plugin_catalog,extensions.plugin_request,extensions.desktop_control,extensions.action_status,plans.plan_submit,plans.plan_status,plans.plan_cancel,plans.notifications): mcp.tool()(fn)
app=mcp.streamable_http_app()

async def gate(scope,receive,send):
    if scope['type']=='http':
        if scope['path'] in ('/monitor','/monitor/'):
            return await monitor(scope,receive,send)
        headers=dict(scope['headers'])
        if not secrets.compare_digest(headers.get(b'authorization',b''),b'Bearer '+token.encode()):
            return await Response(status_code=401,headers={'WWW-Authenticate':'Bearer'})(scope,receive,send)
    await app(scope,receive,send)

# Start workers only after the loopback port has been reserved.
import socket
listener=socket.socket()
listener.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
listener.bind(('127.0.0.1',PORT))
engine.init()
threading.Thread(target=team.watch,daemon=True).start()
uvicorn.Server(uvicorn.Config(gate,host='127.0.0.1',port=PORT,proxy_headers=False,access_log=False,log_level='warning')).run(sockets=[listener])
