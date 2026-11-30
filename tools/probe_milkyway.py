#!/usr/bin/env python3
"""은하수 밝기 프로필 측정 — 화면 세로줄 픽셀값으로 띠의 세로 밝기 곡선을 확인합니다."""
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


JS = """(o) => {
  const st = OneulBam.state;
  const jd = st.last.jd;
  const h = Astro.equatorialToHorizontal(o.ra, o.dec, st.site.lat, st.site.lon, jd);
  LiveSky.setView(o.az == null ? h.az : o.az, o.alt == null ? h.alt : o.alt, o.fov);
  const cv = document.getElementById('liveCanvas');
  const g = cv.getContext('2d', { willReadFrequently: true });
  const W = cv.width, H = cv.height;
  const col = Math.round(W * 0.62);
  const out = [];
  for (let k = -20; k <= 20; k++) {
    const y = Math.round(H / 2 + k * H / (o.fov * 2) * 1.0);   // 화면 세로 = 시야각
    if (y < 0 || y >= H) continue;
    const d = g.getImageData(col, y, 1, 1).data;
    out.push([k, d[0], d[1], d[2]]);
  }
  return { W: W, H: H, fov: LiveSky.fov(), px: out };
}"""


def main():
    srv, root = local_server()
    ra, dec, fov = 17.759999, -28.93617, 62
    if len(sys.argv) > 3:
        ra, dec, fov = float(sys.argv[1]), float(sys.argv[2]), float(sys.argv[3])
    try:
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            ctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                                 locale='ko-KR', timezone_id='Asia/Seoul', user_agent=UA,
                                 service_workers='block', device_scale_factor=1)
            ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1'); } catch (e) {}")
            pg = ctx.new_page()
            pg.goto(root + '/mobile.html', wait_until='load')
            pg.wait_for_timeout(2300)
            pg.evaluate("""() => {
              const w = document.getElementById('bwWelcome');
              if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); w.hidden = true; w.remove(); }
              document.querySelectorAll('.bww-back').forEach(e => e.remove());
              const keep = Array.from(document.querySelectorAll('button')).find(b => /오산으로 계속/.test(b.textContent));
              if (keep) keep.click();
              if (window.__views) __views.go('live');
              OneulBam.setViewDate('2026-07-15', '22:30');
            }""")
            pg.wait_for_timeout(1000)
            r = pg.evaluate(JS, {'ra': ra, 'dec': dec, 'fov': fov})
            print('canvas', r['W'], r['H'], 'fov', r['fov'])
            for k, R, G, B in r['px']:
                lum = 0.2126 * R + 0.7152 * G + 0.0722 * B
                print('%+3d°  rgb(%3d,%3d,%3d)  lum %5.1f' % (k, R, G, B, lum))
            print('stats', pg.evaluate("() => JSON.stringify(LiveSky.mw())"))
            br.close()
    finally:
        srv.shutdown()


if __name__ == '__main__':
    main()
