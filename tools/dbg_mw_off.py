import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright
OUT = pathlib.Path(__file__).resolve().parent / 'out'
srv, base = T.local_server()
with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={'width':390,'height':844}, device_scale_factor=2, is_mobile=True, has_touch=True, locale='ko-KR', timezone_id='Asia/Seoul', user_agent=T.UA, service_workers='block')
    ctx.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');}catch(e){}")
    pg = ctx.new_page(); pg.goto(base+'/mobile.html#skymap', wait_until='load'); pg.wait_for_timeout(2600)
    pg.evaluate("""()=>{const sp=document.getElementById('bwSplash');if(sp)sp.remove();}""")
    info = pg.evaluate("""()=>{
      const svg=document.getElementById('skyMap');
      const imgs=[...svg.querySelectorAll('image')];
      const paths=[...svg.querySelectorAll('path')].length;
      return {imgs: imgs.map(i=>({w:i.getAttribute('width'), h:i.getAttribute('height'), len:(i.getAttribute('href')||'').length})), paths};
    }""")
    print(info)
    el = pg.query_selector('#skyMap'); el.screenshot(path=str(OUT/'dbg_mw_with.png'))
    pg.evaluate("""()=>{document.querySelectorAll('#skyMap image').forEach(i=>i.style.display='none');}""")
    pg.wait_for_timeout(300)
    el = pg.query_selector('#skyMap'); el.screenshot(path=str(OUT/'dbg_mw_without.png'))
    ctx.close(); br.close()
srv.shutdown()
