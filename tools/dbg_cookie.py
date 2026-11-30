import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright
OUT = pathlib.Path(__file__).resolve().parent / 'out'
srv, base = T.local_server()
with sync_playwright() as p:
    br = p.chromium.launch()
    for w,h in [(390,844),(320,568)]:
        ctx = br.new_context(viewport={'width':w,'height':h}, device_scale_factor=2, is_mobile=True, has_touch=True, locale='ko-KR', timezone_id='Asia/Seoul', user_agent=T.UA, service_workers='block')
        ctx.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');}catch(e){}")
        pg = ctx.new_page()
        for view in ['#live','#today','#skymap']:
            pg.goto(base+'/mobile.html'+view, wait_until='load'); pg.wait_for_timeout(1800)
            print(w, view, pg.evaluate("""()=>{
              const e=document.getElementById('cookieFloat'); if(!e) return 'none';
              const r=e.getBoundingClientRect(); const cs=getComputedStyle(e);
              const els=[...document.querySelectorAll('#live .live-hud, #liveControls, #tabbar, .bottom-nav')].map(x=>{const b=x.getBoundingClientRect();return [x.id||x.className, Math.round(b.top), Math.round(b.bottom)];});
              return {left:Math.round(r.left), right:Math.round(r.right), top:Math.round(r.top), w:Math.round(r.width), anim:cs.animationName, ov: document.documentElement.scrollWidth-document.documentElement.clientWidth};
            }"""))
        pg.wait_for_timeout(300)
        ctx.close()
    br.close()
srv.shutdown()
