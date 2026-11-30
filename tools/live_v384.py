#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🍪 v3.84 실서버 검증 — Vercel · GitHub Pages 에서 「우주 쿠키」를 열기 → 닫기 → 다시 열기.

  LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu python3 tools/live_v384.py
"""
import json
import pathlib
import sys
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright

OUT = T.OUT
ok = T.ok


def drawer(pg):
    return pg.evaluate("""() => {
      const d = document.getElementById('cookieDrawer');
      const idx = document.querySelector('#ckBody .ck-idx');
      const raw = idx ? idx.textContent : '';
      const m = raw.match(/#([\\d,]+)\\s*\\/\\s*([\\d,]+)/);
      const res = document.getElementById('ckResult');
      return {open: !!(d && !d.hidden),
              idx: m ? parseInt(m[1].replace(/,/g, ''), 10) : null,
              denom: m ? parseInt(m[2].replace(/,/g, ''), 10) : null,
              resultOpen: !!(res && !res.hidden && res.classList.contains('is-on')),
              ver: (document.querySelector('#appVer') || {}).textContent || ''};
    }""")


def main():
    with sync_playwright() as p:
        br = p.chromium.launch()
        for name, base in [('Vercel', T.VERCEL), ('GitHub Pages', T.PAGES)]:
            try:
                with urllib.request.urlopen(base + '/app.js', timeout=25) as r:
                    body = r.read().decode('utf-8', 'replace')
                ok('%s app.js — v3.84 (APP_PATCH 4)' % name,
                   "const APP_PATCH = '4'" in body and "const APP_RELEASE = '38'" in body)
                with urllib.request.urlopen(base + '/sw.js', timeout=25) as r:
                    sw = r.read().decode('utf-8', 'replace')
                ok('%s sw.js — 캐시 2026-12-01.3' % name, "var VERSION = '2026-12-01.3'" in sw)
                with urllib.request.urlopen(base + '/mobile.html', timeout=25) as r:
                    html = r.read().decode('utf-8', 'replace')
                ok('%s mobile.html — 「별너울 v3.84」' % name, '별너울 v3.84' in html)
            except Exception as e:
                ok('%s 서버 확인' % name, False, str(e)[:160])
                continue

            ctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                                 locale='ko-KR', timezone_id='Asia/Seoul', user_agent=T.UA,
                                 service_workers='block')
            ctx.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');}catch(e){}")
            pg = ctx.new_page()
            errs = []
            pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)[:200]))
            pg.on('console', lambda m: errs.append('console: ' + m.text[:160])
                  if m.type == 'error' and 'Failed to load resource' not in m.text and 'net::ERR' not in m.text else None)
            pg.goto(base + '/mobile.html#live', wait_until='load')
            pg.wait_for_timeout(3200)
            pg.evaluate("() => { const s = document.getElementById('bwSplash'); if (s) s.remove();"
                        " const w = document.getElementById('bwWelcome'); if (w) w.remove(); }")
            seen = []
            try:
                for i in range(4):
                    pg.eval_on_selector('#cookieFloat .cookie-float-btn', 'b => b.click()')
                    pg.wait_for_timeout(1300)
                    st = drawer(pg)
                    seen.append(st['idx'])
                    if i == 0:
                        ok('%s 쿠키 서랍 열림 — 2,000개 중 하나 · %s' % (name, st['ver']),
                           st['open'] and st['denom'] == 2000 and 'v3.84' in st['ver'], st)
                        pg.screenshot(path=str(OUT / ('v384_live_%s_open.png' % ('vercel' if name == 'Vercel' else 'pages'))))
                    pg.eval_on_selector('#cookieDrawer .sd-close', 'b => b.click()')
                    pg.wait_for_timeout(500)
                ok('%s 열기→닫기×4 — 네 번 모두 다른 쿠키' % name,
                   len(set(seen)) == 4 and all(x is not None for x in seen), {'idx': seen})
                ok('%s 첫 63개에 갇히지 않고 2,000개 전체에서 뽑음' % name,
                   any((x or 0) > 63 for x in seen), {'idx': seen})

                # 다른 쿠키 뜯기 (실서버)
                pg.eval_on_selector('#cookieFloat .cookie-float-btn', 'b => b.click()')
                pg.wait_for_timeout(1300)
                a = drawer(pg)
                pg.eval_on_selector('[data-ck="crack"]', 'b => b.click()')
                pg.wait_for_timeout(1200)
                pg.eval_on_selector('[data-ck="again"]', 'b => b.click()')
                pg.wait_for_timeout(1400)
                b = drawer(pg)
                ok('%s 「다른 쿠키 뜯기」 — 새 쿠키 + 결과 카드' % name,
                   b['idx'] != a['idx'] and b['resultOpen'] and b['denom'] == 2000, {'before': a, 'after': b})
                pg.screenshot(path=str(OUT / ('v384_live_%s_again.png' % ('vercel' if name == 'Vercel' else 'pages'))))
                ok('%s 콘솔 오류 0' % name, not errs, errs[:3])
            except Exception as e:
                ok('%s 브라우저 검사' % name, False, repr(e)[:200])
            ctx.close()
        br.close()
    bad = [r for r in T.RES if not r['ok']]
    print('\n== v3.84 실서버: %d/%d 통과 · 실패 %d' % (len(T.RES) - len(bad), len(T.RES), len(bad)))
    for r in bad:
        print('FAIL', r['name'], json.dumps(r['detail'], ensure_ascii=False)[:300])


if __name__ == '__main__':
    main()
