import sys, base64, pathlib
sys.path.insert(0,'tools')
import test_v38 as T
from playwright.sync_api import sync_playwright
tag=sys.argv[1] if len(sys.argv)>1 else 'before'
srv, base = T.local_server()
with sync_playwright() as p:
    br=p.chromium.launch()
    ctx,pg,errs=T.open_page(br,base,'mobile.html','#skymap',viewport=(390,844),mobile=True)
    ctx.close()
    ctx=br.new_context(viewport={'width':390,'height':844}, device_scale_factor=3, is_mobile=True, has_touch=True, locale='ko-KR', timezone_id='Asia/Seoul', user_agent=T.UA, service_workers='block')
    ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1'); } catch (e) {}")
    pg=ctx.new_page(); errs=[]
    pg.on('pageerror', lambda e: errs.append('pageerror: '+str(e)))
    pg.goto(base+'/mobile.html#skymap', wait_until='load')
    pg.wait_for_timeout(1500)
    pg.evaluate("window.OneulBam.setViewDate('2026-07-15','23:30')")
    pg.wait_for_timeout(1500)
    print('mw', pg.evaluate("JSON.stringify(window.LiveSky.mwMapTex())"))
    url = pg.evaluate("""()=>{const im=document.querySelector('#skyMap image'); return im?im.getAttribute('href'):null;}""")
    if url and url.startswith('data:image/png;base64,'):
        data=base64.b64decode(url.split(',',1)[1])
        pathlib.Path('tools/out/v382_mwmap_%s.png'%tag).write_bytes(data)
        print('png bytes', len(data))
    else:
        print('no image', str(url)[:80])
    el=pg.query_selector('#skyMap')
    if el: el.screenshot(path='tools/out/v382_skymap_%s.png'%tag)
    print('errs',errs[:2])
    ctx.close(); br.close()
srv.shutdown()
