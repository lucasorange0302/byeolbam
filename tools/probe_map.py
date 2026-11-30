#!/usr/bin/env python3
"""은하수 밝기 지도 — 캔버스를 격자로 줄여 휘도 분포를 확인합니다(띠 모양·밝기 진단)."""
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


fovDeg = 62

JS = """(o) => {
  const fovDeg = o.fov;
  const st = OneulBam.state;
  const jd = st.last.jd;
  const h = Astro.equatorialToHorizontal(o.ra, o.dec, st.site.lat, st.site.lon, jd);
  LiveSky.setView(o.az == null ? h.az : o.az, o.alt == null ? h.alt : o.alt, o.fov);
  const cv = document.getElementById('liveCanvas');
  const g = cv.getContext('2d', { willReadFrequently: true });
  const W = cv.width, H = cv.height;
  const img = g.getImageData(0, 0, W, H).data;
  // 각 칸의 은하위도 |b| — 띠가 실제로 어디에 있어야 하는지 함께 찍습니다.
  const basis = LiveSky.basis();
  const fov = fovDeg * Math.PI / 180;
  const kS = (cv.clientHeight / 2) / Math.tan(fov / 4);
  const CX = 16, CY = 24;
  const toVec = (x, y) => {
    const u = (x - cv.clientWidth / 2) / kS, w = (cv.clientHeight / 2 - y) / kS;
    const t = u * u + w * w;
    const dx = 2 * u / (1 + t), dy = (1 - t) / (1 + t), dz = 2 * w / (1 + t);
    // 카메라 기준틀 → 적도: M 의 전치(직교행렬)
    const R = basis.right, F = basis.fwd, U = basis.up;
    return [R[0] * dx + F[0] * dy + U[0] * dz,
            R[1] * dx + F[1] * dy + U[1] * dz,
            R[2] * dx + F[2] * dy + U[2] * dz];
  };
  const RAD = Math.PI / 180;
  const eqv = (ra, dec) => [Math.cos(dec*RAD)*Math.cos(ra*RAD), Math.cos(dec*RAD)*Math.sin(ra*RAD), Math.sin(dec*RAD)];
  const GXv = eqv(266.40499, -28.93617), GZv = eqv(192.85948, 27.12825);
  // 은하 북극을 지평 좌표로 (basis 는 지평 기준틀입니다)
  const lstR = Astro.lstHours(jd, st.site.lon) * 15 * RAD;
  const cl0 = Math.cos(lstR), sl0 = Math.sin(lstR);
  const pp = st.site.lat * RAD, sp0 = Math.sin(pp), cp0 = Math.cos(pp);
  const Hrow = (v) => [ -sl0 * v[0] + cl0 * v[1],
                        -sp0 * cl0 * v[0] - sp0 * sl0 * v[1] + cp0 * v[2],
                        cp0 * cl0 * v[0] + cp0 * sl0 * v[1] + sp0 * v[2] ];
  const GZh = Hrow(GZv), GXh = Hrow(GXv);
  const grid = [], bgrid = [];
  let all = 0, allN = 0;
  for (let cy = 0; cy < CY; cy++) {
    const row = [];
    for (let cxi = 0; cxi < CX; cxi++) {
      let sum = 0, n = 0;
      const x0 = Math.floor(cxi * W / CX), x1 = Math.floor((cxi + 1) * W / CX);
      const y0 = Math.floor(cy * H / CY), y1 = Math.floor((cy + 1) * H / CY);
      for (let y = y0; y < y1; y += 2) {
        for (let x = x0; x < x1; x += 2) {
          const i = (y * W + x) * 4;
          sum += 0.2126 * img[i] + 0.7152 * img[i + 1] + 0.0722 * img[i + 2];
          n++;
        }
      }
      const vv = toVec((x0 + x1) / 2 / (W / cv.clientWidth), (y0 + y1) / 2 / (H / cv.clientHeight));
      const bb = Math.abs(Math.asin(Math.max(-1, Math.min(1, vv[0]*GZh[0]+vv[1]*GZh[1]+vv[2]*GZh[2]))) * 180 / Math.PI);
      const gg = Math.atan2(vv[0]*GXh[0]+vv[1]*GXh[1]+vv[2]*GXh[2], vv[0]*GZh[0]+vv[1]*GZh[1]+vv[2]*GZh[2]);
      row.push(+(sum / n).toFixed(1));
      bgrid[cy] = bgrid[cy] || [];
      bgrid[cy].push(Math.round(bb));
      all += sum; allN += n;
    }
    grid.push(row);
  }
  const c = toVec(cv.clientWidth / 2, cv.clientHeight / 2);
  const cb = Math.asin(Math.max(-1, Math.min(1, c[0]*GZh[0]+c[1]*GZh[1]+c[2]*GZh[2]))) / RAD;
  return { W: W, H: H, fov: LiveSky.fov(), grid: grid, bgrid: bgrid,
           centerB: +cb.toFixed(2), GZh: GZh, mean: +(all / allN).toFixed(1) };
}"""


def main():
    srv, root = local_server()
    global fovDeg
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
            print('canvas', r['W'], r['H'], 'fov', r['fov'], 'mean lum', r['mean'], 'centerB', r['centerB'], 'GZh', r['GZh'])
            ramp = ' .:-=+*#%@'
            hi = max(max(row) for row in r['grid'])
            for row in r['grid']:
                line = ''.join(ramp[min(9, int(v / max(1e-6, hi) * 9.99))] for v in row)
                print('%5.1f |%s|' % (max(row), line))
            print('--- |b| (은하위도, 도)')
            for row in r['bgrid']:
                print(' '.join('%3d' % v for v in row))
            # 칸별 (|b|, lum) 를 모아 1도 구간 평균 — 띠의 세로 밝기 곡선
            import collections
            bins = collections.defaultdict(list)
            for gy in range(len(r['grid'])):
                for gx in range(len(r['grid'][gy])):
                    bins[r['bgrid'][gy][gx]].append(r['grid'][gy][gx])
            print('--- |b| → 평균 휘도 (칸 수)')
            for b in sorted(bins):
                v = bins[b]
                print('  b=%2d  lum %5.1f  (n=%d)' % (b, sum(v) / len(v), len(v)))
            print('--- lum')
            for row in r['grid']:
                print(' '.join('%4.0f' % v for v in row))
            print('stats', pg.evaluate("() => JSON.stringify(LiveSky.mw())"))
            br.close()
    finally:
        srv.shutdown()


if __name__ == '__main__':
    main()
