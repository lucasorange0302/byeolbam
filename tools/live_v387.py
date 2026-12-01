#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.87 실서버 확인 — 두 주소에서 버전 글자 15번·마이페이지·즐겨찾기·쿠키 창. 로그인은 하지 않습니다."""
import json
import pathlib
import sys
import urllib.parse

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright

OUT = pathlib.Path('/workspace/screenshots/v387')
OUT.mkdir(parents=True, exist_ok=True)
HOSTS = [(T.VERCEL, 'vercel'), (T.PAGES.rstrip('/'), 'pages')]
ok = T.ok


def taps(pg, n, touch=True, gap=120):
    pg.evaluate("() => { const m = document.getElementById('moreMenu'); if (m) m.scrollTop = m.scrollHeight; }")
    pg.wait_for_timeout(250)
    r = pg.evaluate("""() => { const e = document.getElementById('appVer'); const b = e.getBoundingClientRect();
        return { x: b.left + b.width / 2, y: b.top + b.height / 2 }; }""")
    for _ in range(n):
        if touch:
            pg.touchscreen.tap(r['x'], r['y'])
        else:
            pg.mouse.click(r['x'], r['y'])
        pg.wait_for_timeout(gap)


def main():
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=['--no-sandbox'])
        for host, tag in HOSTS:
            # 모바일 — 입구·마이페이지·쿠키 창
            ctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                                 locale='ko-KR', timezone_id='Asia/Seoul', user_agent=T.UA, service_workers='block')
            ctx.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');localStorage.setItem('bw.deepExt','0');}catch(e){}")
            pg = ctx.new_page()
            errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)[:160]))
            pg.on('console', lambda m: errs.append(m.text[:160]) if m.type == 'error' and 'Failed to load resource' not in m.text and 'net::ERR' not in m.text else None)
            pg.on('dialog', lambda d: d.dismiss())
            pg.goto(host + '/mobile.html#mypage', wait_until='load')
            pg.wait_for_timeout(3200)
            pg.evaluate("""() => { const s = document.getElementById('bwSplash'); if (s) s.remove();
              const f = document.getElementById('firstVisit'); if (f) f.hidden = true;
              const w = document.getElementById('bwWelcome'); if (w) w.remove(); }""")
            ok('[%s] 모바일 마이페이지가 열린다' % tag,
               pg.evaluate("() => document.documentElement.getAttribute('data-screen')") == 'mypage' and pg.is_visible('#mpAccount'), '')
            ok('[%s] 버전 글자 · 푸터 입구 없음' % tag,
               pg.evaluate("() => document.getElementById('appVer').textContent.trim()") == '별너울 v3.87'
               and pg.evaluate("() => !document.getElementById('auSecret')"), '')
            pg.screenshot(path=str(OUT / ('live-%s-mypage-390.png' % tag)))
            # 더보기 → 15번
            pg.evaluate("() => { (document.getElementById('tabMore') || document.getElementById('btnMore')).click(); }")
            pg.wait_for_timeout(500)
            pg.screenshot(path=str(OUT / ('live-%s-more-390.png' % tag)))
            taps(pg, 15)
            pg.wait_for_timeout(600)
            opened = pg.evaluate("() => { const m = document.getElementById('authModal'); return !!m && !m.hidden; }")
            ok('[%s] 실서버 390px — 더보기 버전 글자 120ms×15 → 🛡️ 개발자 로그인' % tag,
               opened and '개발자 로그인' in pg.inner_text('#authModal'), '')
            if opened:
                pg.screenshot(path=str(OUT / ('live-%s-admin-390.png' % tag)))
            pg.keyboard.press('Escape')
            pg.wait_for_timeout(400)
            # 즐겨찾기 — 도감 상세에서 ☆ (로그인하지 않으므로 안내만)
            pg.evaluate("() => window.__views.go('catalog')")
            pg.wait_for_timeout(700)
            cid = pg.evaluate("() => document.querySelector('#catalog .obj-card[data-obj]').getAttribute('data-obj')")
            pg.evaluate("(id) => window.OneulBam.openObject(id)", cid)
            pg.wait_for_timeout(900)
            ok('[%s] 도감 상세에 ☆ 즐겨찾기' % tag, pg.locator('#modalBody .fav-btn').count() == 1, '')
            pg.screenshot(path=str(OUT / ('live-%s-fav-modal-390.png' % tag)))
            pg.click('#modalBody .fav-btn')
            pg.wait_for_timeout(700)
            ok('[%s] 비로그인 ☆ → 로그인 안내 모달' % tag,
               pg.evaluate("() => { const m = document.getElementById('authModal'); return !!m && !m.hidden; }"), '')
            pg.keyboard.press('Escape')
            pg.wait_for_timeout(300)
            # 쿠키 창 — 총량 표시 없음 + 숨기기 버튼
            pg.evaluate("() => SpaceUI.openCookie()")
            pg.wait_for_timeout(900)
            body = pg.inner_text('#cookieDrawer')
            ok('[%s] 쿠키 창에 전체 개수·번호 없음 · 숨기기 버튼 있음' % tag,
               not any(w in body for w in ('2,000개', '2000개', '개 중', '/ 2,000'))
               and pg.locator('[data-ck="float-off"]').count() == 1, body[:80].replace('\\n', ' | '))
            pg.screenshot(path=str(OUT / ('live-%s-cookie-390.png' % tag)))
            ok('[%s] 모바일 콘솔 오류 0' % tag, not errs, errs[:3])
            ctx.close()

            # 데스크톱 — 마이페이지 + 버전 글자 15번(마우스)
            ctx = br.new_context(viewport={'width': 1280, 'height': 800}, locale='ko-KR',
                                 timezone_id='Asia/Seoul', service_workers='block')
            ctx.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');}catch(e){}")
            pg = ctx.new_page()
            errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)[:160]))
            pg.on('console', lambda m: errs.append(m.text[:160]) if m.type == 'error' and 'Failed to load resource' not in m.text and 'net::ERR' not in m.text else None)
            pg.goto(host + '/desktop.html#mypage', wait_until='load')
            pg.wait_for_timeout(2800)
            pg.evaluate("""() => { const s = document.getElementById('bwSplash'); if (s) s.remove();
              const f = document.getElementById('firstVisit'); if (f) f.hidden = true; }""")
            ok('[%s] 데스크톱 마이페이지 · 좌측 레일에 마이페이지' % tag,
               pg.is_visible('#mypage') and pg.locator('.app-side [data-view="mypage"]').count() == 1, '')
            pg.screenshot(path=str(OUT / ('live-%s-mypage-1280.png' % tag)))
            pg.evaluate("() => document.getElementById('btnMore').click()")
            pg.wait_for_timeout(500)
            taps(pg, 15, touch=False)
            pg.wait_for_timeout(600)
            ok('[%s] 실서버 1280px — 15번 → 개발자 로그인' % tag,
               pg.evaluate("() => { const m = document.getElementById('authModal'); return !!m && !m.hidden; }"), '')
            ok('[%s] 데스크톱 콘솔 오류 0' % tag, not errs, errs[:3])
            ctx.close()
        br.close()
    passed = sum(1 for r in T.RES if r['ok'])
    print('\n== 실서버 %s/%s 통과 ==' % (passed, len(T.RES)))
    for r in T.RES:
        if not r['ok']:
            print('FAILED:', r['name'], '::', json.dumps(r['detail'], ensure_ascii=False)[:200])
    return 0 if passed == len(T.RES) else 1


if __name__ == '__main__':
    sys.exit(main())
