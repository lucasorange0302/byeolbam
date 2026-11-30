#!/usr/bin/env python3
"""은하수 프레임 비용 측정 — 낮(은하수 없음) / 밤 넓게 / 밤 확대 를 비교합니다."""
import functools
import http.server
import pathlib
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

BASE = pathlib.Path(__file__).resolve().parent.parent
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')


class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def local_server():
    handler = functools.partial(Q, directory=str(BASE))
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, 'http://127.0.0.1:%d' % srv.server_address[1]


BENCH = """async (o) => {
  const t = [];
  for (let i = 0; i < 40; i++) {
    const st = LiveSky.state();
    const t0 = performance.now();
    LiveSky.setView(st.az + 1.7, 34, o.fov);
    t.push(performance.now() - t0);
  }
  t.sort((a, b) => a - b);
  return { p50: +t[20].toFixed(2), p90: +t[36].toFixed(2), min: +t[0].toFixed(2),\n           mw: LiveSky.mw().last };
}"""


def main():
    srv, root = local_server()
    try:
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            ctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                                 locale='ko-KR', timezone_id='Asia/Seoul', user_agent=UA,
                                 service_workers='block', device_scale_factor=2)
            ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1'); } catch (e) {}")
            pg = ctx.new_page()
            pg.goto(root + '/mobile.html', wait_until='load')
            pg.wait_for_timeout(2400)
            pg.evaluate("""() => {
              const w = document.getElementById('bwWelcome');
              if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); w.hidden = true; w.remove(); }
              document.querySelectorAll('.bww-back').forEach(e => e.remove());
              const keep = Array.from(document.querySelectorAll('button')).find(b => /오산으로 계속/.test(b.textContent));
              if (keep) keep.click();
              if (window.__views) __views.go('live');
            }""")
            pg.wait_for_timeout(800)

            def run(label, date, time, fov):
                pg.evaluate("(a) => OneulBam.setViewDate(a[0], a[1])", [date, time])
                pg.wait_for_timeout(700)
                pg.evaluate("(f) => LiveSky.setView(177, 24, f)", fov)
                pg.wait_for_timeout(400)
                r = pg.evaluate(BENCH, {'fov': fov})
                print('%-22s fov %5.1f  p50 %5.2f ms  p90 %5.2f  min %5.2f  mw %s' % (
                    label, fov, r['p50'], r['p90'], r['min'], r['mw']))

            run('낮 12:00 (은하수 없음)', '2026-07-15', '12:00', 62)
            run('밤 넓게', '2026-07-15', '22:30', 62)
            run('밤 45도', '2026-07-15', '22:30', 45)
            run('밤 20도', '2026-07-15', '22:30', 20)
            run('밤 100도', '2026-07-15', '22:30', 100)
            br.close()
    finally:
        srv.shutdown()


if __name__ == '__main__':
    main()
