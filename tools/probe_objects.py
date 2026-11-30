#!/usr/bin/env python3
"""지정한 도감 천체들의 갤러리를 차례로 열어 사진 제목을 출력한다."""
import pathlib, threading, http.server, socketserver, functools, time, sys
from playwright.sync_api import sync_playwright
ROOT = pathlib.Path(__file__).resolve().parent.parent
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = socketserver.ThreadingTCPServer(('127.0.0.1', 8857), functools.partial(Q, directory=str(ROOT)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
errs = []
ids = sys.argv[1:] or ['m57', 'm27', 'm1', 'm8']
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 390, 'height': 844})
    pg.on('pageerror', lambda e: errs.append('pageerror ' + str(e)))
    pg.on('console', lambda m: errs.append('console ' + m.text) if m.type == 'error' else None)
    pg.goto('http://127.0.0.1:8857/mobile.html', wait_until='load'); pg.wait_for_timeout(1200)
    pg.evaluate("() => { location.hash = '#catalog'; }"); pg.wait_for_timeout(500)
    for oid in ids:
        pg.evaluate("() => { const m=document.getElementById('modal'); if (m) m.hidden=true; }")
        pg.evaluate("(id) => window.OneulBam.openObject(id)", oid)
        t0 = time.time()
        try:
            pg.wait_for_function("() => { const f=document.querySelector('#modalBody .sg'); return !!f && !!f.__gallery && !f.__gallery.loading; }", timeout=120000)
            items = pg.evaluate("() => document.querySelector('#modalBody .sg').__gallery.items.map(x=>x.title)")
            print(oid, round(time.time() - t0, 1), 's', len(items), items, flush=True)
        except Exception as e:
            print(oid, 'FAIL', str(e)[:80], flush=True)
    print('errs', errs[:5])
    b.close()
srv.shutdown()
