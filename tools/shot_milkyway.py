#!/usr/bin/env python3
"""🌌 은하수 실사화 — 눈으로 확인하는 스크린샷 (라이브 뷰 · 전천 지도 · 레드라이트 · 낮)

  python3 tools/shot_milkyway.py [out_dir]

만드는 것
  1 mw-mobile-wide      390×844 · 시야 62° · 은하 중심(궁수자리) 방향
  2 mw-mobile-zoom      390×844 · 시야 20° · 은하 중심 팽대부
  3 mw-cygnus           390×844 · 시야 55° · 백조자리 암흑대
  4 mw-scutum           390×844 · 시야 45° · 방패자리 별구름
  5 mw-red              390×844 · 시야 55° · 레드라이트 + 은하 중심
  6 mw-day              390×844 · 시야 62° · 낮 12시
  7 mw-desktop          1280×800 · 시야 70° · 은하 중심
  8 mw-skymap           전천 지도(확대 전/후)
"""
import functools
import http.server
import pathlib
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

BASE = pathlib.Path(__file__).resolve().parent.parent
OUT = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path('/workspace/tmp/shots/milkyway')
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


AIM = """(o) => {
  const st = OneulBam.state;
  const last = st.last;
  const jd = last ? last.jd : Astro.jdFromDate(new Date());
  const h = Astro.equatorialToHorizontal(o.ra, o.dec, st.site.lat, st.site.lon, jd);
  LiveSky.setView(o.az != null ? o.az : h.az, o.alt != null ? o.alt : h.alt, o.fov);
  return { alt: h.alt, az: h.az };
}"""

OPEN = """() => {
  const w = document.getElementById('bwWelcome');
  if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); w.hidden = true; w.remove(); }
  document.querySelectorAll('.bww-back').forEach(e => e.remove());
  // 기본 관측지 안내 카드 — '오산으로 계속'
  document.querySelectorAll('[data-bws-keep], .bws-keep, #bwSiteCard button').forEach(e => e.click());
  const keep = Array.from(document.querySelectorAll('button')).find(b => /오산으로 계속/.test(b.textContent));
  if (keep) keep.click();
  if (window.__views) __views.go('live');
}"""

# 은하 중심이 지평선 위로 올라오는 여름밤 (2026-07-15 22:30 KST)
SEASON = """() => { OneulBam.setViewDate('2026-07-15', '22:30'); }"""


def open_page(br, root, width=390, height=844, mobile=True):
    ctx = br.new_context(viewport={'width': width, 'height': height}, is_mobile=mobile,
                         has_touch=mobile, locale='ko-KR', timezone_id='Asia/Seoul',
                         user_agent=UA, service_workers='block', device_scale_factor=2)
    ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1'); } catch (e) {}")
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', lambda m: errs.append('console: ' + m.text)
          if m.type == 'error' and not m.text.startswith('Failed to load resource') else None)
    pg.goto(root + ('/mobile.html' if mobile else '/desktop.html'), wait_until='load')
    pg.wait_for_timeout(2300)
    pg.evaluate(OPEN)
    pg.wait_for_timeout(600)
    return ctx, pg, errs


def snap(pg, name):
    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / (name + '.png')
    pg.screenshot(path=str(p))
    print('  saved', p)
    return p


