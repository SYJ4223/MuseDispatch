from client import *
import uuid
def check(url):
    try: call('tools/list',{},url,False)
    except urllib.error.HTTPError as e: assert e.code==401
    else: raise AssertionError('missing authentication')
    res=call('initialize',{'protocolVersion':'2025-06-18','capabilities':{},'clientInfo':{'name':'test','version':'1'}},url)
    print(res['serverInfo'])
    assert {t['name'] for t in call('tools/list',{},url)['tools']}=={'capabilities', 'recent', 'status', 'task_review', 'health', 'artifacts', 'submit', 'task_logs', 'task_cancel','task_progress','catalog','project_history','desktop_request','browser_check','route','project_memory','collaborate','workflow_status','workflow_cancel','desktop_control','plugin_catalog','plugin_request','action_status','plan_submit','plan_status','plan_cancel','notifications'}
    print('auth+tools OK')
check(LOCAL)
for args in [dict(agent='shell',task='test'),dict(agent='codex',task='test',follow_up='../bad')]:
    try: tool('submit',**args)
    except ValueError: pass
    else: raise AssertionError('input validation')
if '--remote' in sys.argv: check(REMOTE)
if '--smoke' in sys.argv:
    for name in (['deepseek'] if '--deepseek' in sys.argv else ['codex','deepseek']):
        kw=dict(agent=name,task='Only reply with exactly MUSE_OK. Do not use any tools or access files.',request_id=uuid.uuid4().hex)
        res=tool('submit',**kw)
        assert res['id']==tool('submit',**kw)['id']
        print(name,res['id'])
print(tool('recent'))
