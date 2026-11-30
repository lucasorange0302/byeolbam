#!/usr/bin/env python3
"""실험(캔버스) 스크린샷 — 단원 앵커로 바로 열어 그 단원의 캔버스만 찍습니다."""
import pathlib, sys, threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = pathlib.Path('/workspace/screenshots/sims'); OUT.mkdir(parents=True, exist_ok=True)
PORT = 8819
class Q(SimpleHTTPRequestHandler):
    def log_message(self, *a): pass

vw = int(sys.argv[1]) if len(sys.argv) > 1 else 390
vh = int(sys.argv[2]) if len(sys.argv) > 2 else 844
page = 'mobile.html' if vw < 800 else 'desktop.html'
srv = ThreadingHTTPServer(('127.0.0.1', PORT), partial(Q, directory=str(ROOT)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = 'http://127.0.0.1:%d/%s' % (PORT, page)
with sync_playwright() as pw:
    b = pw.chromium.launch()
    ctx = b.new_context(viewport={'width': vw, 'height': vh}, device_scale_factor=2, has_touch=vw < 800, is_mobile=vw < 800)
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.on('console', lambda m: errs.append('console:' + m.text) if m.type == 'error' else None)
    pg.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');}catch(e){}")
    pg.goto(base + '#learn', wait_until='load'); pg.wait_for_timeout(1800)
    pg.evaluate("""() => { const fv=document.getElementById('firstVisit'); if(fv&&!fv.hidden){const k=fv.querySelector('[data-fv="keep"]'); if(k)k.click();}
      const w=document.getElementById('bwWelcome'); if(w){const x=w.querySelector('[data-bww-close]'); if(x)x.click();} }""")
    pg.wait_for_timeout(300)
    # 단원별 sim 목록
    units = []
    for lv in ['elementary', 'middle', 'high', 'fusion', 'college']:
        pg.evaluate("(lv) => { const b=document.querySelector('.learn-level[data-level=\"'+lv+'\"]'); if(b)b.click(); }", lv)
        pg.wait_for_timeout(250)
        units += pg.evaluate("""() => Array.from(document.querySelectorAll('#learnUnits .learn-unit')).map(u => ({
            id: u.id, sim: (u.querySelector('[data-sim-host]')||{}).getAttribute ? u.querySelector('[data-sim-host]').getAttribute('data-sim-host') : '',
            title: (u.querySelector('.lu-title')||{}).textContent }))""")
    seen = {}
    for u in units:
        if not u['sim']:
            continue
        seen.setdefault(u['sim'], u['id'])
        pg.goto(base + '?lu=' + u['id'] + '#learn', wait_until='load')
        pg.wait_for_timeout(1500)
        el = pg.query_selector('#' + u['id'] + ' .sim')
        if not el:
            print('missing', u['id']); continue
        el.scroll_into_view_if_needed(); pg.wait_for_timeout(300)
        p = OUT / ('sim-%s-%d.png' % (u['sim'], vw))
        el.screenshot(path=str(p)); print('shot', u['id'], u['sim'], p)
    print('errors', errs[:6])
    b.close()
srv.shutdown()
