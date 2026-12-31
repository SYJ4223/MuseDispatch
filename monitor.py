from pathlib import Path
from html import escape
from settings import PORT
from contextlib import closing
import engine,json
import remote_artifacts
import secrets, sqlite3, time
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, Response
from starlette.concurrency import run_in_threadpool

base=Path(__file__).resolve().parent
file=base/'viewer.txt'
if not file.exists():
    with file.open('x') as f: f.write(secrets.token_urlsafe(24))
viewer=file.read_text().strip().encode()
if len(viewer)!=32: raise ValueError('Invalid viewer key')
page=(base/'monitor.html').read_text(encoding='utf8')
headers={'Cache-Control':'no-store','Referrer-Policy':'no-referrer','X-Content-Type-Options':'nosniff',
         'Content-Security-Policy':"default-src 'none'; connect-src 'self'; frame-src 'self'; img-src blob: data:; script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"}

def snapshot(job):
    with closing(sqlite3.connect((base/'queue.sqlite').as_uri()+'?mode=ro',uri=True,timeout=1)) as db:
        db.row_factory=sqlite3.Row
        if job:
            row=db.execute('select id,task,result,options,usage,status,verdict,timeout_minutes,parent_id from jobs where id=?',(job,)).fetchone()
            flow=db.execute('select id,stage,reason from flows where id=?',(job.rsplit('-',1)[0],)).fetchone()
            return dict(row,flow=dict(flow) if flow else None,sharing=remote_artifacts.FLAG.is_file(),options=json.loads(row['options']),usage=json.loads(row['usage'] or 'null'),phase=engine.phase(row),logs=engine.events(db,job),artifacts=remote_artifacts.describe(job,engine.files(db,job))) if row else None
        rows=db.execute("""select id,agent,status,result,verdict,created,finished,timeout_minutes,parent_id,substr(task,1,100) as title
            from jobs order by status='running' desc,status='queued' desc,rowid desc limit 100""")
        return dict(now=int(time.time()),health=engine.health(),rows=[dict(id=r['id'],agent=r['agent'],title=r['title'],created=r['created'],finished=r['finished'],status=engine.phase(r),timeout_minutes=r['timeout_minutes'],parent_id=r['parent_id'],
            **(engine.timing(db,r) if r['status']=='running' else {})) for r in rows])

def named_page():
    try:title=(base/'space-name.txt').read_text('utf8').strip()
    except (OSError,UnicodeError):return page
    if not title or len(title)>32 or not title.isprintable():return page
    return page.replace('MuseDispatch · 任务',escape(title)+' · 任务',2)

pending=None
async def monitor(scope,receive,send):
    global pending
    req=Request(scope)
    if req.method=='POST':
        host=f'127.0.0.1:{PORT}'
        local=(req.client and req.client.host=='127.0.0.1' and req.headers.get('host')==host
               and req.headers.get('origin') in (None,'http://'+host))
        ticket=req.headers.get('x-once','').encode()
        if local and secrets.compare_digest(req.headers.get('x-view-key','').encode(),viewer):
            pending=(secrets.token_urlsafe(24),time.monotonic()+30)
            res=JSONResponse({'ticket':pending[0]},headers=headers)
        elif local and pending and time.monotonic()<pending[1] and secrets.compare_digest(ticket,pending[0].encode()):
            pending=None
            res=JSONResponse({'key':viewer.decode()},headers=headers)
        else:res=Response(status_code=401,headers=headers)
    elif req.method!='GET':
        res=Response(status_code=405,headers=headers)
    elif 'file' in req.query_params:
        if not secrets.compare_digest(req.headers.get('x-view-key','').encode(),viewer):
            res=Response(status_code=401,headers=headers)
        else:
            try:
                data,mime,disposition=await run_in_threadpool(
                    remote_artifacts.read,req.query_params.get('job',''),req.query_params['file'],
                    req.query_params.get('preview')=='1')
                res=Response(data,media_type=mime,headers=headers | ({'Content-Disposition':disposition} if disposition else {}))
            except PermissionError:
                res=Response(status_code=403,headers=headers)
            except Exception:
                res=Response(status_code=404,headers=headers)
    elif 'data' not in req.query_params:
        res=HTMLResponse(named_page(),headers=headers)
    elif not secrets.compare_digest(req.headers.get('x-view-key','').encode(),viewer):
        res=Response(status_code=401,headers=headers)
    else:
        try:
            data=await run_in_threadpool(snapshot,req.query_params.get('job'))
            res=JSONResponse(data,status_code=200 if data else 404,headers=headers)
        except sqlite3.Error:
            res=Response(status_code=503,headers=headers)
    await res(scope,receive,send)
