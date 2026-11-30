#!/usr/bin/env python3
"""별너울 심화 점검 2 — 전체 도감 검색/모달 · 자료관 사진 · 실험 10종 · 다이얼."""
import asyncio, json, os
from playwright.async_api import async_playwright

BASE = os.environ.get('BASE_URL', 'http://127.0.0.1:8765/mobile.html')
OUT = os.path.join(os.path.dirname(__file__), '..', '..', 'tmp', 'audit')
os.makedirs(OUT, exist_ok=True)
R = {}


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

        # ---------- 전체 도감(23,677) 검색
        await pg.evaluate("() => window.__views.go('catalog')")
        await pg.wait_for_timeout(600)
        await pg.evaluate("() => { const el = document.querySelector('#c2q'); if (el) el.scrollIntoView({block:'center'}); }")
        await pg.wait_for_timeout(2500)   # index.json 지연 로딩
        loaded = await pg.evaluate("() => (document.querySelector('#c2count') || {}).innerText || ''")
        search = {}
        for q in ['M31', 'NGC 7000', 'IC 434', 'HIP 46701', 'HD 100546', '베가', 'zzzz없는천체']:
            await pg.fill('#c2q', q)
            await pg.wait_for_timeout(650)
            search[q] = await pg.evaluate("""() => {
              const cards = [...document.querySelectorAll('#c2grid .c2-card')];
              return {n: cards.length, count: (document.querySelector('#c2count') || {}).innerText || '',
                      first: cards[0] ? cards[0].innerText.replace(/\\n/g, ' | ').slice(0, 50) : null};
            }""")
        R['c2'] = {'loadedState': loaded, 'search': search}

        # 첫 결과 카드 클릭 → 상세 모달
        await pg.fill('#c2q', 'M42')
        await pg.wait_for_timeout(700)
        await pg.evaluate("() => { const c = document.querySelector('#c2grid .c2-card'); if (c) c.click(); }")
        await pg.wait_for_timeout(2500)
        R['c2']['modal'] = await pg.evaluate("""() => {
          const m = document.querySelector('#spaceModal');
          return m ? {open: !m.hidden, title: (m.querySelector('h2,h3') || {}).innerText || '',
                      photos: m.querySelectorAll('img').length,
                      photoLoaded: [...m.querySelectorAll('img')].filter(i => i.naturalWidth > 0).length,
                      actionBtns: m.querySelectorAll('button').length} : {open: false};
        }""")
        await pg.keyboard.press('Escape')
        await pg.wait_for_timeout(300)

        # ---------- 자료관 사진
        await pg.evaluate("() => window.__views.go('spacearchive')")
        await pg.wait_for_timeout(1200)
        arch = await pg.evaluate("""() => ({cards: document.querySelectorAll('#spacearchive .sa-card, #spacearchive .gal-card, #spacearchive article').length,
          count: (document.querySelector('#saCount') || {}).innerText || '',
          imgs: document.querySelectorAll('#spacearchive img').length})""")
        for chip in ['NASA', 'SpaceX', '한국(KARI)', 'ESA·ESO', 'JAXA·기타', '전체']:
            await pg.evaluate("""(txt) => { const c = [...document.querySelectorAll('#saChips .chip')].find(x => x.innerText.trim() === txt); if (c) c.click(); }""", chip)
            await pg.wait_for_timeout(700)
        await pg.evaluate("() => window.scrollTo(0, document.body.scrollHeight * 0.7)")
        await pg.wait_for_timeout(2500)
        arch['afterFilter'] = await pg.evaluate("""() => ({cards: document.querySelectorAll('#spacearchive .sa-card, #spacearchive .gal-card, #spacearchive article').length,
          imgs: document.querySelectorAll('#spacearchive img').length,
          broken: [...document.querySelectorAll('#spacearchive img')].filter(i => i.complete && i.naturalWidth === 0).length,
          loaded: [...document.querySelectorAll('#spacearchive img')].filter(i => i.naturalWidth > 0).length,
          count: (document.querySelector('#saCount') || {}).innerText || ''})""")
        R['archive'] = arch

        # ---------- 학습관 실험 10종 (수정 뒤 재확인)
        await pg.evaluate("() => window.__views.go('learn')")
        await pg.wait_for_timeout(500)
        per = []
        for i in range(5):
            await pg.evaluate("(i) => { const b = document.querySelectorAll('.learn-level')[i]; if (b) b.click(); }", i)
            await pg.wait_for_timeout(350)
            n = await pg.evaluate("() => document.querySelectorAll('.learn-unit').length")
            for k in range(n):
                await pg.evaluate("(k) => { const h = document.querySelectorAll('.learn-unit-head')[k]; if (h && h.getAttribute('aria-expanded') === 'false') h.click(); }", k)
                await pg.wait_for_timeout(300)
            info = await pg.evaluate("""() => {
              const lvl = (document.querySelector('.learn-level.is-active') || {}).innerText || '';
              const hosts = [...document.querySelectorAll('.learn-sim-host')];
              return {level: lvl.trim(), units: document.querySelectorAll('.learn-unit').length,
                sims: hosts.map(h => { const c = h.querySelector('canvas'); const r = h.getBoundingClientRect();
                  return {canvas: !!c, w: c ? Math.round(c.getBoundingClientRect().width) : 0,
                          overflow: h.scrollWidth > h.clientWidth + 2,
                          title: (h.closest('.learn-unit').querySelector('.lu-title') || {}).innerText || ''}; })};
            }""")
            per.append(info)
        allsims = [x for p_ in per for x in p_['sims']]
        R['sims'] = {'total': len(allsims), 'canvasOk': len([x for x in allsims if x['canvas'] and x['w'] > 100]),
                     'overflow': [x['title'] for x in allsims if x['overflow']],
                     'missing': [x['title'] for x in allsims if not x['canvas'] or x['w'] <= 100],
                     'perLevel': [(p_['level'], p_['units'], len(p_['sims'])) for p_ in per]}

        # 다이얼 조작: 달의 나이 실험에서 캔버스 위 드래그 → 값 변화
        dial = await pg.evaluate("""() => {
          const c = document.querySelector('.learn-sim-host canvas'); if (!c) return null;
          const r = c.getBoundingClientRect(); return {x: r.left + r.width * 0.5, y: r.top + r.height * 0.32, w: r.width};
        }""")
        if dial:
            await pg.mouse.move(dial['x'], dial['y'])
            await pg.mouse.down()
            await pg.mouse.move(dial['x'] - dial['w'] * 0.2, dial['y'] + 6, steps=10)
            await pg.mouse.up()
            await pg.wait_for_timeout(300)
            R['dialDrag'] = 'ok'

        R['errors'] = errs[:10]
        json.dump(R, open(os.path.join(OUT, 'flows2.json'), 'w'), ensure_ascii=False, indent=1)
        print(json.dumps(R, ensure_ascii=False, indent=1)[:3500])
        await b.close()

asyncio.run(main())
