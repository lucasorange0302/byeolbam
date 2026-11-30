import sys, pathlib, base64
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

    href = pg.evaluate("()=>{const i=document.querySelector('#skyMap g[clip-path] image');return i?i.getAttribute('href').slice(0,40):null;}")
    print('href', href)
    data = pg.evaluate("()=>{const i=document.querySelector('#skyMap g[clip-path] image');return i?i.getAttribute('href'):'';}")
    if data.startswith('data:image/png;base64,'):
        (OUT/'mwtex.png').write_bytes(base64.b64decode(data.split(',',1)[1]))
        print('saved mwtex.png')
    ctx.close(); br.close()
srv.shutdown()
