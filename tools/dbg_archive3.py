import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright
srv, base = T.local_server()
with sync_playwright() as p:
    br = p.chromium.launch(); ctx = br.new_context(viewport={'width':390,'height':844}, is_mobile=True, has_touch=True, locale='ko-KR', timezone_id='Asia/Seoul', user_agent=T.UA, service_workers='block')
    pg = ctx.new_page(); msgs=[]
    pg.on('console', lambda m: msgs.append(m.type+': '+m.text[:200]))
    pg.on('pageerror', lambda e: msgs.append('pageerror: '+str(e)[:300]))
    pg.goto(base+'/mobile.html#spacearchive', wait_until='load'); pg.wait_for_timeout(3000)
    print('\n'.join(msgs[:12]))
    ctx.close(); br.close()
srv.shutdown()
