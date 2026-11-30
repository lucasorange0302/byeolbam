import json
from playwright.sync_api import sync_playwright
URL='https://lucasorange0302.github.io/astronomy--pickle/'
errs=[]
with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_page(viewport={'width':1280,'height':900})
    pg.on('console', lambda m: errs.append(m.text) if m.type=='error' else None)
    pg.on('pageerror', lambda e: errs.append('pageerror: '+str(e)))
    pg.goto(URL, wait_until='load'); pg.wait_for_timeout(5000)
    print('HOME:', json.dumps(pg.evaluate("""() => ({pill: document.getElementById('cloudPill').textContent,
       basis: document.getElementById('heroScoreBasis').textContent, cols: document.querySelectorAll('#cloudChart .cc-col').length})"""), ensure_ascii=False))

    # 갤러리 라이트박스가 도감 사진 이후에도 정상인지
    gal = pg.evaluate("""() => { const el=document.querySelector('#saGrid [data-gal]'); if(!el) return false; el.click(); return true; }""")
    pg.wait_for_timeout(1500)
    print('GALLERY:', gal, json.dumps(pg.evaluate("""() => { const i=document.getElementById('smImg'); const ph=document.getElementById('smPhoto');
       return {imgHidden: i.hidden, w: i.naturalWidth, photoEmpty: ph ? ph.innerHTML.length===0 : null,
               title: document.getElementById('smTitle').textContent}; }"""), ensure_ascii=False))
    pg.evaluate("document.querySelector('#spaceModal .sm-close').click()")

    # 도감 5종
    for code in ['M42','M31','Jupiter','NGC7000','Vega']:
        pg.evaluate("""(c) => { const i=document.getElementById('c2q'); i.value=c; i.dispatchEvent(new Event('input',{bubbles:true})); }""", code)
        pg.wait_for_timeout(600)
        pg.evaluate("""(c) => { const e=document.querySelector('#c2grid [data-c2="'+c+'"]'); if(e) e.click(); }""", code)
        pg.wait_for_timeout(2600)
        print(code, json.dumps(pg.evaluate("""() => { const f=document.querySelector('#smPhoto .catphoto'); const i=document.querySelector('#smPhoto img');
           return {state:f&&f.getAttribute('data-state'), w:i?i.naturalWidth:0}; }"""), ensure_ascii=False))
        pg.evaluate("document.querySelector('#spaceModal .sm-close').click()")
        pg.wait_for_timeout(200)

    # 모바일 + 레드
    pg.set_viewport_size({'width':390,'height':844}); pg.wait_for_timeout(800)
    pg.click('#btnMore'); pg.wait_for_timeout(400)
    mm = pg.evaluate("""() => { const m=document.getElementById('moreMenu').getBoundingClientRect();
       return {w: Math.round(m.width), h: Math.round(m.height), overflow: document.documentElement.scrollWidth > window.innerWidth}; }""")
    print('MOBILE MENU:', json.dumps(mm, ensure_ascii=False))
    pg.screenshot(path='/workspace/work/live-mobile-menu.png')
    pg.click('#btnMore'); pg.wait_for_timeout(300)
    pg.click('#btnRed'); pg.wait_for_timeout(600)
    pg.screenshot(path='/workspace/work/live-mobile-red.png')
    b.close()
print('errors', errs, len(errs))
