#!/usr/bin/env python3
"""달·행성·별 크기 비율 — 눈으로 확인하는 스크린샷."""
import functools, http.server, pathlib, socketserver, threading, urllib.parse
from playwright.sync_api import sync_playwright

BASE = pathlib.Path(__file__).resolve().parent.parent
OUT = pathlib.Path('/workspace/tmp/shots/bodies')
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')


class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass


def local_server():
    h = functools.partial(Q, directory=str(BASE))
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, 'http://127.0.0.1:%d' % srv.server_address[1]


OPEN = """() => {
  const w = document.getElementById('bwWelcome');
  if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); w.hidden = true; w.remove(); }
  document.querySelectorAll('.bww-back').forEach(e => e.remove());
  const keep = Array.from(document.querySelectorAll('button')).find(b => /오산으로 계속/.test(b.textContent));
  if (keep) keep.click();
  const sp = document.getElementById('bwSplash'); if (sp) sp.remove();
  if (window.__views) __views.go('live');
}"""


def main():
    srv, root = local_server()
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        ctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                             locale='ko-KR', timezone_id='Asia/Seoul', user_agent=UA,
                             service_workers='block', device_scale_factor=2)
        ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1'); } catch (e) {}")
        pg = ctx.new_page()
        pg.goto(urllib.parse.urljoin(root, 'mobile.html'), wait_until='load')
        pg.wait_for_timeout(3800)
        pg.evaluate(OPEN)
        pg.wait_for_timeout(500)
        pg.evaluate("() => OneulBam.setViewDate('2026-11-29', '23:10')")
        pg.wait_for_timeout(700)
        for name, js in [
            ('moon-10', "(() => { const c = OneulBam.state.last; LiveSky.setView(c.moonHor.az, Math.max(4, c.moonHor.alt), 10); })()"),
            ('moon-25', "(() => { const c = OneulBam.state.last; LiveSky.setView(c.moonHor.az, Math.max(4, c.moonHor.alt), 25); })()"),
            ('moon-3', "(() => { const c = OneulBam.state.last; LiveSky.setView(c.moonHor.az, Math.max(4, c.moonHor.alt), 3); })()"),
            ('planet-10', "(() => { const c = OneulBam.state.last; const up = (c.planets||[]).slice().sort((a,b)=>b.hor.alt-a.hor.alt)[0]; LiveSky.setView(up.hor.az, up.hor.alt, 10); })()"),
            ('planet-3', "(() => { const c = OneulBam.state.last; const up = (c.planets||[]).slice().sort((a,b)=>b.hor.alt-a.hor.alt)[0]; LiveSky.setView(up.hor.az, up.hor.alt, 3); })()"),
            ('planet-62', "(() => { const c = OneulBam.state.last; const up = (c.planets||[]).slice().sort((a,b)=>b.hor.alt-a.hor.alt)[0]; LiveSky.setView(up.hor.az, up.hor.alt, 62); })()"),
            ('polaris-62', "(() => { const c = OneulBam.state.last; LiveSky.setView(0, 37.2, 62); })()"),
            ('polaris-10', "(() => { const c = OneulBam.state.last; LiveSky.setView(0, 37.2, 10); })()"),
        ]:
            pg.evaluate(js)
            pg.wait_for_timeout(420)
            p = OUT / (name + '.png')
            pg.screenshot(path=str(p))
            print('saved', p)
        br.close()
    srv.shutdown()


if __name__ == '__main__':
    main()
