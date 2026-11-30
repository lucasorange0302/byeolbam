#!/usr/bin/env python3
"""최종 대표 스크린샷 — 학습관 화면·도해·레드라이트."""
import pathlib, sys, threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = pathlib.Path('/workspace/screenshots/final'); OUT.mkdir(parents=True, exist_ok=True)
PORT = 8859
class Q(SimpleHTTPRequestHandler):
    def log_message(self, *a): pass

def dismiss(pg):
    pg.evaluate("""() => {
      const fv = document.getElementById('firstVisit');
      if (fv && !fv.hidden) { const k = fv.querySelector('[data-fv="keep"]'); if (k) k.click(); }
      const w = document.getElementById('bwWelcome'); if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); }
      document.querySelectorAll('.modal, [role="dialog"]').forEach(m => { const c = m.querySelector('[data-close], .m-close'); if (c) c.click(); });
    }""")

srv = ThreadingHTTPServer(('127.0.0.1', PORT), partial(Q, directory=str(ROOT)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
with sync_playwright() as pw:
    b = pw.chromium.launch()
    for (vw, vh, page, tag) in [(390, 844, 'mobile.html', 'm'), (1280, 800, 'desktop.html', 'd')]:
        ctx = b.new_context(viewport={'width': vw, 'height': vh}, device_scale_factor=2)
        pg = ctx.new_page()
        pg.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');}catch(e){}")
        pg.goto('http://127.0.0.1:%d/%s#learn' % (PORT, page), wait_until='load')
        pg.wait_for_timeout(2000); dismiss(pg); pg.wait_for_timeout(400)
        pg.screenshot(path=str(OUT / ('learn-top-%s.png' % tag)))
        for uid, name in [('lu-middle-1', 'sky4'), ('lu-middle-3', 'moonmid'), ('lu-high-9', 'cmb')]:
            pg.goto('http://127.0.0.1:%d/%s?lu=%s#learn' % (PORT, page, uid), wait_until='load')
            pg.wait_for_timeout(1600); dismiss(pg); pg.wait_for_timeout(500)
            el = pg.query_selector('#' + uid)
            if el:
                el.scroll_into_view_if_needed(); pg.wait_for_timeout(300)
                el.screenshot(path=str(OUT / ('unit-%s-%s.png' % (name, tag))))
                print('shot', name, tag)
        # 레드라이트 + 검색
        pg.goto('http://127.0.0.1:%d/%s?lu=lu-middle-1#learn' % (PORT, page), wait_until='load')
        pg.wait_for_timeout(1500); dismiss(pg)
        pg.evaluate("() => { document.body.classList.add('red'); document.documentElement.setAttribute('data-redlight','1'); window.dispatchEvent(new Event('resize')); }")
        pg.wait_for_timeout(700)
        el = pg.query_selector('#lu-middle-1')
        if el:
            el.scroll_into_view_if_needed(); pg.wait_for_timeout(200)
            el.screenshot(path=str(OUT / ('unit-sky4-red-%s.png' % tag)))
        ctx.close()
    b.close()
srv.shutdown()
print('done')
