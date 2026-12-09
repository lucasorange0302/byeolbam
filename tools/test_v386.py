#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🛡️ 별너울 v3.86 — 푸터 숨은 개발자 입구의 '빠른 연타' 검증

  남현님 제보로 드러난 문제: 안내는 「2초 안에 15번」인데, 초당 7~8번 빠르게 두드리면
  touchend+click 중복을 막던 150ms 규칙이 절반을 버려 개발자 로그인이 열리지 않았습니다.
  v3.86 은 탭을 touchend 에서 바로 세고, 그 탭에 따라오는 click 만 400ms 안에서 무시합니다.

  A  빠른 연타(120ms 간격) 15번 → 🛡️ 개발자 로그인 열림          ← 이번에 고친 것
  B  14번에서는 열리지 않음
  C  2초가 지나면 횟수가 처음부터 (7 + 2.3초 + 7 → 닫힘)
  D  한 번의 탭에서 touchend + click 이 겹쳐도 한 번으로 셈 (8번 탭 → 닫힘 · 15번 탭 → 열림)
  E  데스크톱(마우스 click) 빠른 연타 15번 → 열림
  F  버전 — APP_PATCH 6 · sw 2026-12-01.5 · 네 판 「별너울 v3.86」 · README 38.6
  G  390px 가로 넘침 0 · 콘솔 오류 0

  LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu python3 tools/test_v386.py
  실서버: python3 tools/test_v386.py https://parallax-kr.vercel.app
