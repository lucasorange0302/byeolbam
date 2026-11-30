import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright
srv, base = T.local_server()
with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={'width':390,'height':844}, is_mobile=True, has_touch=True, locale='ko-KR', timezone_id='Asia/Seoul', user_agent=T.UA, service_workers='block')
    pg = ctx.new_page(); pg.goto(base+'/mobile.html#spacearchive', wait_until='load'); pg.wait_for_timeout(1500)
    print(pg.evaluate("""async()=>{
      try { const r = await fetch('assets/data/archive/manifest.json'); return 'ok '+r.status; }
      catch(e){ return 'ERR '+e.message; }
    }"""))
    print(pg.evaluate("""async()=>{
      try { const r = await fetch('assets/data/archive/c000.json'); const j = await r.json(); return 'ok '+r.status+' items='+j.items.length; }
      catch(e){ return 'ERR '+e.message; }
    }"""))
    ctx.close(); br.close()
srv.shutdown()
