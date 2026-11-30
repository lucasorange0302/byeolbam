#!/usr/bin/env python3
"""별너울 기능 심층 점검 — 학습관 실험 10종 · 순환 다이얼 · 도감 검색/모달 · 자료관 필터.

결과는 tmp/audit/flows.json 에 남긴다.
"""
import asyncio, json, os
from playwright.async_api import async_playwright

BASE = os.environ.get('BASE_URL', 'http://127.0.0.1:8765/mobile.html')
OUT = os.path.join(os.path.dirname(__file__), '..', '..', 'tmp', 'audit')
os.makedirs(OUT, exist_ok=True)
R = {}


async def get_sims(pg, R):
    await pg.evaluate("() => window.__views.go('learn')")
    await pg.wait_for_timeout(400)
    per = []
    for i in range(5):
        await pg.evaluate("(i) => { const b = document.querySelectorAll('.learn-level')[i]; if (b) b.click(); }", i)
        await pg.wait_for_timeout(350)
        n = await pg.evaluate("() => document.querySelectorAll('.learn-unit').length")
        for k in range(n):
            await pg.evaluate("(k) => { const h = document.querySelectorAll('.learn-unit-head')[k]; if (h && h.getAttribute('aria-expanded') === 'false') h.click(); }", k)
            await pg.wait_for_timeout(400)
        info = await pg.evaluate("""() => {
          const lvl = (document.querySelector('.learn-level.is-active') || {}).innerText || '';
          const hosts = [...document.querySelectorAll('.learn-sim-host')];
          return {level: lvl.trim(), units: document.querySelectorAll('.learn-unit').length,
            sims: hosts.map(h => { const c = h.querySelector('canvas'); const r = h.getBoundingClientRect();
              return {canvas: !!c, w: c ? Math.round(r.width) : 0, h: c ? Math.round(r.height) : 0,
                      overflow: h.scrollWidth > h.clientWidth + 2,
                      title: (h.closest('.learn-unit').querySelector('.lu-title') || {}).innerText || '',
                      readout: h.querySelectorAll('.sim-read, .sim-row, .cs-row, dl > div').length}; })};
        }""")
        per.append(info)
        print('  level', info['level'], 'units', info['units'], 'sims', len(info['sims']), flush=True)
    allsims = [x for p_ in per for x in p_['sims']]
    R['sims'] = {'total': len(allsims), 'ok': [x for x in allsims if x['canvas'] and x['w'] > 100 and not x['overflow']],
                 'bad': [x for x in allsims if not x['canvas'] or x['w'] <= 100 or x['overflow']], 'perLevel': per}


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                                 locale='ko-KR', timezone_id='Asia/Seoul')
        await ctx.add_init_script("try{localStorage.setItem('bw.welcome.seen','1')}catch(e){}")
        pg = await ctx.new_page()
        errs = []
        pg.on('pageerror', lambda e: errs.append('pageerror:' + str(e)[:200]))
        pg.on('console', lambda m: errs.append('console:' + m.text[:200]) if m.type == 'error' else None)
        await pg.goto(BASE, wait_until='domcontentloaded')
        await pg.wait_for_timeout(700)

        # ---------- 1) 학습관 실험 10종
        await get_sims(pg, R)
        sims = R['sims']

        # 실험 하나를 실제로 조작 (달의 나이 다이얼 드래그)
        dial = await pg.evaluate("""() => {
          const h = document.querySelector('.learn-sim-host canvas'); if (!h) return null;
          const r = h.getBoundingClientRect(); return {x: r.left + r.width * 0.8, y: r.top + r.height * 0.5, w: r.width};
        }""")
        if dial:
            await pg.mouse.move(dial['x'], dial['y'])
            await pg.mouse.down()
            await pg.mouse.move(dial['x'] - dial['w'] * 0.15, dial['y'], steps=8)
            await pg.mouse.up()
            await pg.wait_for_timeout(250)

        # ---------- 2) 라이브 하늘 시간 다이얼 (24시간, 자정 넘김)
        await pg.evaluate("() => window.__views.go('live')")
        await pg.wait_for_timeout(700)
        R['live'] = {}
        opened = await pg.evaluate("""() => { const b = document.querySelector('#liveTimeBtn'); if (b) { b.click(); return 'liveTimeBtn'; } return null; }""")
        await pg.wait_for_timeout(400)
        R['live']['ltcOpen'] = opened
        if opened:
            before = await pg.evaluate("() => (document.querySelector('#ltcNow') || {}).innerText || ''")
            # 프리셋 '자정' 클릭
            clicked = await pg.evaluate("""() => { const b = document.querySelector('#ltcPresets [data-ltc="0"]'); if (b) { b.click(); return true; } return false; }""")
            await pg.wait_for_timeout(350)
            after = await pg.evaluate("() => (document.querySelector('#ltcNow') || {}).innerText || ''")
            dateTxt = await pg.evaluate("() => { const d = document.querySelector('#ltcDate'); return d ? d.value : null; }")
            R['live'].update({'presetMidnight': clicked, 'nowBefore': before, 'nowAfter': after, 'date': dateTxt})
            await pg.keyboard.press('Escape')

        # ---------- 3) 도감 검색 · 필터 · 상세 모달
        await pg.evaluate("() => window.__views.go('catalog')")
        await pg.wait_for_timeout(900)
        cat = {}
        for q in ['M31', '안드로메다', 'NGC 7000', 'IC 434', 'HIP 32349', '베가', 'zzzz']:
            await pg.fill('#searchInput', q)
            await pg.wait_for_timeout(450)
            cat[q] = await pg.evaluate("""() => {
              const items = [...document.querySelectorAll('#catalogGrid .obj-card')];
              const cnt = (document.querySelector('#catalogCount') || {}).innerText || '';
              return {n: items.length, count: cnt.slice(0, 40), first: items[0] ? items[0].innerText.slice(0, 40) : null};
            }""")
        # 첫 결과 클릭 → 상세 모달
        await pg.fill('#searchInput', 'M42')
        await pg.wait_for_timeout(500)
        modal = await pg.evaluate("""() => {
          const it = document.querySelector('#catalogGrid .obj-card');
          if (!it) return {found: false};
          const b = it.querySelector('button') || it; b.click();
          return {found: true};
        }""")
        await pg.wait_for_timeout(1500)
        modalState = await pg.evaluate("""() => {
          const m = document.querySelector('#catalogModal, .cat-modal, #spaceModal');
          if (!m) return {open: false};
          return {open: !m.hidden, title: (m.querySelector('h3, h2') || {}).innerText || '',
                  photos: m.querySelectorAll('img').length, tabs: m.querySelectorAll('[role=tab], .chip').length};
        }""")
        cat['m42'] = modalState
        await pg.keyboard.press('Escape')

        # ---------- 4) 자료관 필터별 사진 로드
        await pg.evaluate("() => window.__views.go('spacearchive')")
        await pg.wait_for_timeout(900)
        arch = await pg.evaluate("""() => ({cards: document.querySelectorAll('.ar-card, .archive-card, #archiveGrid > *').length,
          chips: [...document.querySelectorAll('#saChips .chip')].map(c => c.innerText.trim())})""")
        for chip in arch['chips'][1:5]:
            await pg.evaluate("""(txt) => { const c = [...document.querySelectorAll('#saChips .chip')].find(x => x.innerText.trim().startsWith(txt.split(' ')[0])); if (c) c.click(); }""", chip)
            await pg.wait_for_timeout(500)
        await pg.wait_for_timeout(1500)
        broken = await pg.evaluate("""() => [...document.querySelectorAll('#spacearchive img')]
            .filter(i => i.complete && i.naturalWidth === 0).map(i => i.src.slice(-50))""")
        arch['broken'] = broken[:10]
        arch['imgLoaded'] = await pg.evaluate("() => [...document.querySelectorAll('#spacearchive img')].filter(i => i.naturalWidth > 0).length")

        # ---------- 5) 오프라인 폴백
        ctx2 = await b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
        pg2 = await ctx2.new_page()
        off_errs = []
        pg2.on('pageerror', lambda e: off_errs.append(str(e)[:150]))
        await pg2.add_init_script("try{localStorage.setItem('bw.welcome.seen','1')}catch(e){}")
        await pg2.goto(BASE, wait_until='domcontentloaded')
        await pg2.wait_for_timeout(1200)
        await ctx2.set_offline(True)
        await pg2.reload(wait_until='domcontentloaded')
        await pg2.wait_for_timeout(1500)
        off = await pg2.evaluate("""() => ({alive: !!(window.__views && window.__views.current()), view: window.__views && window.__views.current(),
            hasNav: !!document.querySelector('#today'), text: (document.body.innerText || '').slice(0, 60)})""")
        R['offline'] = {'state': off, 'errors': off_errs[:5]}

        R['catalog'] = cat
        R['archive'] = arch
        R['errors'] = errs[:10]
        json.dump(R, open(os.path.join(OUT, 'flows.json'), 'w'), ensure_ascii=False, indent=1)
        print(json.dumps(R, ensure_ascii=False, indent=1)[:4000])
        await b.close()

asyncio.run(main())
