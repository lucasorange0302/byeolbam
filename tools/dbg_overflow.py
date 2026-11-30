import sys, pathlib, json
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright
srv, base = T.local_server()
with sync_playwright() as p:
    br = p.chromium.launch(); ctx = br.new_context(viewport={'width':320,'height':568}, is_mobile=True, has_touch=True, locale='ko-KR', timezone_id='Asia/Seoul', user_agent=T.UA, service_workers='block')
    ctx.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');}catch(e){}")
    pg = ctx.new_page(); pg.goto(base+'/mobile.html'+(sys.argv[1] if len(sys.argv)>1 else '#board'), wait_until='load'); pg.wait_for_timeout(2600)
    print(pg.evaluate("""()=>{
      const dw=document.documentElement.scrollWidth, cw=document.documentElement.clientWidth;
      const out=[];
      document.querySelectorAll('body *').forEach(e=>{
        const r=e.getBoundingClientRect();
        if(r.width && r.right > cw+1 && r.left < cw) {
          const cs=getComputedStyle(e);
          if(cs.position==='fixed') return;
          out.push({tag:e.tagName, cls:(e.className||'').toString().slice(0,40), id:e.id, right:Math.round(r.right), w:Math.round(r.width)});
        }
      });
      return {dw, cw, n:out.length, sample:out.slice(0,12)};
    }"""))
    ctx.close(); br.close()
srv.shutdown()
