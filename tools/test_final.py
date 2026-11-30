#!/usr/bin/env python3
"""마무리 점검 — 단일 파일판·라우터·라이브 조작 시트·센서 칩·가로 넘침·지역 선택 유지."""
import pathlib, threading, http.server, socketserver, functools
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = pathlib.Path('/workspace/tmp/shots')
PORT = 8814


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


socketserver.ThreadingTCPServer.allow_reuse_address = True
srv = socketserver.ThreadingTCPServer(('127.0.0.1', PORT), functools.partial(Quiet, directory=str(ROOT)))
srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start()

errs = []
with sync_playwright() as p:
    b = p.chromium.launch()

    # 1) 단일 파일판
    ctx = b.new_context(viewport={'width': 1280, 'height': 900})
    pg = ctx.new_page()
    pg.on('console', lambda m: errs.append('single:' + m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errs.append('single-pageerror: ' + str(e)))
    pg.goto(f'http://127.0.0.1:{PORT}/별너울지도.html')
    pg.wait_for_timeout(1200)
    pg.evaluate("(id) => window.OneulBam.openObject(id)", 'm42')
    pg.wait_for_function("() => { const f=document.querySelector('#modalBody .sg'); return f && f.__gallery && !f.__gallery.loading; }", timeout=60000)
    print('단일 파일판 M42 사진:', pg.evaluate("() => document.querySelector('#modalBody .sg').__gallery.items.length"))
    print('단일 파일판 가로 넘침:', pg.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth"))
    ctx.close()

    # 2) 라우터 — 폰 UA
    ctx2 = b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                         user_agent='Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
                                    '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
    pg2 = ctx2.new_page()
    pg2.on('pageerror', lambda e: errs.append('router-pageerror: ' + str(e)))
    pg2.goto(f'http://127.0.0.1:{PORT}/index.html')
    pg2.wait_for_timeout(1500)
    print('라우터 →', pg2.url)
    print('헤더 높이:', pg2.evaluate("() => Math.round(document.querySelector('.site-header').getBoundingClientRect().height)"))

    # 3) 라이브 조작 시트·센서
    pg2.evaluate("() => { location.hash='#live'; }")
    pg2.wait_for_timeout(800)
    pg2.click('#liveToolsBtn')
    pg2.wait_for_timeout(500)
    print('조작 시트:', pg2.evaluate("""() => {
      const p = document.querySelector('#live .live-panel');
      const c = document.getElementById('liveControls');
      const r = c.getBoundingClientRect();
      return {open: p.classList.contains('is-controls-open'), display: getComputedStyle(c).display,
              top: Math.round(r.top), bottom: Math.round(r.bottom), vh: innerHeight,
              pad: !!document.querySelector('.live-pad'), sliders: document.querySelectorAll('.live-sliders input').length,
              sensor: !!document.getElementById('liveSensorBtn'), chip: !!document.getElementById('liveSensorChip')};
    }"""))
    pg2.screenshot(path=str(OUT / 'm390-controls.png'))
    pg2.click('#liveControlsClose')
    pg2.wait_for_timeout(300)
    print('조작 시트 닫힘:', pg2.evaluate("() => !document.querySelector('#live .live-panel').classList.contains('is-controls-open')"))

    # 4) 각 화면 가로 넘침
    for view in ['today', 'skymap', 'live', 'catalog']:
        pg2.evaluate("(v) => { location.hash='#'+v; }", view)
        pg2.wait_for_timeout(700)
        over = pg2.evaluate("""() => {
          const w = document.documentElement.clientWidth;
          const bad = [];
          document.querySelectorAll('main section.is-active *').forEach(el => {
            const r = el.getBoundingClientRect();
            if (r.width > 1 && r.right > w + 1) {
              const cs = getComputedStyle(el);
              if (cs.position === 'fixed') return;
              bad.push((el.id || el.className || el.tagName).toString().slice(0, 40));
            }
          });
          return {scrollW: document.documentElement.scrollWidth, clientW: w, bad: bad.slice(0, 6)};
        }""")
        print('  화면', view, over)

    # 5) 지역 선택 유지(새로고침)
    pg2.evaluate("() => { location.hash='#today'; }")
    pg2.wait_for_timeout(600)
    pg2.select_option('#provinceSelect', 'p:gangwon')
    pg2.wait_for_timeout(500)
    pg2.select_option('#districtSelect', 'd:인제군')
    pg2.wait_for_timeout(700)
    pg2.reload()
    pg2.wait_for_timeout(1500)
    pg2.evaluate("() => { location.hash='#today'; }")
    pg2.wait_for_timeout(700)
    print('새로고침 후:', pg2.evaluate("""() => ({
        site: window.OneulBam.state.site,
        prov: document.getElementById('provinceSelect').value,
        dist: document.getElementById('districtSelect').value,
        card: document.getElementById('summaryPlace').textContent })"""))
    pg2.screenshot(path=str(OUT / 'm390-final.png'))
    ctx2.close()
    b.close()
srv.shutdown()
print('오류:', errs[:8])
