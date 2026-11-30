#!/usr/bin/env python3
import threading, pathlib, sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from playwright.sync_api import sync_playwright
ROOT = pathlib.Path(__file__).resolve().parent.parent
class Q(SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = ThreadingHTTPServer(('127.0.0.1', 8801), partial(Q, directory=str(ROOT)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
with sync_playwright() as pw:
    b = pw.chromium.launch()
    pg = b.new_page(viewport={'width': 390, 'height': 844})
    pg.goto('http://127.0.0.1:8801/mobile.html#learn', wait_until='load')
    pg.wait_for_timeout(1500)
    print(pg.evaluate("() => window.LearnFigs ? window.LearnFigs.keys.join(',') : 'none'"))
    print(pg.evaluate("() => { const el = document.querySelector('[data-fig-key=\"sky-motion\"]'); return el ? el.querySelector('text').textContent : 'no fig'; }"))
    pg.goto('http://127.0.0.1:8801/mobile.html?lu=lu-middle-1#learn', wait_until='load')
    pg.wait_for_timeout(1800)
    print(pg.evaluate("() => { const el = document.querySelector('[data-fig-key=\"sky-motion\"] text'); return el ? el.textContent : 'no fig'; }"))
    print(pg.evaluate("() => (document.querySelector('.learn-unit.is-open')||{}).id"))
    b.close()
srv.shutdown()
