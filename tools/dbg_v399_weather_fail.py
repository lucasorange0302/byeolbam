#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""날씨 예보 실패·지연 시 대체 안내 확인 (요청 차단/지연으로 강제 재현)"""
import json
import sys
from playwright.sync_api import sync_playwright

BASE = (sys.argv[1] if len(sys.argv) > 1 else 'https://parallax-kr.vercel.app').rstrip('/')
UA_M = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
        '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
MODE = sys.argv[2] if len(sys.argv) > 2 else 'abort'   # abort | hang

with sync_playwright() as pw:
    br = pw.chromium.launch(args=['--no-sandbox'])
    ctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                         locale='ko-KR', timezone_id='Asia/Seoul', user_agent=UA_M,
                         geolocation={'latitude': 37.5665, 'longitude': 126.9780}, permissions=['geolocation'])
    ctx.add_init_script("try { localStorage.removeItem('skywx'); for (const k of Object.keys(localStorage)) if (k.indexOf('skywx.')===0) localStorage.removeItem(k); localStorage.setItem('bw.welcome.seen','1'); } catch (e) {}")
    pg = ctx.new_page()
    errs = []
    pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
    if MODE == 'abort':
        pg.route('**api.open-meteo.com/**', lambda route: route.abort())
    else:
        pg.route('**api.open-meteo.com/**', lambda route: None)   # 응답 없이 매달기
    pg.goto(BASE + '/mobile.html', wait_until='load')
    pg.wait_for_timeout(2500)
    pg.evaluate("() => { const w = document.getElementById('bwWelcome'); if (w) w.remove(); const sp = document.getElementById('bwSplash'); if (sp) sp.remove(); }")
    pg.evaluate("() => { location.hash = '#today'; }")
    pg.wait_for_timeout(1000)
    pg.select_option('#provinceSelect', label='부산광역시')

    def snap(label):
        d = pg.evaluate("""() => { const c = document.getElementById('cloudChart');
          const retry = document.getElementById('cloudRetry');
          const note = document.getElementById('cloudNote');
          const sum = document.getElementById('summaryCloud') || document.querySelector('.sum-cloud');
          return { cells: c ? c.querySelectorAll('.cc-cols > *').length : -1,
                   skel: !!(c && c.querySelector('.cc-skel')),
                   empty: !!(c && c.querySelector('.cc-empty')),
                   txt: c ? (c.innerText || '').replace(/\\s+/g, ' ').slice(0, 160) : null,
                   retry: retry ? { hidden: retry.hidden, txt: retry.innerText.trim() } : null,
                   note: note ? note.innerText.replace(/\\s+/g, ' ').trim().slice(0, 100) : null,
                   sum: sum ? sum.innerText.replace(/\\s+/g, ' ').trim().slice(0, 60) : null }; }""")
        print('  %-14s %s' % (label, json.dumps(d, ensure_ascii=False)))
        return d

    for t in (1500, 3000, 6000, 13000):
        pg.wait_for_timeout(t if t == 1500 else t - prev if 'prev' in dir() else t)
        prev = t
        snap('%dms' % t)
    print('  errs', json.dumps(errs[:5], ensure_ascii=False))
    pg.screenshot(path='/workspace/screenshots/sweep1203/wx-%s.png' % MODE)
    br.close()
