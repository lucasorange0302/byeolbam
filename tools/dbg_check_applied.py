import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright
srv, base = T.local_server()
with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={'width':390,'height':844}, device_scale_factor=2, is_mobile=True, has_touch=True, locale='ko-KR', timezone_id='Asia/Seoul', user_agent=T.UA, service_workers='block')
    pg = ctx.new_page(); pg.goto(base+'/mobile.html#skymap', wait_until='load'); pg.wait_for_timeout(2600)
    print(pg.evaluate("""async()=>{
      const t=await (await fetch('app.js')).text();
      return {has383: t.includes('v3.83 — 남현님 「은하수 색차이'), len: t.length};
    }"""))
    print(pg.evaluate("""()=>{
      const svg=document.getElementById('skyMap');
      const ps=[...svg.querySelectorAll('path')].map(p=>[p.getAttribute('stroke'),p.getAttribute('stroke-width'),p.getAttribute('opacity')]);
      return ps.filter(x=>x[2]).slice(0,12);
    }"""))
    ctx.close(); br.close()
srv.shutdown()
