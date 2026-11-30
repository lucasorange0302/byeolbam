#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""📸 별너울 v3.85 — 390px 화면 촬영 (로그인 모달·배지·검토 대기·승인·개발자·쿠키 서랍)

  LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu python3 tools/shots_v385.py
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
import test_v385 as M
from playwright.sync_api import sync_playwright

OUT = T.OUT


def shot(pg, name):
    p = OUT / ('v385_' + name + '.png')
    pg.screenshot(path=str(p))
    print('saved', p)


def main():
    srv, base = T.local_server()
    try:
        with sync_playwright() as p:
            br = p.chromium.launch()
            # 1) 비로그인 게시판 + 로그인 배지
            M.reset_mock()
            ctx, pg, errs = M.ctx_page(br, base, '#board')
            shot(pg, '390_board_guest')
            # 2) 로그인 모달
            pg.click('#bdNew')
            pg.wait_for_selector('#authModal:not([hidden])', timeout=5000)
            shot(pg, '390_login_modal')
            pg.evaluate("() => document.querySelector('[data-au-tab=\"signup\"]').click()")
            pg.wait_for_timeout(250)
            shot(pg, '390_signup_modal')
            # 3) 로그인 후 글쓰기 폼
            pg.evaluate("() => document.querySelector('[data-au-tab=\"login\"]').click()")
            pg.wait_for_timeout(200)
            M.login(pg, M.USER['email'], M.USER['pw'])
            pg.wait_for_timeout(700)
            shot(pg, '390_post_form')
            pg.fill('#bdTtl', '검토 대기 중인 글')
            pg.fill('#bdTxt', '올리면 바로 공개되지 않고 검토 후 공개됩니다.')
            pg.click('#bdSubmit')
            pg.wait_for_timeout(1200)
            shot(pg, '390_post_pending_author')
            # 4) 개발자 로그인 모달
            ctx.close()
            M.reset_mock()
            ctx, pg, errs = M.ctx_page(br, base, '#board')
            M.tap_secret(pg, 15)
            pg.wait_for_selector('#authModal:not([hidden])', timeout=5000)
            shot(pg, '390_admin_modal')
            pg.fill('#auPw', M.ADMIN_PW)
            pg.click('#auSubmit')
            pg.wait_for_timeout(1200)
            # 다른 사람 글 + 승인 대기 글
            pg.evaluate("""() => { const c = [...document.querySelectorAll('#bdList .bd-post')]
                .find(e => e.textContent.indexOf('다른 사람의 관측 후기') >= 0); c.click(); }""")
            pg.wait_for_timeout(700)
            shot(pg, '390_admin_detail')
            pg.evaluate("() => { document.querySelector('#bdModal [data-bd-close]').click(); }")
            pg.wait_for_timeout(300)
            # 5) 쿠키 서랍 바닥 — 버튼 한 줄
            pg.evaluate("() => document.querySelector('#cookieFloat .cookie-float-btn').click()")
            pg.wait_for_timeout(1500)
            box = pg.evaluate("""() => { const b = document.querySelector('#cookieDrawer .sd-foot [data-ck="all"]');
                if (!b) return null; const r = b.getBoundingClientRect();
                return {w: Math.round(r.width), h: Math.round(r.height), text: b.textContent}; }""")
            print('cookie button', box)
            pg.screenshot(path=str(OUT / 'v385_390_cookie_foot.png'))
            print('saved', OUT / 'v385_390_cookie_foot.png')
            br.close()
    finally:
        srv.shutdown()


if __name__ == '__main__':
    main()
