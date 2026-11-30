#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🍪 우주 쿠키 서랍을 닫았다 다시 열 때 새 쿠키가 나오는지 눈으로 확인하는 진단 스크립트.

  LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu python3 tools/probe_cookie_reopen.py
"""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright


def read_drawer(pg):
    return pg.evaluate("""() => {
      const d = document.getElementById('cookieDrawer');
      const idx = document.querySelector('#ckBody .ck-idx');
      const ttl = document.querySelector('#ckBody .ck-title');
      return {open: !!(d && !d.hidden),
              idx: idx ? idx.textContent : null,
              title: ttl ? ttl.textContent : null,
              hint: (document.querySelector('#ckBody .ck-hint') || {}).textContent || null};
    }""")


def main():
    srv, base = T.local_server()
    try:
        with sync_playwright() as p:
            br = p.chromium.launch()
            ctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                                 locale='ko-KR', timezone_id='Asia/Seoul', user_agent=T.UA,
                                 service_workers='block')
            ctx.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');}catch(e){}")
            pg = ctx.new_page()
            errs = []
            pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)[:200]))
            pg.goto(base + '/mobile.html#live', wait_until='load')
            pg.wait_for_timeout(2600)
            pg.evaluate("() => { const s = document.getElementById('bwSplash'); if (s) s.remove();"
                        " const w = document.getElementById('bwWelcome'); if (w) w.remove(); }")
            print('manifest state:', pg.evaluate("() => window.SpaceUI ? 'SpaceUI ok' : 'no SpaceUI'"))
            print('lazy/total:', pg.evaluate("() => { const c = document.querySelector('#ckFoot'); return c ? c.textContent : ''; }"))

            rows = []
            for n in range(4):
                pg.eval_on_selector('#cookieFloat .cookie-float-btn', 'b => b.click()')
                pg.wait_for_timeout(1200)
                r = read_drawer(pg)
                rows.append(r)
                print('open %d:' % n, json.dumps(r, ensure_ascii=False))
                # 닫기
                pg.eval_on_selector('#cookieDrawer .sd-close', 'b => b.click()')
                pg.wait_for_timeout(350)

            # 다른 쿠키 뜯기 버튼도 확인
            pg.eval_on_selector('#cookieFloat .cookie-float-btn', 'b => b.click()')
            pg.wait_for_timeout(1000)
            pg.eval_on_selector('[data-ck="crack"]', 'b => b.click()')
            pg.wait_for_timeout(900)
            before = read_drawer(pg)
            for k in range(3):
                pg.eval_on_selector('[data-ck="again"]', 'b => b.click()')
                pg.wait_for_timeout(900)
                print('again %d:' % k, json.dumps(read_drawer(pg), ensure_ascii=False))
            print('before again:', json.dumps(before, ensure_ascii=False))
            print('errors:', errs[:3])
            ctx.close()
            br.close()
    finally:
        srv.shutdown()


if __name__ == '__main__':
    main()
