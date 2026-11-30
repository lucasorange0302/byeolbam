import pathlib, json
from playwright.sync_api import sync_playwright
BASE = pathlib.Path('/workspace/astronomy-site/별밤지도.html').resolve().as_uri()
errs=[]
with sync_playwright() as p:
    b=p.chromium.launch()
    for frag in ['#constellations','#glossary','#spacearchive','#catalog','#sites']:
        pg=b.new_page(viewport={'width':1280,'height':900})
        pg.on('console', lambda m: errs.append(m.text) if m.type=='error' else None)
        pg.on('pageerror', lambda e: errs.append('pageerror: '+str(e)))
        pg.goto(BASE+frag); pg.wait_for_timeout(2200)
        st=pg.evaluate("""() => { const c=document.getElementById('panelConstellations'); const o=document.getElementById('panelObjects');
          return {constOpen: c && !c.hidden, objOpen: o && !o.hidden, scrollY: Math.round(window.scrollY),
                  hash: location.hash, active: [...document.querySelectorAll('.main-nav .nav-link')].filter(a=>a.classList.contains('is-active')).map(a=>a.textContent.trim())}; }""")
        print(frag, json.dumps(st, ensure_ascii=False))
        pg.close()
    b.close()
print('errors', errs)
