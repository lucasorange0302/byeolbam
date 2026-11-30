#!/usr/bin/env python3
"""별너울 학습관·뉴스·지연 로딩 점검 (playwright)"""
import asyncio, json, sys, time, os
from playwright.async_api import async_playwright

BASE = os.environ.get('BASE_URL', 'http://127.0.0.1:8765/index.html')
SHOTS = os.path.join(os.path.dirname(__file__), '..', '..', 'tmp', 'shots')
os.makedirs(SHOTS, exist_ok=True)


async def collect(page, bag):
    page.on('console', lambda m: bag['console'].append((m.type, m.text)) if m.type in ('error', 'warning') else None)
    page.on('pageerror', lambda e: bag['pageerror'].append(str(e)))
    page.on('requestfailed', lambda r: bag['failed'].append((r.url, r.failure)))
    page.on('response', lambda r: bag['bad'].append((r.status, r.url)) if r.status >= 400 else None)


async def main():
    bag = {'console': [], 'pageerror': [], 'failed': [], 'bad': []}
    async with async_playwright() as p:
        b = await p.chromium.launch()
        page = await b.new_page(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        await collect(page, bag)
        await page.goto(BASE, wait_until='load')
        await page.wait_for_timeout(1500)
        print('title', await page.title())
        print('sections', await page.eval_on_selector_all('main > section[data-view]', 'els => els.map(e=>e.getAttribute("data-view"))'))

        # 학습관
        await page.evaluate("location.hash = '#learn'")
        await page.wait_for_timeout(900)
        print('learn visible', await page.is_visible('#learn'))
        print('learn units', await page.eval_on_selector_all('.learn-unit', 'e=>e.length'))
        print('sim canvases', await page.eval_on_selector_all('.sim canvas', 'e=>e.length'))
        shot = os.path.join(SHOTS, 'learn-mobile.png')
        await page.screenshot(path=shot, full_page=False)
        print('shot', shot)
        print('console', bag['console'][:10])
        print('pageerror', bag['pageerror'][:10])
        print('bad', bag['bad'][:10])
        print('failed', bag['failed'][:10])
        await b.close()

asyncio.run(main())
