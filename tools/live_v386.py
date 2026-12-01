#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🛡️ v3.86 실서버 검증 — 두 주소에서 빠른 연타로 개발자 입구가 열리는지(로그인은 하지 않음).

  LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu python3 tools/live_v386.py
"""
import pathlib
import re
import sys
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright

ok = T.ok
UA = T.UA


def http(url):
    with urllib.request.urlopen(url, timeout=25) as r:
        return r.status, r.read().decode('utf-8', 'replace')


def main():
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=['--no-sandbox'])
        for name, base in [('Vercel', T.VERCEL), ('GitHub Pages', T.PAGES)]:
            st, body = http(base + '/app.js')
            pm = re.search(r"const APP_PATCH = '(\d*)'", body)
            ok('%s app.js — v3.86 (APP_PATCH 6)' % name,
               st == 200 and "const APP_RELEASE = '38'" in body and bool(pm) and pm.group(1) == '6',
               {'patch': pm.group(1) if pm else None})
            st, sw = http(base + '/sw.js')
            ok('%s sw.js — 캐시 2026-12-01.5' % name, st == 200 and "2026-12-01.5" in sw, '')
            st, au = http(base + '/auth.js')
            ok('%s auth.js — 고친 탭 집계(lastTouch)' % name, st == 200 and 'lastTouch' in au and 'hit(true)' in au, '')
            st, su = http(base + '/space-ui.js')
            ok('%s space-ui.js — cfKeepClear' % name, st == 200 and 'cfKeepClear' in su, '')
            st, mob = http(base + '/mobile.html')
            ok('%s mobile.html — 「별너울 v3.86」' % name, st == 200 and '별너울 v3.86' in mob, '')

            ctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                                 locale='ko-KR', timezone_id='Asia/Seoul', user_agent=UA)
            ctx.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');}catch(e){}")
            pg = ctx.new_page()
            errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)[:150]))
            pg.on('console', lambda m: errs.append(m.text[:150]) if m.type == 'error'
                  and 'Failed to load resource' not in m.text and 'net::ERR' not in m.text else None)
            pg.goto(base + '/mobile.html#board', wait_until='load')
            pg.wait_for_timeout(2600)
            pg.evaluate("""() => { const s = document.getElementById('bwSplash'); if (s) s.remove();
              const f = document.getElementById('firstVisit'); if (f) f.hidden = true;
              const w = document.getElementById('bwWelcome'); if (w) w.remove();
              window.scrollTo(0, document.documentElement.scrollHeight); }""")
            pg.wait_for_timeout(600)
            ver = pg.evaluate("() => { const e = document.getElementById('appVer'); return e ? e.textContent.trim() : null; }")
            ok('%s 화면 버전 표기' % name, ver == '별너울 v3.86', ver)
            r = pg.evaluate("""() => { const e = document.getElementById('auSecret'); const b = e.getBoundingClientRect();
                return {x: b.left, y: b.top, w: b.width, h: b.height}; }""")
            cx, cy = r['x'] + r['w'] / 2, r['y'] + r['h'] / 2
            for _ in range(15):                       # 초당 8번 — 예전에는 열리지 않던 속도
                pg.touchscreen.tap(cx, cy)
                pg.wait_for_timeout(120)
            pg.wait_for_timeout(600)
            opened = pg.evaluate("""() => { const m = document.getElementById('authModal');
                return !!m && !m.hidden && getComputedStyle(m).display !== 'none' && m.getBoundingClientRect().height > 40; }""")
            ok('%s 실서버 390px — 빠른 연타(120ms×15)로 개발자 로그인 열림' % name, opened, opened)
            ov = pg.evaluate("() => Math.max(0, document.documentElement.scrollWidth - document.documentElement.clientWidth)")
            ok('%s 390px 가로 넘침 0' % name, ov <= 1, ov)
            ok('%s 콘솔 오류 0' % name, not errs, errs[:4])
            ctx.close()
        br.close()
    bad = [r for r in T.RES if not r['ok']]
    print('\n== v3.86 실서버 %d/%d 통과 · 실패 %d' % (len(T.RES) - len(bad), len(T.RES), len(bad)))
    return 0 if not bad else 1


if __name__ == '__main__':
    sys.exit(main())
