#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.87 전 화면 훑기 — 390/1280 에서 화면마다 콘솔 오류·가로 넘침 0 확인 + 스크린샷."""
import sys, pathlib, json
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright

VIEWS = ['live', 'today', 'skymap', 'catalog', 'spacearchive', 'mysky', 'board', 'mypage',
         'calendar', 'sites', 'lab', 'guide', 'science', 'learn', 'records', 'news', 'plan']
OUT = pathlib.Path('/workspace/screenshots/v388')
OUT.mkdir(parents=True, exist_ok=True)

srv, base = T.local_server()
bad = []
with sync_playwright() as pw:
    br = pw.chromium.launch(args=['--no-sandbox'])
    for w, h, mobile in ((390, 844, True), (1280, 800, False)):
        ctx = br.new_context(viewport={'width': w, 'height': h}, is_mobile=mobile, has_touch=mobile,
                             locale='ko-KR', timezone_id='Asia/Seoul', user_agent=T.UA if mobile else None,
                             service_workers='block')
        ctx.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');localStorage.setItem('bw.deepExt','0');}catch(e){}")
        ctx.route('**plwiefzmfqsfsriohzpd.supabase.co/**', lambda r: r.fulfill(status=200, content_type='application/json', body='[]', headers={'content-range': '*/0'}))
        ctx.route('**api.open-meteo.com**', lambda r: r.fulfill(status=200, content_type='application/json', body='{"hourly":{"time":[],"cloud_cover":[],"precipitation":[]}}'))
        pg = ctx.new_page()
        errs = []
        pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)[:160]))
        pg.on('console', lambda m: errs.append('console: ' + m.text[:160]) if m.type == 'error' and 'Failed to load resource' not in m.text and 'net::ERR' not in m.text else None)
        pg.goto(base + ('/mobile.html' if mobile else '/desktop.html') + '#live', wait_until='load')
        pg.wait_for_timeout(2400)
        pg.evaluate("""() => { const s = document.getElementById('bwSplash'); if (s) s.remove();
          const f = document.getElementById('firstVisit'); if (f) f.hidden = true;
          const w = document.getElementById('bwWelcome'); if (w) w.remove(); }""")
        for v in VIEWS:
            n0 = len(errs)
            pg.evaluate("(v) => window.__views.go(v)", v)
            pg.wait_for_timeout(700)
            ov = pg.evaluate("() => Math.max(0, document.documentElement.scrollWidth - document.documentElement.clientWidth)")
            screen = pg.evaluate("() => document.documentElement.getAttribute('data-screen')")
            if ov > 1 or len(errs) > n0 or screen != v:
                bad.append({'w': w, 'view': v, 'ov': ov, 'screen': screen, 'errs': errs[n0:n0 + 2]})
            if v in ('mypage', 'catalog', 'live', 'today', 'board'):
                pg.screenshot(path=str(OUT / ('%d-%s.png' % (w, v))))
        print(w, 'done · errors', len(errs))
        ctx.close()
    br.close()
srv.shutdown()
print('BAD:', json.dumps(bad, ensure_ascii=False))
print('shots:', sorted(p.name for p in OUT.glob('*.png')))
