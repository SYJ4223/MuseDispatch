import sys,json

from playwright.sync_api import sync_playwright

steps=json.loads(sys.stdin.buffer.readline())
html=sys.stdin.buffer.read()
url='https://workspace.invalid/'
policy="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: blob:; font-src data:; base-uri 'none'; form-action 'none'; frame-src 'none'; sandbox allow-scripts allow-same-origin"
results=[]
with sync_playwright() as p:
    b=p.chromium.launch(channel='msedge',headless=True,chromium_sandbox=True,args=['--disable-background-networking','--disable-extensions','--disable-webrtc','--no-proxy-server','--host-resolver-rules=MAP * ~NOTFOUND'])
    for width in (1366,390):
        ctx=b.new_context(offline=True,service_workers='block',accept_downloads=False,viewport={'width':width,'height':820})
        errors=[]
        ctx.route('**/*',lambda route:route.fulfill(body=html,content_type='text/html; charset=utf-8',headers={'Content-Security-Policy':policy}) if route.request.url==url else route.abort())
        page=ctx.new_page()
        page.on('pageerror',lambda ex:errors.append(True))
        page.goto(url,timeout=4000)
        page.wait_for_timeout(350)
        checks=[]
        for i,step in enumerate(steps):
            try:
                loc=page.locator(step['selector'])
                action=step['action']
                if action=='click':loc.click(timeout=600)
                elif action=='fill':loc.fill(step.get('value',''),timeout=600)
                else:
                    loc.wait_for(state='visible',timeout=600)
                    if step.get('value','') not in loc.inner_text(timeout=400):raise ValueError('mismatch')
                checks.append(True)
            except Exception:
                checks.append(False)
                break
        results.append(dict(width=width,checks=checks,errors=len(errors),**page.evaluate('''()=>({has_content:!!document.body?.innerText.trim(),overflow:document.documentElement.scrollWidth>innerWidth})''')))
        ctx.close()
    b.close()
print(json.dumps(dict(offline=True,views=results)))