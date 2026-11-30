#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🔐 v3.85 실서버 검증 — Vercel · GitHub Pages 에서 로그인 배지·로그인 모달·개발자 입구·버전.

  · 실서버에 계정·글을 만들지 않습니다(가입/글쓰기 전송 없음 — 모달이 뜨는 것까지만 확인).
  LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu python3 tools/live_v385.py
"""
import pathlib
import re
import sys
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright

OUT = T.OUT
ok = T.ok


def main():
    with sync_playwright() as p:
        br = p.chromium.launch()
        for name, base in [('Vercel', T.VERCEL), ('GitHub Pages', T.PAGES)]:
            try:
                with urllib.request.urlopen(base + '/app.js', timeout=25) as r:
                    body = r.read().decode('utf-8', 'replace')
                pm = re.search(r"const APP_PATCH = '(\d*)'", body)
                ok('%s app.js — v3.85 (APP_PATCH 5)' % name,
                   "const APP_RELEASE = '38'" in body and bool(pm) and pm.group(1) == '5',
                   {'patch': pm.group(1) if pm else None})
                with urllib.request.urlopen(base + '/sw.js', timeout=25) as r:
                    sw = r.read().decode('utf-8', 'replace')
                ok('%s sw.js — 캐시 2026-12-01.4' % name, "var VERSION = '2026-12-01.4'" in sw)
                with urllib.request.urlopen(base + '/auth.js', timeout=25) as r:
                    au = r.read().decode('utf-8', 'replace')
                ok('%s auth.js 배포됨 — 개발자 이메일·숨은 입구' % name,
                   'lucasorange@naver.com' in au and 'auSecret' in au and 'adminpw' not in au.lower())
                with urllib.request.urlopen(base + '/mobile.html', timeout=25) as r:
                    html = r.read().decode('utf-8', 'replace')
                ok('%s mobile.html — 「별너울 v3.85」' % name, '별너울 v3.85' in html)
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
            pg.on('console', lambda m: errs.append('console: ' + m.text[:180])
                  if m.type == 'error' and 'Failed to load resource' not in m.text and 'net::ERR' not in m.text else None)
            try:
                pg.goto(base + '/mobile.html#board', wait_until='load', timeout=60000)
                pg.wait_for_timeout(3500)
                pg.evaluate("""() => { const s = document.getElementById('bwSplash'); if (s) s.remove();
                    const w = document.getElementById('bwWelcome'); if (w) w.remove(); }""")
                pg.wait_for_timeout(600)
                ok('%s 비로그인 — 게시판 배지에 로그인 버튼' % name,
                   pg.locator('#board [data-au-in]').count() == 1, pg.inner_text('#board .au-bar'))
                posts = pg.locator('#bdList .bd-post').count()
                ok('%s 비로그인 — 게시판 읽기(글 %d개)' % (name, posts), posts >= 1, posts)
                pg.click('#bdNew')
                pg.wait_for_selector('#authModal:not([hidden])', timeout=6000)
                ok('%s 「새 글 쓰기」 → 로그인 모달' % name, '로그인이 필요합니다' in pg.inner_text('#authModal'),
                   pg.inner_text('#auTitle'))
                pg.screenshot(path=str(OUT / ('v385_live_%s_login.png' % name.lower().replace(' ', '_'))))
                pg.evaluate("() => window.SkyAuth.close()")
                pg.wait_for_timeout(300)
                sec = pg.evaluate("""() => { const e = document.getElementById('auSecret');
                    if (!e) return null; const cs = getComputedStyle(e); const r = e.getBoundingClientRect();
                    return {text: e.textContent.trim(), bg: cs.backgroundColor, w: Math.round(r.width), h: Math.round(r.height)}; }""")
                ok('%s 푸터 숨은 입구(글자 없음·투명·52px)' % name,
                   bool(sec) and sec['text'] == '' and 'rgba(0, 0, 0, 0)' in sec['bg'] and sec['w'] >= 40, sec)
                ver = pg.evaluate("() => (document.querySelector('#appVer')||{}).textContent || ''")
                ok('%s 화면 버전 표기 v3.85' % name, 'v3.85' in ver, ver)
                ok('%s 390px 가로 넘침 0' % name,
                   pg.evaluate("() => document.documentElement.scrollWidth - window.innerWidth") <= 0, '')
                ok('%s 콘솔 오류 0' % name, not errs, errs[:3])
                pg.screenshot(path=str(OUT / ('v385_live_%s_board.png' % name.lower().replace(' ', '_'))))
            except Exception as e:
                ok('%s 브라우저 확인' % name, False, repr(e)[:200])
            ctx.close()
        br.close()


if __name__ == '__main__':
    main()
    bad = [r for r in T.RES if not r['ok']]
    print('\n== 실서버 %d/%d 통과 · 실패 %d' % (len(T.RES) - len(bad), len(T.RES), len(bad)))
    for r in bad:
        print('FAIL', r['name'], str(r['detail'])[:200])
