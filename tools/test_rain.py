#!/usr/bin/env python3
"""강수량 표시(비 오는 밤) 확인 — Open-Meteo 응답을 흉내 낸 스냅샷을 localStorage에 심고 화면을 본다."""
import json, pathlib, threading, http.server, socketserver, functools, time
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = pathlib.Path('/workspace/tmp/shots')
PORT = 8813


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


socketserver.ThreadingTCPServer.allow_reuse_address = True
srv = socketserver.ThreadingTCPServer(('127.0.0.1', PORT), functools.partial(Quiet, directory=str(ROOT)))
srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start()

date = time.strftime('%Y-%m-%d', time.gmtime(time.time() + 9 * 3600))
series = []
day2 = date
for i, h in enumerate(list(range(18, 24)) + list(range(0, 7))):
    abs_h = h if h >= 12 else h + 24
    cloud = [30, 55, 80, 90, 85, 60, 40, 25, 20, 30, 45, 60, 70][i]
    mm = [0, 0, 1.2, 3.4, 2.1, 0.4, 0, 0, 0, 0, 0, 0, 0][i]
    prob = [20, 40, 80, 95, 90, 65, 35, 20, 15, 20, 30, 45, 55][i]
    series.append({'abs': abs_h, 'hour': h, 'day': date, 'clock': h,
                   'cloud': cloud, 'prob': prob, 'mm': mm})
snap = {'status': 'ok', 'date': date, 'lat': 37.1969, 'lon': 127.0343,
        'series': series, 'fetchedAt': int(time.time() * 1000), 'tz': 'Asia/Seoul'}

errs = []
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.goto(f'http://127.0.0.1:{PORT}/mobile.html')
    pg.wait_for_timeout(600)
    pg.evaluate("""(args) => {
        localStorage.setItem('skywx.' + args.k, JSON.stringify({ts: Date.now(), snap: args.s}));
    }""", {'k': '37.20|127.03|' + date, 's': snap})
    pg.goto(f'http://127.0.0.1:{PORT}/mobile.html')
    pg.wait_for_timeout(1800)
    pg.evaluate("() => { location.hash='#today'; }")
    pg.wait_for_timeout(1200)

    print(pg.evaluate("""() => {
      const cols = document.querySelectorAll('#cloudChart .cc-col');
      const rain = document.querySelectorAll('#cloudChart .cc-rain');
      const wet = document.querySelectorAll('#cloudChart .cc-col.is-wet');
      const line = document.querySelector('#cloudChart .cc-rainline');
      const foot = document.getElementById('cloudFoot');
      const pill = document.getElementById('cloudPill');
      const basis = document.getElementById('heroScoreBasis');
      const nums = Array.from(rain).map(x => x.style.height);
      return {cols: cols.length, rain, rainBars: rain.length, wet: wet.length,
              heights: nums, line: line && line.textContent,
              foot: foot && foot.textContent.slice(0,180),
              pill: pill && pill.textContent,
              basis: basis && basis.textContent,
              score: document.getElementById('heroScoreNum').textContent,
              scoreTitle: document.getElementById('heroScoreNum').title};
    }"""))
    print('점수 비교:', pg.evaluate("""() => ({
        dry: Astro.observingScore(0.5, 6, 7, 30),
        wet: Astro.observingScore(0.5, 6, 7, 30, {mmMax: 3.4, prob: 60}),
        light: Astro.observingScore(0.5, 6, 7, 30, {mmMax: 0.2, prob: 20})
    })"""))
    # 툴팁 확인
    print('툴팁:', pg.evaluate("""() => {
      const c = document.querySelectorAll('#cloudChart .cc-col')[4];
      return c ? c.getAttribute('title') : null; }"""))
    pg.screenshot(path=str(OUT / 'm390-rain.png'))
    pg.locator('#cloudChart').screenshot(path=str(OUT / 'm390-rain-chart.png'))
    print('오류:', errs[:5])
    # 데스크톱 강수
    ctx2 = b.new_context(viewport={'width': 1280, 'height': 900})
    pg2 = ctx2.new_page()
    pg2.on('pageerror', lambda e: errs.append('pageerror2: ' + str(e)))
    pg2.goto(f'http://127.0.0.1:{PORT}/desktop.html')
    pg2.wait_for_timeout(600)
    pg2.evaluate("""(args) => localStorage.setItem('skywx.' + args.k, JSON.stringify({ts: Date.now(), snap: args.s}))""",
                 {'k': '37.20|127.03|' + date, 's': snap})
    pg2.goto(f'http://127.0.0.1:{PORT}/desktop.html')
    pg2.wait_for_timeout(1500)
    pg2.evaluate("() => { location.hash='#today'; }")
    pg2.wait_for_timeout(1200)
    print('데스크톱 넘침:', pg2.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth"))
    pg2.locator('#cloudChart').screenshot(path=str(OUT / 'd1280-rain-chart.png'))
    b.close()
srv.shutdown()
