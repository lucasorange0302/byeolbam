#!/usr/bin/env python3
"""JS 파일의 문법 오류 줄 번호를 알려 줍니다 (script 태그로 로드)."""
import sys
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    b = pw.chromium.launch()
    pg = b.new_page()
    pg.goto('about:blank')
    for f in sys.argv[1:]:
        src = open(f, encoding='utf-8').read()
        r = pg.evaluate("""(src) => {
          return new Promise(res => {
            const s = document.createElement('script');
            s.textContent = src;
            window.__err = null;
            window.addEventListener('error', e => { window.__err = (e.lineno||0) + ':' + (e.colno||0) + ' ' + e.message; }, {once:true});
            document.head.appendChild(s);
            setTimeout(() => res(window.__err || 'OK'), 30);
          });
        }""", src)
        print(f, r)
    b.close()
