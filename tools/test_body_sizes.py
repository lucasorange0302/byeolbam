#!/usr/bin/env python3
"""🌙 천체 겉보기 크기 비율 — 달·해 vs 행성·별 (2026-11-29)

사용자 제보: "목성이라든지 폴라리스라든지 다 비율 맞춰줘 달보다도 크네"
  · 확대(10°·3°·1°)하면 달·해는 실제 각지름(0.52°·0.53°) 비례로 커져야 합니다.
  · 행성(수십 각초)·별(점광원)은 **언제나 달 원반보다 작아야** 합니다.

  python3 tools/test_body_sizes.py            # 로컬
"""
import functools, http.server, json, pathlib, socketserver, sys, threading, urllib.parse
from playwright.sync_api import sync_playwright

BASE = pathlib.Path(__file__).resolve().parent.parent
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
FAILS, PASSES = [], []


def check(name, ok, detail=''):
    (PASSES if ok else FAILS).append(name)
    print(('PASS ' if ok else 'FAIL ') + name + (('  · ' + str(detail)) if detail != '' else ''))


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
  const sp = document.getElementById('bwSplash');
  if (sp) sp.remove();
  if (window.__views) __views.go('live');
}"""

AIM = """(o) => {
  const st = OneulBam.state;
  const h = Astro.equatorialToHorizontal(o.ra, o.dec, st.site.lat, st.site.lon, st.last.jd);
  LiveSky.setView(o.az == null ? h.az : o.az, o.alt == null ? h.alt : o.alt, o.fov);
  return { alt: h.alt, az: h.az };
}"""


def main():
    if len(sys.argv) > 1:
        srv, root = None, sys.argv[1]
    else:
        srv, root = local_server()
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        ctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                             locale='ko-KR', timezone_id='Asia/Seoul', user_agent=UA,
                             service_workers='block')
        ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1'); } catch (e) {}")
        pg = ctx.new_page()
        errs = []
        pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        pg.on('console', lambda m: errs.append('console: ' + m.text)
              if m.type == 'error' and not m.text.startswith('Failed to load resource') else None)
        pg.goto(urllib.parse.urljoin(root, 'mobile.html'), wait_until='load')
        pg.wait_for_timeout(3800)
        pg.evaluate(OPEN)
        pg.wait_for_timeout(500)
        pg.evaluate("() => OneulBam.setViewDate('2026-07-15', '22:30')")
        pg.wait_for_timeout(600)
        # ① 달 방향 — 달이 실제 각지름 비례로 커지는지
        rows = []
        for fov in (62, 25, 10, 3, 1):
            b = pg.evaluate("""(fov) => {
              const c = OneulBam.state.last;
              LiveSky.setView(c.moonHor.az, c.moonHor.alt, fov);
              return null;
            }""", fov)
            pg.wait_for_timeout(280)
            b = pg.evaluate("() => LiveSky.bodies()")
            rows.append((fov, b))
            print('달  fov %5.1f° → moon %.2fpx' % (fov, b['moon']))
        # ② 행성 방향 — 그 시각 가장 높은 행성
        prows = []
        for fov in (62, 25, 10, 3, 1):
            r = pg.evaluate("""(fov) => {
              const c = OneulBam.state.last;
              const up = (c.planets || []).slice().sort((a, b) => b.hor.alt - a.hor.alt)[0];
              LiveSky.setView(up.hor.az, up.hor.alt, fov);
              return { key: up.key, name: up.name, mag: up.mag, diam: up.diamArcsec, alt: up.hor.alt };
            }""", fov)
            pg.wait_for_timeout(280)
            b = pg.evaluate("() => LiveSky.bodies()")
            prows.append((fov, r, b))
            print('행성 fov %5.1f° · %s mag %5.2f 시지름 %4.1f″ · 달 %.2fpx · 행성 %s' %
                  (fov, r['name'], r['mag'], r['diam'], b['moon'],
                   json.dumps({k: round(v, 2) for k, v in b['planets'].items()}, ensure_ascii=False)))
        # 비율 검사
        for fov, b in rows:
            check('%g° — 별 최대 반지름(%.2fpx) < 달 원반(%.2fpx)' % (fov, b['star'], b['moon']),
                  b['star'] < b['moon'], round(b['star'], 2))
        for fov, r, b in prows:
            pmax = max(b['planets'].values()) if b['planets'] else 0
            check('%g° — 행성 최대 반지름(%.2fpx) < 달 원반(%.2fpx)' % (fov, pmax, b['moon']),
                  pmax > 0 and pmax < b['moon'],
                  {'달': round(b['moon'], 2), '행성': {k: round(v, 2) for k, v in b['planets'].items()}})
        # 실제 각지름 — 10° 에서 달 지름은 0.52°
        b10 = [b for f, b in rows if f == 10][0]
        check('10° — 달 지름이 실제 각지름(0.52°) 비례 (%.1fpx ≈ %.1fpx)' %
              (b10['moon'] * 2, 0.518 * b10['pxDeg']),
              abs(b10['moon'] * 2 - 0.518 * b10['pxDeg']) < 2.0, round(b10['moon'] * 2, 2))
        b62 = [b for f, b in rows if f == 62][0]
        check('62° — 달이 작아도 화면에서 보이게(반지름 %.1fpx)' % b62['moon'], b62['moon'] >= 5.5, b62['moon'])
        check('확대할수록 달이 커짐 (62° %.1f → 10° %.1f → 1° %.1f)' %
              (b62['moon'], b10['moon'], [b for f, b in rows if f == 1][0]['moon']),
              b62['moon'] < b10['moon'] <= [b for f, b in rows if f == 1][0]['moon'])
        check('콘솔 오류 0건', len(errs) == 0, errs[:3])
        br.close()
    if srv:
        srv.shutdown()
    print('\n%d PASS / %d FAIL' % (len(PASSES), len(FAILS)))
    if FAILS:
        print('실패:', FAILS)
        sys.exit(1)


if __name__ == '__main__':
    main()