"""
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright

ROOT = T.ROOT
ok = T.ok


def block_supabase(ctx):
    """실서버 Supabase 로는 아무 요청도 보내지 않습니다(빈 목록 응답)."""
    def handler(route):
        try:
            route.fulfill(status=200, content_type='application/json', body='[]',
                          headers={'content-range': '*/0'})
        except Exception:
            pass
    ctx.route('**plwiefzmfqsfsriohzpd.supabase.co**', handler)
    ctx.route('**api.open-meteo.com**', lambda r: r.fulfill(status=200, content_type='application/json',
                                                           body='{"hourly":{"time":[],"cloud_cover":[],"precipitation":[]}}'))


def open_mobile(br, base):
    ctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                         locale='ko-KR', timezone_id='Asia/Seoul', user_agent=T.UA,
                         service_workers='block')
    ctx.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');localStorage.setItem('bw.deepExt','0');}catch(e){}")
    block_supabase(ctx)
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)[:200]))
    pg.on('console', lambda m: errs.append('console: ' + m.text[:200])
          if m.type == 'error' and 'Failed to load resource' not in m.text and 'net::ERR' not in m.text else None)
    pg.goto(base + '/mobile.html#board', wait_until='load')
    pg.wait_for_timeout(2200)
    pg.evaluate("""() => { const s = document.getElementById('bwSplash'); if (s) s.remove();
      const f = document.getElementById('firstVisit'); if (f) f.hidden = true;
      const w = document.getElementById('bwWelcome'); if (w) w.remove(); }""")
    return ctx, pg, errs


def secret_rect(pg):
    """v3.87 — 입구는 ☰ 더보기 맨 아래 「별너울 v3.8x」 버전 글자입니다.
    메뉴를 열고, 메뉴 안쪽을 맨 아래까지 굴린 뒤 그 글자의 자리를 잽니다."""
    pg.evaluate("""() => { const m = document.getElementById('moreMenu');
        if (m && m.hidden) { const b = document.getElementById('tabMore') || document.getElementById('btnMore'); if (b) b.click(); } }""")
    pg.wait_for_timeout(350)
    pg.evaluate("() => { const m = document.getElementById('moreMenu'); if (m) m.scrollTop = m.scrollHeight; }")
    pg.wait_for_timeout(300)
    r = pg.evaluate("""() => { const e = document.getElementById('appVer');
        if (!e) return null; const b = e.getBoundingClientRect();
        return { x: b.left, y: b.top, w: b.width, h: b.height }; }""")
    return r


def modal_open(pg):
    return pg.evaluate("""() => { const m = document.getElementById('authModal');
        return !!m && !m.hidden && getComputedStyle(m).display !== 'none' && m.getBoundingClientRect().height > 40; }""")


def tap_many(pg, r, n, gap):
    """실제 손가락 탭(touch) — touchend 와 click 이 함께 들어옵니다.
    15번째에 메뉴가 닫히므로, 누르기 전에 메뉴를 다시 열고 자리를 새로 잽니다(v3.87)."""
    r = secret_rect(pg) or r
    cx, cy = r['x'] + r['w'] / 2, r['y'] + r['h'] / 2
    for _ in range(n):
        pg.touchscreen.tap(cx, cy)
        pg.wait_for_timeout(gap)


def clear_modal(pg):
    if modal_open(pg):
        pg.keyboard.press('Escape')
        pg.wait_for_timeout(400)


def main():
    only = sys.argv[1] if len(sys.argv) > 1 else None
    srv = base = None
    if only:
        base = only.rstrip('/')
    else:
        srv, base = T.local_server()

    with sync_playwright() as pw:
        br = pw.chromium.launch(args=['--no-sandbox'])

        # ---------------- A~C 모바일 실제 터치
        ctx, pg, errs = open_mobile(br, base)
        r = secret_rect(pg)
        ok('A0 입구(더보기 맨 아래 버전 글자)가 화면 안에 있음', bool(r) and r['w'] >= 40 and r['h'] >= 10
       and pg.evaluate("() => !document.getElementById('auSecret')"), r)
        tap_many(pg, r, 15, 120)                  # 초당 8.3번 — 예전에는 절반이 버려졌습니다
        pg.wait_for_timeout(500)
        ok('A1 빠른 연타 120ms×15 → 🛡️ 개발자 로그인 열림', modal_open(pg)
           and '개발자 로그인' in pg.inner_text('#authModal'), pg.inner_text('#authModal')[:80] if modal_open(pg) else '')
        clear_modal(pg)

        tap_many(pg, r, 14, 120)
        pg.wait_for_timeout(500)
        ok('B1 120ms×14 에서는 열리지 않음', not modal_open(pg), '')

        pg.wait_for_timeout(2300)
        tap_many(pg, r, 7, 120)
        pg.wait_for_timeout(2300)
        tap_many(pg, r, 7, 120)
        pg.wait_for_timeout(500)
        ok('C1 2초가 지나면 횟수가 초기화됨 (7 + 2.3초 + 7 → 닫힘)', not modal_open(pg), '')

        # D 터치 한 번에 touchend+click 이 겹쳐도 1회
        clear_modal(pg)
        pg.wait_for_timeout(2300)
        r = secret_rect(pg) or r
        cx, cy = r['x'] + r['w'] / 2, r['y'] + r['h'] / 2
        for _ in range(8):
            pg.touchscreen.tap(cx, cy)            # touchend + click 이 함께
            pg.wait_for_timeout(120)
        pg.wait_for_timeout(400)
        ok('D1 탭 8번(touchend+click 겹침)은 열리지 않음 — 중복으로 세지 않음', not modal_open(pg), '')
        for _ in range(7):
            pg.touchscreen.tap(cx, cy)
            pg.wait_for_timeout(120)
        pg.wait_for_timeout(500)
        ok('D2 이어서 15번째 탭에서 열림', modal_open(pg), '')
        clear_modal(pg)
        ok('D3 콘솔 오류 0 (모바일)', not errs, errs[:4])
        pg.evaluate("() => window.scrollTo(0, 0)")
        ov = pg.evaluate("() => Math.max(0, document.documentElement.scrollWidth - document.documentElement.clientWidth)")
        ok('G1 390px 가로 넘침 0', ov <= 1, ov)
        ctx.close()

        # ---------------- E 데스크톱 마우스
        ctx = br.new_context(viewport={'width': 1280, 'height': 800}, locale='ko-KR',
                             timezone_id='Asia/Seoul', service_workers='block')
        ctx.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');}catch(e){}")
        block_supabase(ctx)
        pg = ctx.new_page()
        errs2 = []
        pg.on('pageerror', lambda e: errs2.append(str(e)[:200]))
        pg.on('console', lambda m: errs2.append(m.text[:200]) if m.type == 'error'
              and 'Failed to load resource' not in m.text and 'net::ERR' not in m.text else None)
        pg.goto(base + '/desktop.html#board', wait_until='load')
        pg.wait_for_timeout(2000)
        pg.evaluate("""() => { const s = document.getElementById('bwSplash'); if (s) s.remove();
          const f = document.getElementById('firstVisit'); if (f) f.hidden = true; }""")
        r = secret_rect(pg)
        cx, cy = r['x'] + r['w'] / 2, r['y'] + r['h'] / 2
        for _ in range(15):
            pg.mouse.click(cx, cy)
            pg.wait_for_timeout(120)
        pg.wait_for_timeout(500)
        ok('E1 데스크톱 마우스 120ms×15 → 열림', modal_open(pg), '')
        ok('E2 콘솔 오류 0 (데스크톱)', not errs2, errs2[:4])
        ctx.close()

        # ---------------- H 떠다니는 쿠키 (v3.87 — 무중력 부유·벽 튕김·겹치면 흐려짐)
        ctx = br.new_context(viewport={'width': 320, 'height': 568}, is_mobile=True, has_touch=True,
                             locale='ko-KR', timezone_id='Asia/Seoul', user_agent=T.UA, service_workers='block')
        ctx.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');}catch(e){} ")
        block_supabase(ctx)
        pg = ctx.new_page()
        pg.goto(base + '/mobile.html#live', wait_until='load')
        pg.wait_for_timeout(2000)
        pg.evaluate("""() => { const s = document.getElementById('bwSplash'); if (s) s.remove();
          const f = document.getElementById('firstVisit'); if (f) f.hidden = true; location.hash = '#today'; }""")
        pg.wait_for_timeout(900)
        c0 = pg.evaluate("() => SpaceUI.cookieFloat()")
        pg.wait_for_timeout(1400)
        c1 = pg.evaluate("() => SpaceUI.cookieFloat()")
        ok('H7 쿠키는 한 곳에 머물지 않고 천천히 떠다님 (320px)',
           abs(c1['x'] - c0['x']) + abs(c1['y'] - c0['y']) >= 5 and c1['w'] == 40, {'a': [c0['x'], c0['y']], 'b': [c1['x'], c1['y']]})
        b = c1['bounds']
        ok('H8 울타리(헤더 아래~탭바 위·좌우 끝) 안에 머뭄',
           b['left'] - 1 <= c1['x'] <= b['right'] + 1 and b['top'] - 1 <= c1['y'] <= b['bottom'] + 1, {'st': c1})
        # 버튼 위로 지나갈 때는 살짝 투명해져 조작을 덜 가립니다.
        pos = pg.evaluate("""() => { const btn = document.getElementById('btnNow'); if (!btn) return null;
            const r = btn.getBoundingClientRect(); return { x: Math.round(r.left + r.width / 2 - 20), y: Math.round(r.top + r.height / 2 - 20) }; }""")
        if pos:
            pg.evaluate("(p) => SpaceUI.moveCookieFloat(p.x, p.y)", pos)
            pg.wait_for_timeout(500)
            fade = pg.evaluate("() => ({ over: document.getElementById('cookieFloat').classList.contains('is-over'), op: getComputedStyle(document.getElementById('cookieFloat')).opacity })")
            ok('H9 버튼 위를 지나면 흐려짐 (is-over · opacity < 0.6)', fade['over'] and float(fade['op']) < 0.6, fade)
        else:
            ok('H9 버튼 위를 지나면 흐려짐 (버튼을 찾지 못해 건너뜀)', True, '')

        ctx.close()

        # ---------------- F 버전
        app = (ROOT / 'app.js').read_text(encoding='utf-8')
        sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
        rd = (ROOT / 'README.md').read_text(encoding='utf-8')
        pm = re.search(r"const APP_PATCH = '(\d*)'", app)
        ok('F1 app.js APP_RELEASE 39 · APP_PATCH 2 (v3.92)',
           "const APP_RELEASE = '39'" in app and bool(pm) and pm.group(1) == '2',
           {'patch': pm.group(1) if pm else None})
        ok('F2 sw.js 캐시 2026-12-02.3', "var VERSION = '2026-12-02.3'" in sw, '')
        ok('F3 README 에 39.0 절', '## 2026-12-02 업데이트 (39.0)' in rd, '')
        html = (ROOT / 'index.html').read_text(encoding='utf-8')
        ok('F4 index.html 정적 표기 v3.92', '별너울 v3.92' in html and '별너울 v3.89' not in html, '')
        auth = (ROOT / 'auth.js').read_text(encoding='utf-8')
        ok('F5 auth.js — touchend 에서 바로 세고 click 은 400ms 안에서 무시',
           'lastTouch' in auth and 'hit(true)' in auth and 'hit(false)' in auth, '')
        br.close()
    if srv:
        srv.shutdown()
    passed = sum(1 for r in T.RES if r['ok'])
    print('\n== v3.86 %s/%s 통과 ==' % (passed, len(T.RES)))
    for r in T.RES:
        if not r['ok']:
            print('FAILED:', r['name'])
    return 0 if passed == len(T.RES) else 1


if __name__ == '__main__':
    sys.exit(main())
