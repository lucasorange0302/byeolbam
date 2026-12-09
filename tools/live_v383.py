import sys, pathlib, json
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright
OUT = pathlib.Path(__file__).resolve().parent / 'out'
SITES = [('vercel', 'https://parallax-kr.vercel.app'), ('pages', 'https://lucasorange0302.github.io/parallax')]

def run(br, name, base):
    ctx = br.new_context(viewport={'width':390,'height':844}, device_scale_factor=2, is_mobile=True, has_touch=True,
                         locale='ko-KR', timezone_id='Asia/Seoul', user_agent=T.UA, service_workers='block')
    ctx.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');}catch(e){}")
    pg = ctx.new_page(); errs=[]
    pg.on('pageerror', lambda e: errs.append('pageerror: '+str(e)[:160]))
    pg.on('console', lambda m: errs.append('console: '+m.text[:150]) if m.type=='error' and 'Failed to load resource' not in m.text else None)
    pg.goto(base + '/mobile.html#spacearchive', wait_until='load'); pg.wait_for_timeout(4200)
    pg.evaluate("()=>{const s=document.getElementById('bwSplash');if(s)s.remove();const w=document.getElementById('bwWelcome');if(w)w.remove();}")
    st = pg.evaluate("""()=>({ver:(document.getElementById('appVer')||{}).textContent,
      cards:document.querySelectorAll('#saGrid .sa-card').length,
      count:(document.querySelector('#saCount')||{}).textContent})""")
    print(name, 'archive', st)
    pg.evaluate("()=>window.scrollTo(0,0)")
    pg.screenshot(path=str(OUT/('v383_live_%s_archive.png'%name)))
    pg.goto(base + '/mobile.html#records', wait_until='load'); pg.wait_for_timeout(2600)
    print(name, 'records', pg.evaluate("()=>window.Records.count()"))
    pg.goto(base + '/mobile.html#board', wait_until='load'); pg.wait_for_timeout(3200)
    print(name, 'board', pg.evaluate("""()=>({posts:document.querySelectorAll('#bdList .bd-post').length,
      first:(document.querySelector('#bdList .bd-ttl')||{}).textContent})"""))
    pg.screenshot(path=str(OUT/('v383_live_%s_board.png'%name)))
    pg.goto(base + '/mobile.html#mysky', wait_until='load'); pg.wait_for_timeout(3200)
    print(name, 'mysky', pg.evaluate("""()=>({cards:document.querySelectorAll('#msGrid .ms-card').length,
      shared:[...document.querySelectorAll('#msGrid img')].filter(i=>(i.src||'').includes('supabase')).length})"""))
    pg.goto(base + '/mobile.html#skymap', wait_until='load'); pg.wait_for_timeout(3200)
    pg.evaluate("()=>{const s=document.getElementById('bwSplash');if(s)s.remove();}")
    el = pg.query_selector('#skyMap'); el.screenshot(path=str(OUT/('v383_live_%s_skymap.png'%name)))
    print(name, 'errs', errs[:4])
    ctx.close()

with sync_playwright() as p:
    br = p.chromium.launch()
    for n,b in SITES:
        try: run(br,n,b)
        except Exception as e: print(n, 'ERR', repr(e)[:200])
    br.close()
