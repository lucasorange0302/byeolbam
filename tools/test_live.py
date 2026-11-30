import json, time
from playwright.sync_api import sync_playwright
URL='https://lucasorange0302.github.io/astronomy--pickle/'
errs=[]
with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_page(viewport={'width':1280,'height':900})
    pg.on('console', lambda m: errs.append(m.text) if m.type=='error' else None)
    pg.on('pageerror', lambda e: errs.append('pageerror: '+str(e)))
    pg.goto(URL, wait_until='load'); pg.wait_for_timeout(5000)
    print(json.dumps(pg.evaluate("""() => ({title: document.title,
      nav: [...document.querySelectorAll('.main-nav .nav-link')].map(a=>a.textContent.trim()),
      tabs: document.querySelectorAll('.cat-tab').length,
      pill: document.getElementById('cloudPill').textContent,
      cols: document.querySelectorAll('#cloudChart .cc-col').length,
      score: document.getElementById('heroScoreNum').textContent,
      basis: document.getElementById('heroScoreBasis').textContent,
      c2: document.querySelectorAll('#c2grid .c2-card').length})"""), ensure_ascii=False))
    # 라이브 사진 확인
    pg.evaluate("window.OneulBam.openObject('m42')"); pg.wait_for_timeout(2500)
    print('m42:', json.dumps(pg.evaluate("""() => { const i=document.querySelector('#modalBody .catphoto img');
      return {w:i?i.naturalWidth:0, src:i?i.currentSrc.slice(-40):null, t:document.querySelector('#modalBody .cp-title')?.textContent}; }"""), ensure_ascii=False))
    pg.evaluate("document.getElementById('modalClose').click()")
    pg.evaluate("""() => { const i=document.getElementById('c2q'); i.value='M51'; i.dispatchEvent(new Event('input',{bubbles:true})); }""")
    pg.wait_for_timeout(700)
    pg.evaluate("""() => document.querySelector('#c2grid [data-c2="M51"]').click()""")
    pg.wait_for_timeout(2500)
    print('M51:', json.dumps(pg.evaluate("""() => { const i=document.querySelector('#smPhoto img');
      return {s:document.querySelector('#smPhoto .catphoto')?.getAttribute('data-state'), w:i?i.naturalWidth:0, t:document.querySelector('#smPhoto .cp-title')?.textContent}; }"""), ensure_ascii=False))
    pg.screenshot(path='/workspace/work/live-modal.png')
    b.close()
print('errors', errs[:10], len(errs))
