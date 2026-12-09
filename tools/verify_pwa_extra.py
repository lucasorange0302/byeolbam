#!/usr/bin/env python3
"""라이브 사이트 추가 확인: 설치 가능성(CDP), 데스크톱판, 단일 파일판.

    python3 tools/verify_pwa_extra.py https://parallax-kr.vercel.app/
"""
import json
import sys

from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'https://parallax-kr.vercel.app/'
out = {}

with sync_playwright() as p:
    browser = p.chromium.launch()

    # 1) Chrome 설치 가능성 검사(CDP)
    ctx = browser.new_context(viewport={'width': 390, 'height': 844}, locale='ko-KR')
    page = ctx.new_page()
    page.goto(URL, wait_until='load', timeout=60000)
    page.wait_for_timeout(3000)
    cdp = ctx.new_cdp_session(page)
    try:
        errs = cdp.send('Page.getInstallabilityErrors')
        out['installability'] = errs
    except Exception as e:  # noqa: BLE001
        out['installability'] = {'error': str(e)[:200]}
    try:
        man = cdp.send('Page.getAppManifest')
        out['appManifest'] = {'url': man.get('url'), 'errors': man.get('errors'),
                              'parsed': {k: man.get('parsed', {}).get(k) for k in
                                         ('name', 'short_name', 'start_url', 'display', 'theme_color')}}
    except Exception as e:  # noqa: BLE001
        out['appManifest'] = {'error': str(e)[:200]}
    ctx.close()

    # 2) 데스크톱판(1280)
    ctx = browser.new_context(viewport={'width': 1280, 'height': 900}, locale='ko-KR')
    page = ctx.new_page()
    errs = []
    page.on('console', lambda m: errs.append(m.type + ': ' + m.text[:160]) if m.type == 'error' else None)
    page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)[:160]))
    page.goto(URL, wait_until='load', timeout=60000)
    page.wait_for_timeout(2500)
    out['desktop'] = page.evaluate("""() => ({
        url: location.href, layout: document.documentElement.getAttribute('data-layout'),
        manifest: !!document.querySelector('link[rel=manifest]'),
        install: (document.getElementById('pwaInstallLabel')||{}).textContent,
        planets: document.querySelectorAll('#planetTable tbody tr').length,
        sw: !!navigator.serviceWorker.controller
    })""")
    out['desktop']['errors'] = errs
    page.screenshot(path='/workspace/work/pwa-7-desktop.png', clip={'x': 0, 'y': 0, 'width': 1280, 'height': 700})
    ctx.close()

    # 3) 단일 파일판
    ctx = browser.new_context(viewport={'width': 390, 'height': 844}, locale='ko-KR')
    page = ctx.new_page()
    errs2 = []
    page.on('console', lambda m: errs2.append(m.type + ': ' + m.text[:160]) if m.type == 'error' else None)
    page.on('pageerror', lambda e: errs2.append('pageerror: ' + str(e)[:160]))
    page.goto(URL.rstrip('/') + '/별너울지도.html', wait_until='load', timeout=60000)
    page.wait_for_timeout(2500)
    out['bundle'] = page.evaluate("""() => ({
        title: document.title, planets: document.querySelectorAll('#planetTable tbody tr').length,
        score: (document.getElementById('heroScoreNum')||{}).textContent,
        install: (document.getElementById('pwaInstallLabel')||{}).textContent,
        sw: 'serviceWorker' in navigator && !!navigator.serviceWorker.controller
    })""")
    out['bundle']['errors'] = errs2
    ctx.close()
    browser.close()

print(json.dumps(out, ensure_ascii=False, indent=2))
