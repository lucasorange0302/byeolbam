import pathlib, functools, http.server, socketserver, threading
from playwright.sync_api import sync_playwright
PORT=8798; ROOT=str(pathlib.Path(__file__).resolve().parent.parent)
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*a): pass
socketserver.ThreadingTCPServer.allow_reuse_address=True
srv=socketserver.ThreadingTCPServer(('127.0.0.1',PORT),functools.partial(Q,directory=ROOT))
srv.daemon_threads=True; threading.Thread(target=srv.serve_forever,daemon=True).start()
OUT=pathlib.Path('/workspace/screenshots/records'); OUT.mkdir(parents=True,exist_ok=True)
with sync_playwright() as p:
    b=p.chromium.launch()
    pg=b.new_page(viewport={'width':390,'height':900},has_touch=True,is_mobile=True,device_scale_factor=2)
    pg.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');localStorage.setItem('ob.regionSeen','1');}catch(e){}")
    pg.goto('http://127.0.0.1:%d/mobile.html#records'%PORT,wait_until='load')
    pg.wait_for_timeout(2200)
    pg.evaluate("()=>{const fv=document.getElementById('firstVisit');if(fv&&!fv.hidden){const k=fv.querySelector('[data-fv=\"keep\"]');if(k)k.click();}}")
    pg.wait_for_timeout(400)
    for rid in ['ton618','stephenson','sirius','proxima','jades']:
        pg.evaluate("(r)=>window.Records.open(r)",rid)
        pg.wait_for_timeout(500)
        el=pg.query_selector('#recList .rec-card[data-rec="%s"] .rec-fig'%rid)
        el.scroll_into_view_if_needed(); pg.wait_for_timeout(300)
        el.screenshot(path=str(OUT/('fig-%s.png'%rid)))
    for rid in ['ton618','stephenson','venus','sirius']:
        pg.evaluate("(r)=>window.Records.open(r)",rid)
        pg.wait_for_timeout(400)
        el=pg.query_selector('#recList .rec-card[data-rec="%s"]'%rid)
        el.scroll_into_view_if_needed(); pg.wait_for_timeout(300)
        el.screenshot(path=str(OUT/('card-%s.png'%rid)))
    b.close()
srv.shutdown()
print('ok')
