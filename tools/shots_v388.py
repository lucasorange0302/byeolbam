#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.88 화면 기록 — ⭐ 라이브 즐겨찾기 카드(비로그인·목록·많을 때) · 조준 · 뒤로 가기 상태."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
import test_v387 as V
import test_v388 as X
from playwright.sync_api import sync_playwright

OUT = pathlib.Path('/workspace/screenshots/v388')
OUT.mkdir(parents=True, exist_ok=True)


def shot(pg, name):
    pg.screenshot(path=str(OUT / name))
    print('shot', name)


def main():
    srv, base = T.local_server()
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=['--no-sandbox'])

        # 1) 390 비로그인 — 안내
        V.reset({})
        ctx, pg, errs = V.new_ctx(br, base, '#live')
        pg.click('#liveFavBtn')
        pg.wait_for_timeout(700)
        shot(pg, '390-live-fav-loggedout.png')
        ctx.close()

        # 2) 390 로그인 — 목록 3개
        V.reset({'meta': {'nick': '별보는중학생', 'favorites': list(X.FAVS3)}})
        ctx, pg, errs = V.new_ctx(br, base, '#live', sess=X.sess(X.FAVS3))
        pg.click('#liveFavBtn')
        pg.wait_for_timeout(800)
        shot(pg, '390-live-fav-list.png')
        # 3) 390 조준 뒤 — 유도 화살표
        pg.click('#liveFavBody [data-lf-aim="%s"]' % X.FAV_M42['id'])
        pg.wait_for_timeout(1000)
        shot(pg, '390-live-fav-aim.png')
        ctx.close()

        # 4) 390 목록 24개 — 내부 스크롤
        many = [{'id': 'cat:m%d' % i, 'name': '천체 %d번' % i, 'sub': '성운 · 테스트', 'kind': 'cat',
                 'ra': 10 + i, 'dec': 5, 'addedAt': i} for i in range(24)]
        V.reset({'meta': {'nick': '별보는중학생', 'favorites': many}})
        ctx, pg, errs = V.new_ctx(br, base, '#live', sess=X.sess(many))
        pg.click('#liveFavBtn')
        pg.wait_for_timeout(800)
        shot(pg, '390-live-fav-many.png')
        ctx.close()

        # 5) 320 — 좁은 화면
        V.reset({'meta': {'nick': '별보는중학생', 'favorites': list(X.FAVS3)}})
        ctx, pg, errs = V.new_ctx(br, base, '#live', viewport=(320, 568), sess=X.sess(X.FAVS3))
        pg.click('#liveFavBtn')
        pg.wait_for_timeout(800)
        shot(pg, '320-live-fav.png')
        ctx.close()

        # 6) 1280 데스크톱
        V.reset({'meta': {'nick': '별보는중학생', 'favorites': list(X.FAVS3)}})
        ctx, pg, errs = V.new_ctx(br, base, '#live', mobile=False, sess=X.sess(X.FAVS3))
        pg.click('#liveFavBtn')
        pg.wait_for_timeout(900)
        shot(pg, '1280-live-fav.png')
        ctx.close()

        # 7) 뒤로 가기 — 쿠키/피드백 (닫히기 전·후)
        V.reset({'meta': {'nick': '별보는중학생'}})
        ctx, pg, errs = V.new_ctx(br, base, '#today', sess=X.sess())
        pg.evaluate("() => window.SpaceUI.openCookie()")
        pg.wait_for_timeout(900)
        shot(pg, '390-cookie-open.png')
        pg.go_back()
        pg.wait_for_timeout(800)
        shot(pg, '390-cookie-after-back.png')
        pg.evaluate("() => window.Feedback.open()")
        pg.wait_for_timeout(800)
        shot(pg, '390-feedback-open.png')
        pg.go_back()
        pg.wait_for_timeout(800)
        shot(pg, '390-feedback-after-back.png')
        ctx.close()

        br.close()
    srv.shutdown()
    print('done')


if __name__ == '__main__':
    main()
