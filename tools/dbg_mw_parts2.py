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
    pg.evaluate("()=>{const sp=document.getElementById('bwSplash');if(sp)sp.remove();}")
    print(pg.evaluate("""()=>{
      const svg=document.getElementById('skyMap');
      const kids=[...svg.children].map(e=>e.tagName+(e.getAttribute('class')?'#'+e.getAttribute('class'):'')+':'+(e.childElementCount));
      return kids;
    }"""))
    el = pg.query_selector('#skyMap')
    pg.evaluate("()=>{document.querySelector('#skyMap g[clip-path]').style.display='none';}")
    pg.wait_for_timeout(200); el.screenshot(path=str(OUT/'m4_nomwgroup.png'))
    # also hide all circles/path/text? keep base
    ctx.close(); br.close()
srv.shutdown(); print('ok')