def main():
    srv, root = local_server()
    try:
        with sync_playwright() as pw:
            br = pw.chromium.launch()

            # ---- 모바일 · 은하 중심 넓게
            ctx, pg, errs = open_page(br, root)
            pg.evaluate(SEASON)
            pg.wait_for_timeout(900)
            info = pg.evaluate(AIM, {'ra': 17.759999, 'dec': -28.93617, 'fov': 62})
            print('GC', info)
            pg.wait_for_timeout(500)
            snap(pg, 'mw-mobile-wide')
            print('  mw stats', pg.evaluate("() => JSON.stringify(LiveSky.mw())"))

            # ---- 모바일 · 팽대부 확대
            pg.evaluate(AIM, {'ra': 17.759999, 'dec': -28.93617, 'fov': 20})
            pg.wait_for_timeout(500)
            snap(pg, 'mw-mobile-zoom')

            # ---- 은하 북극 (띠에서 가장 먼 하늘 — 여기가 밝으면 띠 폴리곤이 잘못된 것)
            pg.evaluate(AIM, {'ra': 12.8569, 'dec': 27.1283, 'fov': 62})
            pg.wait_for_timeout(400)
            snap(pg, 'mw-ngp')

            # ---- 백조자리(암흑대) — Deneb 근처, 은하경도 80°
            pg.evaluate(AIM, {'ra': 20.6905, 'dec': 45.2803, 'fov': 55})
            pg.wait_for_timeout(500)
            snap(pg, 'mw-cygnus')

            # ---- 방패자리 별구름 (M11 부근, 은하경도 27°)
            pg.evaluate(AIM, {'ra': 18.5116, 'dec': -6.27, 'fov': 45})
            pg.wait_for_timeout(500)
            snap(pg, 'mw-scutum')

            # ---- 프레임 비용 (관성처럼 시선을 계속 돌릴 때)
            cost = pg.evaluate("""async () => {
              const t = [];
              for (let i = 0; i < 34; i++) {
                const az = LiveSky.state().az;
                const t0 = performance.now();
                LiveSky.setView(az + 2.4, 34, 55);
                t.push(performance.now() - t0);
              }
              t.sort((a, b) => a - b);
              return { p50: +t[17].toFixed(2), p90: +t[30].toFixed(2), max: +t[33].toFixed(2) };
            }""")
            print('  frame cost(ms)', cost)

            # ---- 레드라이트
            pg.evaluate("() => document.body.classList.add('red')")
            pg.evaluate(AIM, {'ra': 17.759999, 'dec': -28.93617, 'fov': 55})
            pg.wait_for_timeout(400)
            snap(pg, 'mw-red')
            pg.evaluate("() => document.body.classList.remove('red')")

            # ---- 낮 12시
            pg.evaluate("() => { OneulBam.setViewDate('2026-07-15', '12:00'); }")
            pg.wait_for_timeout(900)
            pg.evaluate(AIM, {'az': 150, 'alt': 38, 'fov': 62})
            pg.wait_for_timeout(400)
            snap(pg, 'mw-day')

            # ---- 전천 지도
            pg.evaluate("() => { OneulBam.setViewDate('2026-07-15', '22:30'); if (window.__views) __views.go('skymap'); }")
            pg.wait_for_timeout(600)
            pg.evaluate("() => { const el = document.getElementById('skyMap'); if (el) el.scrollIntoView({block:'center'}); }")
            pg.wait_for_timeout(400)
            m = pg.evaluate("""() => { const el = document.getElementById('skyMap'); const r = el.getBoundingClientRect();
                     return { x: Math.max(0, r.left), y: Math.max(0, r.top), width: r.width, height: r.height }; }""")
            pg.screenshot(path=str(OUT / 'mw-skymap.png'), clip=m)
            print('  saved', OUT / 'mw-skymap.png')
            pg.evaluate("() => __skyZoom(2.6)")
            pg.wait_for_timeout(700)
            pg.screenshot(path=str(OUT / 'mw-skymap-zoom.png'), clip=m)
            print('  saved', OUT / 'mw-skymap-zoom.png')
            print('  console errors:', errs[:6], len(errs))
            ctx.close()

            # ---- 데스크톱
            ctx, pg, errs2 = open_page(br, root, 1280, 800, False)
            pg.evaluate(SEASON)
            pg.wait_for_timeout(900)
            pg.evaluate(AIM, {'ra': 17.759999, 'dec': -28.93617, 'fov': 70})
            pg.wait_for_timeout(500)
            snap(pg, 'mw-desktop')
            print('  console errors:', errs2[:6], len(errs2))
            ctx.close()
            br.close()
    finally:
        srv.shutdown()


if __name__ == '__main__':
    main()
