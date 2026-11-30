#!/usr/bin/env python3
"""학습관 화면·도해 스크린샷 — 단원과 그림을 각각 찍습니다."""
import os, pathlib, sys, threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = pathlib.Path('/workspace/screenshots/learn')
OUT.mkdir(parents=True, exist_ok=True)
PORT = 8797


class Q(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def main():
    vw = int(sys.argv[1]) if len(sys.argv) > 1 else 390
    vh = int(sys.argv[2]) if len(sys.argv) > 2 else 844
    page = 'mobile.html' if vw < 800 else 'desktop.html'
    targets = sys.argv[3:] or ['middle']
    srv = ThreadingHTTPServer(('127.0.0.1', PORT), partial(Q, directory=str(ROOT)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        ctx = b.new_context(viewport={'width': vw, 'height': vh}, device_scale_factor=2,
                            has_touch=vw < 800, is_mobile=vw < 800)
        pg = ctx.new_page()
        errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.on('console', lambda m: errs.append('console:' + m.text) if m.type == 'error' else None)
        pg.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');}catch(e){}")
        pg.goto('http://127.0.0.1:%d/%s#learn' % (PORT, page), wait_until='load')
        pg.wait_for_timeout(2200)
        pg.evaluate("""() => {
          const fv = document.getElementById('firstVisit');
          if (fv && !fv.hidden) { const k = fv.querySelector('[data-fv="keep"]'); if (k) k.click(); }
          const w = document.getElementById('bwWelcome'); if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); }
        }""")
        pg.wait_for_timeout(300)
        for lv in targets:
            pg.evaluate("(lv) => { const b = document.querySelector('.learn-level[data-level=\"' + lv + '\"]'); if (b) b.click(); }", lv)
            pg.wait_for_timeout(300)
            # 도해가 있는 단원을 펼쳐 그림만 찍습니다
            n = pg.evaluate("() => document.querySelectorAll('#learnUnits .learn-unit').length")
            for i in range(n):
                opened = pg.evaluate("""(i) => {
                  const u = document.querySelectorAll('#learnUnits .learn-unit')[i];
                  const head = u.querySelector('.learn-unit-head');
                  if (head.getAttribute('aria-expanded') === 'false') head.click();
                  const has = u.querySelectorAll('.lu-figure, .lu-fig-grid').length;
                  return {id: u.id, fig: has};
                }""", i)
                if not opened['fig']:
                    continue
                pg.wait_for_timeout(400)
                figs = pg.query_selector_all('#%s .lu-figure, #%s .lu-fig-grid' % (opened['id'], opened['id']))
                for j, f in enumerate(figs):
                    try:
                        f.scroll_into_view_if_needed()
                        pg.wait_for_timeout(120)
                        key = f.get_attribute('data-fig-key') or ('fig%d' % j)
                        p = OUT / ('fig-%s-%d.png' % (key, vw))
                        f.screenshot(path=str(p))
                        print('shot', p)
                    except Exception as e:
                        print('fail', opened['id'], j, e)
                # 단원 전체
                el = pg.query_selector('#' + opened['id'])
                if el:
                    el.scroll_into_view_if_needed()
                    pg.wait_for_timeout(120)
                    p = OUT / ('unit-%s-%d.png' % (opened['id'], vw))
                    el.screenshot(path=str(p))
                    print('shot', p)
        print('errors', errs[:5])
        b.close()
    srv.shutdown()


if __name__ == '__main__':
    main()
