#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""전 화면 글자 덤프 — 문구 검토용 (v3.125 오후 5시 점검)"""
import os
import sys
import pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright

BASE = (sys.argv[1] if len(sys.argv) > 1 else 'https://parallax-kr.vercel.app').rstrip('/')
OUT = '/workspace/tmp/v3125_text'
os.makedirs(OUT, exist_ok=True)
VIEWS = ['today', 'live', 'skymap', 'catalog', 'lab', 'guide', 'sites', 'plan',
         'mysky', 'board', 'calendar', 'science', 'learn', 'records', 'news', 'manual', 'mypage']
DISMISS = """() => {
  ['bwSplash','bwWelcome'].forEach(id => { const e = document.getElementById(id); if (e && e.parentNode) e.remove(); });
  const ck = document.querySelector('.cookie-float, #cookieFloat'); if (ck) ck.style.display = 'none';
}"""

with sync_playwright() as pw:
    br = pw.chromium.launch(args=['--no-sandbox'])
    ctx, pg, errs = T.open_page(br, BASE, 'mobile.html', '#today', viewport=(390, 844))
    for v in VIEWS:
        pg.evaluate("v => { location.hash = '#' + v; }", v)
        pg.wait_for_timeout(1600)
        pg.evaluate(DISMISS)
        t = pg.evaluate("v => { const s = document.querySelector('[data-view=\"' + v + '\"]') || document.getElementById(v); return s ? s.innerText : '(없음)'; }", v)
        open(os.path.join(OUT, v + '.txt'), 'w', encoding='utf-8').write(t)
        print(v, len(t))
    ctx.close()
    br.close()
