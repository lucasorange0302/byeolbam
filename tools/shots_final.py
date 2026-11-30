import pathlib, json
from playwright.sync_api import sync_playwright
URL = pathlib.Path('/workspace/astronomy-site/별밤지도.html').as_uri()
OUT = pathlib.Path('/workspace/work')
errors=[]
with sync_playwright() as p:
    b=p.chromium.launch()
    pg=b.new_page(viewport={'width':1280,'height':950})
    pg.on('console', lambda m: errors.append(m.text) if m.type=='error' else None)
    pg.on('pageerror', lambda e: errors.append('pageerror: '+str(e)))
    pg.goto(URL); pg.wait_for_timeout(3200)
    pg.screenshot(path=str(OUT/'top-desktop.png'), clip={'x':0,'y':0,'width':1280,'height':560})
    # 도감 섹션
    pg.evaluate("document.getElementById('catalog').scrollIntoView()")
    pg.wait_for_timeout(900)
    pg.screenshot(path=str(OUT/'catalog-desktop.png'), clip={'x':0,'y':0,'width':1280,'height':760})
    # 별자리 탭
    pg.evaluate("document.getElementById('tabConst').click()")
    pg.wait_for_timeout(600)
    pg.screenshot(path=str(OUT/'catalog-const.png'), clip={'x':0,'y':0,'width':1280,'height':760})
    # 더보기 → 용어사전 이동
    pg.evaluate("document.getElementById('tabObjects').click()")
    pg.click('#btnMore'); pg.wait_for_timeout(300)
    pg.screenshot(path=str(OUT/'menu-desktop.png'), clip={'x':700,'y':0,'width':580,'height':700})
    pg.click('#moreMenu a[href="#glossary"]')
    pg.wait_for_timeout(1500)
    pos = pg.evaluate("""() => { const g=document.getElementById('glossaryPanel').getBoundingClientRect(); const h=document.querySelector('.site-header').getBoundingClientRect();
        return {glossTop: Math.round(g.top), headerBottom: Math.round(h.bottom), hash: location.hash, menuHidden: document.getElementById('moreMenu').hidden}; }""")
    print('GLOSSARY:', json.dumps(pos, ensure_ascii=False))
    # 상단 내비 4개 활성 상태 확인
    pg.evaluate("document.getElementById('catalog').scrollIntoView()"); pg.wait_for_timeout(900)
    print('ACTIVE:', pg.evaluate("""() => [...document.querySelectorAll('.main-nav .nav-link')].map(a=>a.textContent.trim()+':'+a.classList.contains('is-active'))"""))
    b.close()
print('errors', errors)
