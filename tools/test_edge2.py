import pathlib, json, time
from playwright.sync_api import sync_playwright
URL = pathlib.Path('/workspace/astronomy-site/별밤지도.html').as_uri()
OUT = pathlib.Path('/workspace/work')
errors=[]
with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_page(viewport={'width':1280,'height':900})
    pg.on('console', lambda m: errors.append(m.text) if m.type=='error' else None)
    pg.on('pageerror', lambda e: errors.append('pageerror: '+str(e)))
    pg.goto(URL); pg.wait_for_timeout(2600)
    pg.locator('#cloudPanel').screenshot(path=str(OUT/'cloud-fixed.png'))

    # 관측지 변경
    pg.evaluate("""() => { const s=document.getElementById('siteSelect'); s.value='loc:busan'; s.dispatchEvent(new Event('change',{bubbles:true})); }""")
    pg.wait_for_timeout(4000)
    print('SITE:', json.dumps(pg.evaluate("""() => ({place: document.getElementById('summaryPlace').textContent,
        pill: document.getElementById('cloudPill').textContent, basis: document.getElementById('heroScoreBasis').textContent,
        score: document.getElementById('heroScoreNum').textContent})"""), ensure_ascii=False))

    # 예보 범위 밖
    pg.evaluate("window.OneulBam.setViewDate('2027-02-01','22:00')")
    pg.wait_for_timeout(2500)
    print('FAR:', json.dumps(pg.evaluate("""() => ({pill: document.getElementById('cloudPill').textContent,
        chart: document.getElementById('cloudChart').textContent.slice(0,60), basis: document.getElementById('heroScoreBasis').textContent})"""), ensure_ascii=False))
    pg.locator('#cloudPanel').screenshot(path=str(OUT/'cloud-far.png'))

    # 오늘로 복귀 + 모바일/레드
    pg.evaluate("window.OneulBam.setViewDate('%s','22:00')" % time.strftime('%Y-%m-%d'))
    pg.wait_for_timeout(3000)
    pg.set_viewport_size({'width':390,'height':844}); pg.wait_for_timeout(600)
    pg.locator('#cloudPanel').screenshot(path=str(OUT/'cloud-fixed-mobile.png'))
    pg.click('#btnRed'); pg.wait_for_timeout(600)
    pg.locator('#cloudPanel').screenshot(path=str(OUT/'cloud-red.png'))
    b.close()
print('errors:', errors)
