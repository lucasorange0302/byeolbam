import sys, pathlib, json
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright
srv, base = T.local_server()
with sync_playwright() as p:
    br = p.chromium.launch(); ctx = br.new_context(viewport={'width':390,'height':844}, is_mobile=True, has_touch=True, locale='ko-KR', timezone_id='Asia/Seoul', user_agent=T.UA, service_workers='block')
    pg = ctx.new_page(); errs=[]
    pg.on('pageerror', lambda e: errs.append(str(e)[:200]))
    pg.on('console', lambda m: errs.append('c:'+m.text[:160]) if m.type=='error' else None)
    pg.goto(base+'/mobile.html#mysky', wait_until='load'); pg.wait_for_timeout(4500)
    print('errs', errs[:5])
    print(pg.evaluate("()=>({cards: document.querySelectorAll('#msGrid .ms-card').length, count:(document.querySelector('#msCount')||{}).textContent, shared: SkyBoard.shared? SkyBoard.shared():null})"))
    print(pg.evaluate("()=>[...document.querySelectorAll('#msGrid .ms-card img')].slice(0,3).map(i=>i.getAttribute('src').slice(0,80))"))
    ctx.close(); br.close()
srv.shutdown()
