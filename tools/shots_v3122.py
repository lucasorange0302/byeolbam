#!/usr/bin/env python3
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright

SHOT = pathlib.Path('/workspace/screenshots/v3122'); SHOT.mkdir(parents=True, exist_ok=True)
BASE = 'https://parallax-kr.vercel.app'

with sync_playwright() as pw:
    br = pw.chromium.launch(args=['--no-sandbox'])
    ctx, pg, errs = T.open_page(br, BASE, 'mobile.html', '#catalog')
    pg.wait_for_timeout(3500)
    pg.evaluate("document.querySelector('#catalog').scrollIntoView()")
    pg.wait_for_timeout(500)
    pg.screenshot(path=str(SHOT / 'v3122-390-top.png'))
    pg.evaluate("document.querySelector('#catalogGrid').scrollIntoView({block:'start'})")
    pg.wait_for_timeout(400)
    pg.screenshot(path=str(SHOT / 'v3122-390-cards.png'))
    print('count', pg.evaluate("document.querySelector('#catalogCount').textContent"))
    print('page', pg.evaluate("document.querySelector('#ucPage').textContent"))
    pg.fill('#searchInput', '천칭')
    pg.wait_for_timeout(1800)
    pg.evaluate("document.querySelector('#catalog').scrollIntoView()")
    pg.wait_for_timeout(300)
    pg.screenshot(path=str(SHOT / 'v3122-390-search.png'))
    print('search', pg.evaluate("document.querySelector('#catalogCount').textContent"))
    pg.fill('#searchInput', '')
    pg.wait_for_timeout(1200)
    pg.evaluate("document.querySelector('#ucPager').scrollIntoView({block:'center'})")
    pg.wait_for_timeout(300)
    pg.screenshot(path=str(SHOT / 'v3122-390-pager.png'))
    print('errs', errs[:3])
    ctx.close()

    ctx, pg, errs = T.open_page(br, BASE, 'desktop.html', '#catalog', viewport=(1280, 800), mobile=False)
    pg.wait_for_timeout(3500)
    pg.evaluate("window.scrollTo(0, 300)")
    pg.wait_for_timeout(400)
    pg.screenshot(path=str(SHOT / 'v3122-1280-top.png'))
    print('desk', pg.evaluate("document.querySelector('#catalogCount').textContent"))
    print('desk errs', errs[:3])
    ctx.close()
    br.close()
