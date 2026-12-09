#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""라이브 하늘 — 밤 시각·시야 180°·이름(별·성운·성단) 확인"""
import json
import sys
from playwright.sync_api import sync_playwright

BASE = (sys.argv[1] if len(sys.argv) > 1 else 'https://parallax-kr.vercel.app').rstrip('/')
UA_M = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
        '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
OUT = '/workspace/screenshots/sweep1203'

with sync_playwright() as pw:
    br = pw.chromium.launch(args=['--no-sandbox'])
    ctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                         locale='ko-KR', timezone_id='Asia/Seoul', user_agent=UA_M,
                         geolocation={'latitude': 37.5665, 'longitude': 126.9780}, permissions=['geolocation'])
    ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1'); localStorage.setItem('bw.deepExt','1'); } catch (e) {}")
    pg = ctx.new_page()
    errs = []
    pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.goto(BASE + '/mobile.html', wait_until='load')
    pg.wait_for_timeout(2500)
    pg.evaluate("() => { const w = document.getElementById('bwWelcome'); if (w) w.remove(); const sp = document.getElementById('bwSplash'); if (sp) sp.remove(); }")
    pg.evaluate("() => { location.hash = '#live'; }")
    pg.wait_for_timeout(1800)

    # 밤 시각으로 — 🕒 카드
    pg.click('#liveTimeBtn')
    pg.wait_for_timeout(700)
    card = pg.evaluate("() => { const c = document.getElementById('liveTimeCard'); return c ? { hidden: c.hidden, disp: getComputedStyle(c).display } : null; }")
    print('time card', json.dumps(card, ensure_ascii=False))
    pg.click('#ltcPresets [data-ltc="22"]')
    pg.wait_for_timeout(1200)
    # 적용 버튼 찾기
    btns = pg.evaluate("""() => [...document.querySelectorAll('#liveTimeCard button')].map(b => (b.id || '') + '|' + b.innerText.trim().slice(0, 14))""")
    print('card buttons', btns)
    pg.wait_for_timeout(600)
    st1 = pg.evaluate("() => window.LiveSky ? window.LiveSky.state() : null")
    print('state after time', json.dumps({k: st1[k] for k in ('az', 'alt', 'fov')} if st1 else None, ensure_ascii=False))
    pg.keyboard.press('Escape')
    pg.wait_for_timeout(400)

    # 시야 최대까지 축소
    pg.evaluate("""() => { const r = document.getElementById('liveFov'); if (r) { r.value = '0'; r.dispatchEvent(new Event('input', {bubbles:true})); r.dispatchEvent(new Event('change', {bubbles:true})); } }""")
    pg.wait_for_timeout(1200)
    fov = pg.evaluate("() => window.LiveSky ? window.LiveSky.state().fov : null")
    print('fov after zoom-out', fov)
    pg.screenshot(path=OUT + '/live-night-wide.png')

    hits = pg.evaluate("""() => { const h = window.LiveSky ? window.LiveSky.hits() : [];
      const named = h.filter(x => x.name);
      return { total: h.length, named: named.length, sample: named.slice(0, 14).map(x => x.kind + ':' + x.name) }; }""")
    print('hits', json.dumps(hits, ensure_ascii=False))
    print('errs', json.dumps(errs[:5], ensure_ascii=False))
    br.close()
