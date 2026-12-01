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
  실서버: python3 tools/test_v386.py https://byeolneoul.vercel.app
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
    pg.evaluate("() => window.scrollTo(0, document.documentElement.scrollHeight)")
    pg.wait_for_timeout(500)
    r = pg.evaluate("""() => { const e = document.getElementById('auSecret');
        if (!e) return null; const b = e.getBoundingClientRect();
        return { x: b.left, y: b.top, w: b.width, h: b.height }; }""")
    return r


def modal_open(pg):
    return pg.evaluate("""() => { const m = document.getElementById('authModal');
        return !!m && !m.hidden && getComputedStyle(m).display !== 'none' && m.getBoundingClientRect().height > 40; }""")


def tap_many(pg, r, n, gap):
    """실제 손가락 탭(touch) — touchend 와 click 이 함께 들어옵니다."""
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
        ok('A0 숨은 영역이 푸터 오른쪽 아래에 있음', bool(r) and r['w'] >= 40 and r['h'] >= 40, r)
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
        cnt = pg.evaluate("""() => { const e = document.getElementById('auSecret');
            let n = 0; const o = window.__auCount || 0; return o; }""")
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

        # ---------------- H 떠다니는 쿠키가 스크롤 뒤 버튼을 가리지 않는지 (v3.86)
        ctx = br.new_context(viewport={'width': 320, 'height': 568}, is_mobile=True, has_touch=True,
                             locale='ko-KR', timezone_id='Asia/Seoul', user_agent=T.UA, service_workers='block')
        ctx.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');}catch(e){} ")
        block_supabase(ctx)
        pg = ctx.new_page()
        pg.goto(base + '/mobile.html#live', wait_until='load')
        pg.wait_for_timeout(2000)
        pg.evaluate("""() => { const s = document.getElementById('bwSplash'); if (s) s.remove();
          const f = document.getElementById('firstVisit'); if (f) f.hidden = true; location.hash = '#today'; }""")
        pg.wait_for_timeout(1000)
        pg.evaluate("() => document.getElementById('timeInput').scrollIntoView({block: 'center'})")
        pg.wait_for_timeout(400)
        forced = pg.evaluate("""() => {
          const cf = document.getElementById('cookieFloat'), btn = document.getElementById('btnNow');
          const rb = btn.getBoundingClientRect();
          cf.style.top = Math.round(rb.top - 24 + rb.height / 2) + 'px';
          cf.style.left = 'auto'; cf.style.right = '6px';
          const rc = cf.getBoundingClientRect();
          const at = document.elementFromPoint(rb.left + rb.width / 2, rb.top + rb.height / 2);
          return { covered: !!at && !!at.closest('#cookieFloat'),
                   cookie: [Math.round(rc.left), Math.round(rc.top)], btn: [Math.round(rb.left), Math.round(rb.top)] };
        }""")
        ok('H7 쿠키를 버튼 위에 강제로 두면 실제로 가려짐(재현 조건)', forced['covered'], forced)
        # 실제 스크롤 한 번으로 위치가 그대로일 수 있으므로, 핸들러가 도는지 확실히 보려고
        # scroll 이벤트를 한 번 보냅니다(실사용에서는 스크롤이 계속 일어납니다).
        before_top = forced['cookie'][1]
        for _ in range(2):                      # 1.5초 스로틀 안에서 한 번만 움직이므로 두 번 기회를 줍니다
            pg.evaluate("() => window.dispatchEvent(new Event('scroll'))")
            pg.wait_for_timeout(900)
        after = pg.evaluate("""(before) => {
          const cf = document.getElementById('cookieFloat');
          const rc = cf.getBoundingClientRect();
          const vis = cf.style.visibility;
          cf.style.visibility = 'hidden';
          const under = document.elementFromPoint(rc.left + rc.width / 2, rc.top + rc.height / 2);
          cf.style.visibility = vis;
          const interactive = !!under && (/^(INPUT|SELECT|TEXTAREA|BUTTON|A|LABEL)$/.test(under.tagName)
              || (under.closest && under.closest('.chip-row,#liveControls,.tabbar,#tabbar')));
          return { cookie: [Math.round(rc.left), Math.round(rc.top)], moved: Math.round(rc.top) !== before,
                   interactive: interactive, under: under ? under.tagName + (under.id ? '#' + under.id : '') : null,
                   w: Math.round(rc.width), h: Math.round(rc.height) };
        }""", before_top)
        ok('H8 쿠키가 버튼을 가리면 다른 빈 자리로 옮겨감(그 밑에 조작 요소 없음)',
           after['moved'] and not after['interactive'], after)
        still = after

        ctx.close()

        # ---------------- F 버전
        app = (ROOT / 'app.js').read_text(encoding='utf-8')
        sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
        rd = (ROOT / 'README.md').read_text(encoding='utf-8')
        pm = re.search(r"const APP_PATCH = '(\d*)'", app)
        ok('F1 app.js APP_RELEASE 38 · APP_PATCH 6',
           "const APP_RELEASE = '38'" in app and bool(pm) and pm.group(1) == '6',
           {'patch': pm.group(1) if pm else None})
        ok('F2 sw.js 캐시 2026-12-01.5', "var VERSION = '2026-12-01.5'" in sw, '')
        ok('F3 README 에 38.6 절', '## 2026-12-01 업데이트 (38.6)' in rd, '')
        html = (ROOT / 'index.html').read_text(encoding='utf-8')
        ok('F4 index.html 정적 표기 v3.86', '별너울 v3.86' in html and '별너울 v3.85' not in html, '')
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
