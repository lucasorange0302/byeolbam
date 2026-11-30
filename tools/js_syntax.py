#!/usr/bin/env python3
"""JS 문법 검사 — 브라우저 엔진으로 new Function() 파싱만 확인합니다."""
import sys
from playwright.sync_api import sync_playwright

files = sys.argv[1:]
with sync_playwright() as pw:
    b = pw.chromium.launch()
    pg = b.new_page()
    pg.goto('about:blank')
    bad = 0
    for f in files:
        src = open(f, encoding='utf-8').read()
        r = pg.evaluate("""(src) => { try { new Function(src); return 'OK'; } catch(e) { return 'ERR: ' + e.message; } }""", src)
        if r != 'OK':
            bad += 1
        print(f, r)
    b.close()
    sys.exit(1 if bad else 0)
