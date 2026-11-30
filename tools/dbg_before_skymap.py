import sys, pathlib, functools, http.server, socketserver, threading
sys.path.insert(0, '/workspace/astronomy-site/tools')
import test_v38 as T
from playwright.sync_api import sync_playwright
ROOT = pathlib.Path('/workspace/deploy/astronomy--pickle')
OUT = pathlib.Path('/workspace/astronomy-site/tools/out')
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
h = functools.partial(Q, directory=str(ROOT))
class S(socketserver.ThreadingTCPServer):
    allow_reuse_address = True; daemon_threads = True
srv = S(('127.0.0.1', 0), h); threading.Thread(target=srv.serve_forever, daemon=True).start()
base = 'http://127.0.0.1:%d' % srv.server_address[1]
with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={'width':390,'height':844}, device_scale_factor=2, is_mobile=True, has_touch=True, locale='ko-KR', timezone_id='Asia/Seoul', user_agent=T.UA, service_workers='block')
    ctx.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');}catch(e){}")
    pg = ctx.new_page(); pg.goto(base+'/mobile.html#skymap', wait_until='load'); pg.wait_for_timeout(2600)
    pg.evaluate("()=>{const sp=document.getElementById('bwSplash');if(sp)sp.remove();}")
    pg.wait_for_timeout(300)
    el = pg.query_selector('#skyMap'); el.screenshot(path=str(OUT/'v383_skymap_before.png'))
    ctx.close(); br.close()
srv.shutdown()
print('ok')
