import pathlib, time
from playwright.sync_api import sync_playwright
URL = pathlib.Path('/workspace/astronomy-site/별밤지도.html').as_uri()
with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_page(viewport={'width':390,'height':844})
    pg.goto(URL); pg.wait_for_timeout(1000)
    pg.click('#btnMore'); pg.wait_for_timeout(300)
    print('menu:', pg.evaluate("""() => { const m=document.getElementById('moreMenu'); const cs=getComputedStyle(m); const r=m.getBoundingClientRect(); return {pos:cs.position, w:Math.round(r.width), l:Math.round(r.left), t:Math.round(r.top), h:Math.round(r.height)}; }"""))
    pg.screenshot(path='/workspace/work/mobile-more.png')
    # SkyView timing
    t0=time.time()
    pg.evaluate("""() => new Promise(res => { const i=new Image(); i.onload=()=>res(i.naturalWidth); i.onerror=()=>res(-1); i.src='https://skyview.gsfc.nasa.gov/current/cgi/runquery.pl?Survey=DSS2%20Blue&Position=279.2346,38.7837&Size=3.00&Pixels=480&Return=JPEG'; })""")
    print('skyview seconds:', round(time.time()-t0,2))
    b.close()
