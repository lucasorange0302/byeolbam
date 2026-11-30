import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright
OUT = pathlib.Path(__file__).resolve().parent / 'out'
srv, base = T.local_server()
def measure(path):
    from PIL import Image
    im = Image.open(path).convert('RGB'); px = im.load()
    def avg(x0,y0,x1,y1):
        s=[0,0,0]; n=0
        for y in range(y0,y1,3):
            for x in range(x0,x1,3):
                r,g,b=px[x,y]; s[0]+=r; s[1]+=g; s[2]+=b; n+=1
        return [round(v/n,1) for v in s]
    band = avg(420,120,540,220); dark = avg(150,420,260,520)
    return band, dark, [round(band[i]-dark[i],1) for i in range(3)]
with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={'width':390,'height':844}, device_scale_factor=2, is_mobile=True, has_touch=True, locale='ko-KR', timezone_id='Asia/Seoul', user_agent=T.UA, service_workers='block')
    ctx.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');}catch(e){}")
    pg = ctx.new_page(); pg.goto(base+'/mobile.html#skymap', wait_until='load'); pg.wait_for_timeout(2600)
    pg.evaluate("()=>{const sp=document.getElementById('bwSplash');if(sp)sp.remove();}")
    counts = pg.evaluate("""()=>{
      const svg=document.getElementById('skyMap');
      const g=svg.querySelector('g[clip-path]');
      return {paths: g.querySelectorAll('path').length, imgs: g.querySelectorAll('image').length,
              halo: g.querySelectorAll('path[filter]').length,
              fine: [...g.querySelectorAll('path')].filter(p=>p.getAttribute('stroke-width')==='0.6').length};
    }""")
    print(counts)
    el = pg.query_selector('#skyMap')
    el.screenshot(path=str(OUT/'m0.png')); print('base', measure(str(OUT/'m0.png')))
    pg.evaluate("()=>{document.querySelectorAll('#skyMap g[clip-path] image').forEach(i=>i.style.display='none');}")
    pg.wait_for_timeout(200); el.screenshot(path=str(OUT/'m1.png')); print('no image', measure(str(OUT/'m1.png')))
    pg.evaluate("()=>{document.querySelectorAll('#skyMap g[clip-path] path[filter]').forEach(i=>i.style.display='none');}")
    pg.wait_for_timeout(200); el.screenshot(path=str(OUT/'m2.png')); print('no image+halo', measure(str(OUT/'m2.png')))
    pg.evaluate("()=>{[...document.querySelectorAll('#skyMap g[clip-path] path')].filter(p=>p.getAttribute('stroke-width')==='0.6').forEach(i=>i.style.display='none');}")
    pg.wait_for_timeout(200); el.screenshot(path=str(OUT/'m3.png')); print('no image+halo+fine', measure(str(OUT/'m3.png')))
    ctx.close(); br.close()
srv.shutdown()
