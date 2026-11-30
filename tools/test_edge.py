import pathlib, json, time
from playwright.sync_api import sync_playwright
URL = pathlib.Path('/workspace/astronomy-site/별밤지도.html').as_uri()
OUT = pathlib.Path('/workspace/work')
errors=[]
with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_page(viewport={'width':1280,'height':900})
    pg.on('console', lambda m: errors.append(m.text) if m.type=='error' else None)
    pg.on('pageerror', lambda e: errors.append('pageerror: '+str(e)))
    pg.goto(URL); pg.wait_for_timeout(2500)

    # 1) 큐레이션 없는 일반 은하 — SkyView 실시간
    pg.evaluate("""() => { const i=document.getElementById('c2q'); i.value='NGC891'; i.dispatchEvent(new Event('input',{bubbles:true})); }""")
    pg.wait_for_timeout(600)
    pg.evaluate("""() => { const c=document.querySelector('#c2grid .c2-card'); if(c) c.click(); }""")
    t0=time.time()
    ok=False
    for _ in range(30):
        pg.wait_for_timeout(1000)
        st=pg.evaluate("""() => { const f=document.querySelector('#smPhoto .catphoto'); const img=document.querySelector('#smPhoto img'); return {s:f&&f.getAttribute('data-state'), w:img?img.naturalWidth:0, src:img?img.getAttribute('src'):null}; }""")
        if st['s'] in ('ready','fallback'):
            ok=True; break
    print('NGC891:', json.dumps(st, ensure_ascii=False), 'after', round(time.time()-t0,1),'s')
    pg.screenshot(path=str(OUT/'modal-ngc891.png'))
    pg.evaluate("document.querySelector('#spaceModal .sm-close').click()")

    # 2) 예보 범위 밖 날짜
    pg.evaluate("window.OneulBam.setViewDate('2027-02-01','22:00')")
    pg.wait_for_timeout(4000)
    far = pg.evaluate("""() => ({pill: document.getElementById('cloudPill').textContent,
        chart: document.getElementById('cloudChart').textContent.slice(0,120),
        basis: document.getElementById('heroScoreBasis').textContent,
        score: document.getElementById('heroScoreNum').textContent,
        cloud: document.getElementById('heroCloud').textContent})""")
    print('FAR DATE:', json.dumps(far, ensure_ascii=False))
    pg.locator('#cloudPanel').screenshot(path=str(OUT/'cloud-far.png'))

    # 3) 관측지 변경 → 예보 다시
    pg.evaluate("window.OneulBam.setViewDate('%s','22:00')" % time.strftime('%Y-%m-%d'))
    pg.wait_for_timeout(1500)
    pg.evaluate("""() => { const s=document.getElementById('siteSelect'); s.value='busan'; s.dispatchEvent(new Event('change',{bubbles:true})); }""")
    pg.wait_for_timeout(4000)
    site = pg.evaluate("""() => ({place: document.getElementById('summaryPlace').textContent,
        pill: document.getElementById('cloudPill').textContent, note: document.getElementById('cloudNote').textContent})""")
    print('SITE:', json.dumps(site, ensure_ascii=False))

    # 4) 새 구름 패널 스크린샷 (데스크톱/모바일/레드)
    pg.evaluate("""() => { const s=document.getElementById('siteSelect'); s.value='osan'; s.dispatchEvent(new Event('change',{bubbles:true})); }""")
    pg.wait_for_timeout(3500)
    pg.locator('#cloudPanel').screenshot(path=str(OUT/'cloud-fixed.png'))
    pg.set_viewport_size({'width':390,'height':844}); pg.wait_for_timeout(500)
    pg.locator('#cloudPanel').screenshot(path=str(OUT/'cloud-fixed-mobile.png'))
    pg.click('#btnRed'); pg.wait_for_timeout(500)
    pg.locator('#cloudPanel').screenshot(path=str(OUT/'cloud-red.png'))
    b.close()
print('errors', errors[:10], len(errors))
