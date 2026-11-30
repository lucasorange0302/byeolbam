import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright
srv, base = T.local_server()
with sync_playwright() as p:
    br = p.chromium.launch(); ctx = br.new_context(viewport={'width':320,'height':568}, is_mobile=True, has_touch=True, locale='ko-KR', timezone_id='Asia/Seoul', user_agent=T.UA, service_workers='block')
    ctx.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');}catch(e){}")
    pg = ctx.new_page(); pg.goto(base+'/mobile.html#board', wait_until='load'); pg.wait_for_timeout(2500)
    print(pg.evaluate("""()=>{
      const rows=[];
      let e=document.querySelector('#bdChips');
      while(e && e.tagName!=='BODY'){
        const r=e.getBoundingClientRect(); const cs=getComputedStyle(e);
        rows.push([e.tagName+'.'+((e.className||'').toString().split(' ')[0]), Math.round(r.left), Math.round(r.width), cs.paddingLeft, cs.paddingRight, cs.boxSizing, cs.display, cs.minWidth]);
        e=e.parentElement;
      }
      return rows;
    }"""))
    ctx.close(); br.close()
srv.shutdown()
