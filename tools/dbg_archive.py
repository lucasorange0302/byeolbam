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
    pg = ctx.new_page()
    errs=[]
    pg.on('pageerror', lambda e: errs.append('pageerror: '+str(e)[:200]))
    pg.on('console', lambda m: errs.append('console: '+m.text[:200]) if m.type=='error' else None)
    pg.goto(base+'/mobile.html#spacearchive', wait_until='load'); pg.wait_for_timeout(3500)
    print('errs', errs[:6])
    print(pg.evaluate("""()=>{
      const g=document.querySelectorAll('#saGrid .sa-card').length;
      return {cards:g, count: (document.querySelector('#saCount')||{}).textContent,
              note:(document.querySelector('#saMoreNote')||{}).textContent,
              first:(document.querySelector('#saGrid .sa-card strong')||{}).textContent};
    }"""))
    el = pg.query_selector('#spacearchive')
    el.screenshot(path=str(OUT/'dbg_archive.png'))
    # 새로 섞기
    before = pg.evaluate("()=>[...document.querySelectorAll('#saGrid .sa-card')].slice(0,3).map(e=>e.getAttribute('data-sa-open'))")
    pg.click('#saShuffle'); pg.wait_for_timeout(2500)
    after = pg.evaluate("()=>[...document.querySelectorAll('#saGrid .sa-card')].slice(0,3).map(e=>e.getAttribute('data-sa-open'))")
    print('shuffle diff', before, after)
    # 검색
    pg.fill('#saQ','nebula'); pg.wait_for_timeout(2500)
    print(pg.evaluate("()=>({count:(document.querySelector('#saCount')||{}).textContent, n:document.querySelectorAll('#saGrid .sa-card').length})"))
    ctx.close(); br.close()
srv.shutdown()
