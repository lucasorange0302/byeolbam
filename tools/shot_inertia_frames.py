#!/usr/bin/env python3
"""관성 회전 '장면' 3컷 — 뗀 직후 / 200ms 뒤 / 정지 후 (무대만 잘라 저장)."""
import functools, http.server, pathlib, socketserver, threading, time
from playwright.sync_api import sync_playwright

BASE = pathlib.Path('/workspace/astronomy-site')
OUT = pathlib.Path('/workspace/screenshots/live-inertia')
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')


class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass


h = functools.partial(Q, directory=str(BASE))
srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), h)
threading.Thread(target=srv.serve_forever, daemon=True).start()
root = 'http://127.0.0.1:%d' % srv.server_address[1]

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                        device_scale_factor=2, user_agent=UA)
    ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1'); } catch (e) {}")
    pg = ctx.new_page()
    pg.goto(root + '/mobile.html', wait_until='load')
    pg.wait_for_timeout(1800)
    pg.evaluate("""() => {
      const w = document.getElementById('bwWelcome');
      if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); w.hidden = true; w.remove(); }
      document.querySelectorAll('.bww-back').forEach(e => e.remove());
      const fv = document.getElementById('firstVisit');
      if (fv) { const k = fv.querySelector('[data-fv="keep"]'); if (k) k.click(); fv.hidden = true; }
      window.__flick = async (x0, y0, dx, n, gapMs) => {
        const st = document.getElementById('liveStage');
        const fire = (type, x, y, buttons) => st.dispatchEvent(new PointerEvent(type, {
          pointerId: 77, pointerType: 'touch', isPrimary: true, bubbles: true, cancelable: true,
          clientX: x, clientY: y, button: 0, buttons: buttons }));
        const wait = (ms) => new Promise(r => setTimeout(r, ms));
        fire('pointerdown', x0, y0, 1);
        for (let i = 1; i <= n; i++) { await wait(gapMs || 6); fire('pointermove', x0 + dx * i / n, y0, 1); }
        await wait(gapMs || 6);
        fire('pointerup', x0 + dx, y0, 0);
      };
    }""")
    pg.evaluate("() => window.LiveSky.setView(150, 35, 65)")
    pg.evaluate("() => { window.OneulBam.aimRaDec(40, 20, '베가'); }")
    pg.wait_for_timeout(400)
    pg.evaluate("() => window.LiveSky.setView(150, 35, 65)")
    pg.wait_for_timeout(200)
    box = pg.evaluate("() => { const r = document.getElementById('liveStage').getBoundingClientRect(); return {x:r.x,y:r.y,w:r.width,h:r.height}; }")
    clip = {'x': box[' x'.strip()], 'y': box['y'], 'width': box['w'], 'height': box['h']}
    x0 = box['x'] + box['w'] * 0.80
    y0 = box['y'] + box['h'] * 0.42
    pg.evaluate("([x, y, dx]) => window.__flick(x, y, dx, 8, 6)", [x0, y0, -box['w'] * 0.62])
    s0 = pg.evaluate("() => window.LiveSky.state()")
    pg.screenshot(path=str(OUT / 'inertia-frame-1-release.png'), clip=clip)
    pg.wait_for_timeout(200)
    s1 = pg.evaluate("() => window.LiveSky.state()")
    pg.screenshot(path=str(OUT / 'inertia-frame-2-coast.png'), clip=clip)
    pg.wait_for_timeout(700)
    s2 = pg.evaluate("() => ({az: window.LiveSky.state().az, on: window.LiveSky.inertia().on})")
    pg.screenshot(path=str(OUT / 'inertia-frame-3-stop.png'), clip=clip)
    print('뗀 순간 방위 %.1f° → 200ms 뒤 %.1f° → 정지 %.1f° (관성 %s)' % (s0['az'], s1['az'], s2['az'], s2['on']))
    b.close()
srv.shutdown()
