#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.125 점검 — 화면 캡처 모음 (눈으로 보기)"""
import sys, pathlib, os
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright

BASE = (sys.argv[1] if len(sys.argv) > 1 else 'https://parallax-kr.vercel.app').rstrip('/')
OUT = '/workspace/screenshots/v3125-audit'
os.makedirs(OUT, exist_ok=True)

SHOTS = [
    ('calendar', None), ('records', None), ('sites', None), ('guide', None),
    ('science', None), ('news', None), ('board', None), ('mysky', None), ('manual', None),
    ('play', None), ('plan', None), ('mypage', None),
]

with sync_playwright() as pw:
    br = pw.chromium.launch(args=['--no-sandbox'])
    for view, _ in SHOTS:
        ctx, pg, errs = T.open_page(br, BASE, 'mobile.html', '#' + view, viewport=(390, 844))
        pg.wait_for_timeout(2600)
        pg.evaluate("() => { ['bwSplash','bwWelcome'].forEach(id => { const e = document.getElementById(id); if (e && e.parentNode) e.remove(); }); }")
        pg.screenshot(path=os.path.join(OUT, 'view-%s-390.png' % view))
        # 스크롤 두 번째 화면
        pg.evaluate("window.scrollBy(0, 900)")
        pg.wait_for_timeout(700)
        pg.screenshot(path=os.path.join(OUT, 'view-%s-390b.png' % view))
        # 뉴스·게시판·내하늘은 첫 카드 열기
        if view in ('news', 'board', 'mysky', 'records'):
            pg.evaluate("""() => {
              const sel = {news:'#newsGrid > *', board:'#bdList > *', mysky:'#msGrid > *', records:'#recordsApp details'}[ (document.documentElement.dataset.screen||'') ] || '';
              const c = document.querySelector(sel);
              if (c) c.click();
            }""")
            pg.wait_for_timeout(1400)
            pg.screenshot(path=os.path.join(OUT, 'view-%s-open-390.png' % view))
        print('shot', view, 'errs', errs[:1])
        ctx.close()
    br.close()
