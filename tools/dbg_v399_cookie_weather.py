#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.99 점검 — (a) 데스크톱 우주 쿠키 서랍 열림 상태, (b) 날씨 예보 실패 시 대체 안내"""
import json
import sys
from playwright.sync_api import sync_playwright

BASE = (sys.argv[1] if len(sys.argv) > 1 else 'https://parallax-kr.vercel.app').rstrip('/')
UA_M = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
        '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')


def run(W):
    out = {}
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=['--no-sandbox'])
        ctx = br.new_context(viewport={'width': W, 'height': 844 if W < 600 else 800},
                             is_mobile=W < 600, has_touch=W < 600, locale='ko-KR',
                             timezone_id='Asia/Seoul',
                             user_agent=UA_M if W < 600 else None,
                             geolocation={'latitude': 37.5665, 'longitude': 126.9780},
                             permissions=['geolocation'])
        ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1'); localStorage.setItem('bw.deepExt','1'); } catch (e) {}")
        pg = ctx.new_page()
        errs = []
        pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        pg.goto(BASE + ('/mobile.html' if W < 600 else '/desktop.html'), wait_until='load')
        pg.wait_for_timeout(2600)
        pg.evaluate("""() => { const w = document.getElementById('bwWelcome'); if (w) w.remove();
          document.querySelectorAll('.bww-back').forEach(e => e.remove());
          const fv = document.getElementById('firstVisit'); if (fv) fv.hidden = true;
          const sp = document.getElementById('bwSplash'); if (sp) sp.remove(); }""")

        # --- (a) 쿠키 서랍
        pg.evaluate("() => { location.hash = '#today'; }")
        pg.wait_for_timeout(1200)
        out['btn'] = pg.evaluate("""() => { const b = document.querySelector('#cookieFloat .cookie-float-btn');
          if (!b) return null; const r = b.getBoundingClientRect();
          const cs = getComputedStyle(b);
          return { w: Math.round(r.width), h: Math.round(r.height), x: Math.round(r.x), y: Math.round(r.y),
                   display: cs.display, vis: cs.visibility, pe: cs.pointerEvents }; }""")
        pg.click('#cookieFloat .cookie-float-btn', force=True, timeout=8000)
        for ms in (200, 600, 1400):
            pg.wait_for_timeout(ms if ms == 200 else ms - 200)
            out['after%d' % ms] = pg.evaluate("""() => { const d = document.getElementById('cookieDrawer');
              if (!d) return null; const r = d.getBoundingClientRect(); const cs = getComputedStyle(d);
              return { hidden: d.hidden, cls: d.className, display: cs.display, opacity: cs.opacity,
                       h: Math.round(r.height), w: Math.round(r.width), top: Math.round(r.top),
                       txt: (d.innerText || '').replace(/\\s+/g, ' ').slice(0, 60) }; }""")
        pg.screenshot(path='/workspace/screenshots/sweep1203/dbg-cookie-%d.png' % W)

        # --- (b) 날씨 대체 안내: 부산
        pg.evaluate("() => { location.hash = '#today'; }")
        pg.wait_for_timeout(600)
        pg.select_option('#provinceSelect', label='부산광역시')
        pg.wait_for_timeout(2500)
        out['wx'] = pg.evaluate("""() => { const c = document.getElementById('cloudChart');
          const retry = document.getElementById('cloudRetry');
          const note = document.getElementById('cloudNote');
          return { html: c ? c.innerHTML.replace(/\\s+/g, ' ').slice(0, 400) : null,
                   text: c ? (c.innerText || '').replace(/\\s+/g, ' ').slice(0, 200) : null,
                   cells: c ? c.querySelectorAll('.cc-cols > *').length : -1,
                   empty: !!(c && c.querySelector('.cc-empty')),
                   retry: retry ? { hidden: retry.hidden, display: getComputedStyle(retry).display, txt: retry.innerText } : null,
                   note: note ? { hidden: note.hidden, display: getComputedStyle(note).display, txt: note.innerText.slice(0, 120) } : null }; }""")
        out['errs'] = errs[:10]
        br.close()
    print(json.dumps(out, ensure_ascii=False, indent=1))


run(int(sys.argv[2]) if len(sys.argv) > 2 else 390)
