import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright
from PIL import Image
OUT = pathlib.Path(__file__).resolve().parent / 'out'
srv, base = T.local_server()
def lum(path):
    im = Image.open(path).convert('RGB'); px = im.load(); w,h = im.size
    cx, cy, R = w/2, h/2*0.96, w/2*0.92
    tot=n=0
    for y in range(0,h,2):
        for x in range(0,w,2):
            if (x-cx)**2 + (y-cy)**2 > R*R: continue
            r,g,b = px[x,y]; tot += (r+g+b)/3; n+=1
    return round(tot/n,2)
with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={'width':390,'height':844}, device_scale_factor=2, is_mobile=True, has_touch=True, locale='ko-KR', timezone_id='Asia/Seoul', user_agent=T.UA, service_workers='block')
    ctx.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');}catch(e){}")
    pg = ctx.new_page(); pg.goto(base+'/mobile.html#skymap', wait_until='load'); pg.wait_for_timeout(2600)
    el = pg.query_selector('#skyMap')
    def snap(tag):
        pg.wait_for_timeout(150); el.screenshot(path=str(OUT/('lay_%s.png'%tag))); return lum(str(OUT/('lay_%s.png'%tag)))
    print('A full        ', snap('A'))
    pg.evaluate("()=>{document.querySelector('#skyMap g[clip-path]').style.display='none';}")
    print('B no MW group ', snap('B'))
    pg.evaluate("()=>{document.querySelectorAll('#skyMap path').forEach(p=>{if(p.getAttribute('opacity'))p.style.display='none';});}")
    print('C no dots     ', snap('C'))
    pg.evaluate("()=>{document.querySelectorAll('#skyMap circle').forEach(p=>p.style.display='none');}")
    print('D bg only     ', snap('D'))
    ctx.close(); br.close()
srv.shutdown()
