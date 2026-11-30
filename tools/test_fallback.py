import pathlib, json
from playwright.sync_api import sync_playwright
URL = pathlib.Path('/workspace/astronomy-site/별밤지도.html').as_uri()
with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_page(viewport={'width':1280,'height':900})
    pg.route('**/skyview.gsfc.nasa.gov/**', lambda route: route.abort())
    pg.goto(URL); pg.wait_for_timeout(2500)
    pg.evaluate("""() => { const i=document.getElementById('c2q'); i.value='NGC4565'; i.dispatchEvent(new Event('input',{bubbles:true})); }""")
    pg.wait_for_timeout(700)
    pg.evaluate("""() => document.querySelector('#c2grid [data-c2="NGC4565"]').click()""")
    pg.wait_for_timeout(3000)
    print(json.dumps(pg.evaluate("""() => { const f=document.querySelector('#smPhoto .catphoto');
      const im=document.querySelector('#smPhoto img'); const fb=document.querySelector('#smPhoto .cp-fallback');
      return {state:f&&f.getAttribute('data-state'), imgDisplay: im?getComputedStyle(im).display:null,
              fbHidden: fb?fb.hidden:null, svg: !!(fb&&fb.querySelector('svg')),
              credit: document.querySelector('#smPhoto .cp-credit')?.textContent,
              title: document.querySelector('#smPhoto .cp-title')?.textContent}; }"""), ensure_ascii=False))
    pg.screenshot(path='/workspace/work/modal-fallback.png')
    b.close()
