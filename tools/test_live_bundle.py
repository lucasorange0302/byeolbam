import json, urllib.parse
from playwright.sync_api import sync_playwright
URL='https://lucasorange0302.github.io/astronomy--pickle/'+urllib.parse.quote('별밤지도.html')
errs=[]
with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_page(viewport={'width':1280,'height':900})
    pg.on('console', lambda m: errs.append(m.text) if m.type=='error' else None)
    pg.on('pageerror', lambda e: errs.append('pageerror: '+str(e)))
    pg.goto(URL, wait_until='load'); pg.wait_for_timeout(5000)
    print(json.dumps(pg.evaluate("""() => ({nav: document.querySelectorAll('.main-nav .nav-link').length,
      pill: document.getElementById('cloudPill').textContent, cols: document.querySelectorAll('#cloudChart .cc-col').length,
      score: document.getElementById('heroScoreNum').textContent})"""), ensure_ascii=False))
    pg.evaluate("window.OneulBam.openObject('jupiter')"); pg.wait_for_timeout(2200)
    print('jupiter:', json.dumps(pg.evaluate("""() => { const i=document.querySelector('#modalBody .catphoto img'); return {w:i?i.naturalWidth:0, t:document.querySelector('#modalBody .cp-title')?.textContent}; }"""), ensure_ascii=False))
    b.close()
print('errors', errs, len(errs))
