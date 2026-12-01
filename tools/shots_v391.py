#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.91 화면 기록 — 실서버(Vercel)의 ⚙ 조작 › 🧭 나침반 자동 보정 카드 · 좌우 드래그로 방위 고정."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
import test_v391 as V
from playwright.sync_api import sync_playwright

OUT = pathlib.Path('/workspace/screenshots/v391')
OUT.mkdir(parents=True, exist_ok=True)
BASE = sys.argv[1].rstrip('/') if len(sys.argv) > 1 else T.VERCEL


def main():
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=['--no-sandbox'])
        for w, h, tag in ((320, 720, '320'), (390, 844, '390'), (1280, 800, '1280')):
            mobile = w < 800
            ctx, pg, errs = T.open_page(br, BASE, 'mobile.html' if mobile else 'desktop.html', '#live',
                                        viewport=(w, h), mobile=mobile,
                                        url=BASE + ('/mobile.html' if mobile else '/desktop.html') + '#live')
            V.boot(pg, V.pose(80, 17), warm=30)
            V.open_card(pg)
            pg.screenshot(path=str(OUT / ('live-optcard-%s.png' % tag)))
            pg.evaluate("() => { const b = document.querySelector('#liveToolsBtn'); if (b) b.click(); }")
            pg.wait_for_timeout(280)
            V.drag(pg, 60 if mobile else 80)
            V.feed(pg, 3)
            pg.evaluate("() => { const b = document.querySelector('#liveToolsBtn'); if (b) b.click(); }")
            pg.wait_for_timeout(320)
            pg.screenshot(path=str(OUT / ('live-optcard-pinned-%s.png' % tag)))
            print('shot', tag, 'errs', errs[:2])
            ctx.close()
        br.close()


if __name__ == '__main__':
    main()
