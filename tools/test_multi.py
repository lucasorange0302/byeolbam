import pathlib, json
from playwright.sync_api import sync_playwright
URL = pathlib.Path('/workspace/deploy/astronomy--pickle/index.html').as_uri()
errs=[]
with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_page(viewport={'width':1280,'height':900})
    pg.on('console', lambda m: errs.append(m.text) if m.type=='error' else None)
    pg.on('pageerror', lambda e: errs.append('pageerror: '+str(e)))
    pg.goto(URL); pg.wait_for_timeout(3000)
    print(json.dumps(pg.evaluate("""() => ({nav: document.querySelectorAll('.main-nav .nav-link').length,
      tabs: document.querySelectorAll('.cat-tab').length, pill: document.getElementById('cloudPill').textContent,
      cards: document.querySelectorAll('#catalogGrid .obj-card').length,
      c2: document.querySelectorAll('#c2grid .c2-card').length})"""), ensure_ascii=False))
    pg.evaluate("window.OneulBam.openObject('saturn')"); pg.wait_for_timeout(2500)
    print('saturn photo:', json.dumps(pg.evaluate("""() => { const i=document.querySelector('#modalBody .catphoto img'); const f=document.querySelector('#modalBody .catphoto');
      return {s:f&&f.getAttribute('data-state'), w:i?i.naturalWidth:0, t:document.querySelector('#modalBody .cp-title')?.textContent}; }"""), ensure_ascii=False))
    b.close()
print('errors', errs)
