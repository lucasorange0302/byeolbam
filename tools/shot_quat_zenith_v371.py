#!/usr/bin/env python3
"""📸 v3.72 — 3D 쿼터니언 직접 투영 화면 캡처 (천정 80° → 90° → 반대편 80°)

합성 센서 표본으로 실제 코드 경로(onOrientation·onMotion·trackCorrect·trackApply·liveDraw)를
그대로 돌린 뒤 캔버스를 찍습니다. 앱에 들어 있는 `LiveSky.basis()` 값도 같이 남겨
화면과 수치가 같은 자세를 가리키는지 확인할 수 있게 합니다.

  LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
    python3 tools/shot_quat_zenith_v371.py
"""
import functools
import http.server
import json
import pathlib
import sys
import socketserver
import threading

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / 'tools' / 'out'
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')


class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


PRELUDE = """() => {
  const L = window.LiveSky;
  try { window.DeviceOrientationEvent.requestPermission = undefined; } catch (e) {}
  try { window.DeviceMotionEvent.requestPermission = undefined; } catch (e) {}
  const mod = v => ((v % 360) + 360) % 360;
  window.__pose = (az, beta, rate) => ({ alpha: mod(360 - az), beta: beta, gamma: 0, heading: az, rate: rate || null });
  window.__ZERO = { alpha: 0, beta: 0, gamma: 0 };
  window.__reset = (az, alt) => {
    try { L.disableSensor(true); } catch (e) {}
    L.enableSensor(); L.pause();
    return L.feed({ alpha: mod(360 - az), beta: 90 + alt, gamma: 0, heading: az, rate: null }, 1/60);
  };
  window.__feed = (n, pose) => {
    for (let i = 0; i < n; i++) L.feed(pose, 1/60);
    return true;
  };
  window.__redraw = () => { L.pause(); L.resume(); return true; };
  return true;
}
"""


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), functools.partial(Q, directory=str(ROOT)))
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = 'http://127.0.0.1:%d/mobile.html' % srv.server_address[1]
    shots = []
    tag = sys.argv[1].rstrip('/') if len(sys.argv) > 1 else ''
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        ctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                             device_scale_factor=2, locale='ko-KR', timezone_id='Asia/Seoul',
                             user_agent=UA, service_workers='block')
        ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1');"
                            " localStorage.setItem('bw.deepExt','0'); } catch (e) {}")
        pg = ctx.new_page()
        pg.goto((tag + '/mobile.html') if tag else url, wait_until='load')
        pg.wait_for_timeout(1800)
        pg.evaluate("""() => {
          const w = document.getElementById('bwWelcome');
          if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); w.hidden = true; w.remove(); }
          document.querySelectorAll('.bww-back').forEach(e => e.remove());
          const fv = document.getElementById('firstVisit'); if (fv) fv.hidden = true;
          const fw = document.querySelector('.first-visit-wrap'); if (fw) fw.style.display = 'none';
          document.getElementById('live').scrollIntoView();
          try { OneulBam.setViewDate('2026-11-29', '22:40'); } catch (e) {}
        }""")
        pg.wait_for_timeout(800)
        pg.evaluate(PRELUDE)

        # 센서 켜고 0° → 80° 까지 올라간 뒤, 천정을 넘어 반대편 80° 까지 1°/프레임
        pg.evaluate("() => { __reset(120, 0); __feed(30, __pose(120, 90, __ZERO)); }")
        plan = [
            ('quat-v371-080-before', 80, 170, 120, '오르기 전 80°'),
            ('quat-v371-089-nearpole', 89, 179, 120, '천정 1° 앞'),
            ('quat-v371-090-zenith', 90, 180, 120, '천정 90°'),
            ('quat-v371-080-after', 80, 190, 300, '천정을 지나 반대편 80°'),
        ]
        cur = 0
        for name, alt, beta, az, label in plan:
            frames = int(round((beta - 90) - (cur))) if beta != 90 else 0
            step = 1 if frames >= 0 else -1
            n = abs(frames)
            if n:
                pg.evaluate("""(o) => {
                  const L = window.LiveSky;
                  for (let i = 1; i <= o.n; i++) {
                    const beta = o.beta0 + o.step * i;
                    const az = beta <= 180 ? 120 : 300;
                    L.feed(__pose(az, beta, { alpha: 60 * o.step, beta: 0, gamma: 0 }), 1/60);
                  }
                }""", {'n': n, 'beta0': int(90 + cur), 'step': step})
            cur = beta - 90
            pg.evaluate("() => { for (let i = 0; i < 6; i++) window.LiveSky.feed(__pose(%d, %d, __ZERO), 1/60); }" % (az, beta))
            pg.evaluate("() => __redraw()")
            pg.wait_for_timeout(500)
            info = pg.evaluate("""() => {
              const b = window.LiveSky.basis(), s = window.LiveSky.state(), t = window.LiveSky.track();
              return { fwd: b.fwd.map(v => +v.toFixed(4)), up: b.up.map(v => +v.toFixed(4)),
                       az: +s.az.toFixed(2), alt: +s.alt.toFixed(2), roll: +s.roll.toFixed(2),
                       camAlt: t.camAlt == null ? null : +t.camAlt.toFixed(2),
                       quat: b.quat, pinned: t.pinned };
            }""")
            path = OUT / (name + (('-live-' + ('pages' if 'github.io' in tag else tag.replace('https://', '').split('/')[0].split('.')[0])) if tag else '') + '.png')
            pg.locator('#liveStage').screenshot(path=str(path))
            shots.append({'file': str(path), 'label': label, 'info': info})
            print(label, json.dumps(info, ensure_ascii=False))
        br.close()
    srv.shutdown()
    print(json.dumps(shots, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
