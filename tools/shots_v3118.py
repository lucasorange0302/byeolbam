#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""📸 v3.118 — 주요 화면 다중 기기 스크린샷(점검용). 실서버/로컬 아무 주소나 받습니다.

  LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \
    python3 tools/shots_v3118.py https://parallax-kr.vercel.app
"""
import pathlib
import sys

from playwright.sync_api import sync_playwright

BASE = (sys.argv[1] if len(sys.argv) > 1 else 'https://parallax-kr.vercel.app').rstrip('/')
OUT = pathlib.Path('/workspace/screenshots/v3118')
OUT.mkdir(parents=True, exist_ok=True)
UA_IPHONE = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
             '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
UA_IPAD = ('Mozilla/5.0 (iPad; CPU OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
           '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')

DISMISS = """() => {
  ['bwSplash','bwWelcome'].forEach(id => { const e = document.getElementById(id); if (e && e.parentNode) e.remove(); });
  document.querySelectorAll('.bww-back').forEach(e => e.remove());
  const ck = document.getElementById('cookieFloat'); if (ck) ck.style.display = 'none';
}"""

SHOTS = [
    ('ph360-today', 360, 800, True, UA_IPHONE, '#today'),
    ('ph390-catalog', 390, 844, True, UA_IPHONE, '#catalog'),
    ('ph390-manual', 390, 844, True, UA_IPHONE, '#manual'),
    ('ph390-live', 390, 844, True, UA_IPHONE, '#live'),
    ('tab768-manual', 768, 1024, True, UA_IPAD, '#manual'),
    ('tab768-learn', 768, 1024, True, UA_IPAD, '#learn'),
    ('desk1280-today', 1280, 800, False, None, '#today'),
    ('desk1280-live', 1280, 800, False, None, '#live'),
    ('desk1024-sites', 1024, 768, True, UA_IPAD, '#sites'),
]

with sync_playwright() as pw:
    br = pw.chromium.launch()
    for name, w, h, mobile, ua, hash_ in SHOTS:
        ctx = br.new_context(viewport={'width': w, 'height': h}, device_scale_factor=1,
                             is_mobile=mobile, has_touch=mobile, user_agent=ua)
        pg = ctx.new_page()
        pg.goto(BASE + '/index.html' + hash_, wait_until='domcontentloaded')
        pg.wait_for_timeout(2600)
        pg.evaluate(DISMISS)
        pg.wait_for_timeout(400)
        path = OUT / (name + '.png')
        pg.screenshot(path=str(path), full_page=False)
        print(path)
        ctx.close()
    br.close()
