#!/usr/bin/env python3
# 별너울 · 센서 트래킹 — 화면 방향(가로↔세로) 전환과 롤 재정렬 검증 (2026-11-29, v3.2)
#
#   A 세로(0°)에서 롤 기준            : roll ≈ 0, 방위·고도 기록
#   B 화면만 90° 로 회전(기기는 그대로): 롤이 **즉시** 90° 따라감 · 방위·고도 불변
#   C 기기까지 90° 돌림(gamma 90)      : 롤이 다시 0 (지평선 수평) — 실제 가로 전환
#   D 다시 세로(0°)                    : 롤 0 · 가로에서 본 방위가 그대로
#   E 정지 상태 4분(합성)              : 롤 드리프트 < 1° (중력 기준 재정렬)
#
#   python3 tools/test_orientation.py
import os
os.environ.setdefault('LD_LIBRARY_PATH', '/workspace/work/syslib')
import functools, http.server, socketserver, threading, urllib.parse, math
from playwright.sync_api import sync_playwright

ROOT = '/workspace/astronomy-site'
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
RES = []


def ok(name, good, detail=''):
    RES.append((name, bool(good), detail))
    print(('  ✅ ' if good else '  ❌ ') + name + (' — ' + detail if detail else ''))


class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass



def euler_inplane(alpha, beta, gamma, theta):
    """기기를 **화면축(Z) 둘레로 theta°** 더 돌린 뒤의 (alpha, beta, gamma).
       R = Rz(a)Rx(b)Ry(g) 규약 그대로 R·Rz(theta) 를 다시 ZXY 오일러로 풉니다."""
    def rz(a):
        c, s = math.cos(a), math.sin(a)
        return [[c, -s, 0], [s, c, 0], [0, 0, 1]]
    def rx(a):
        c, s = math.cos(a), math.sin(a)
        return [[1, 0, 0], [0, c, -s], [0, s, c]]
    def ry(a):
        c, s = math.cos(a), math.sin(a)
        return [[c, 0, s], [0, 1, 0], [-s, 0, c]]
    def mul(A, B):
        return [[sum(A[i][k] * B[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
    R = mul(mul(rz(math.radians(alpha)), rx(math.radians(beta))), ry(math.radians(gamma)))
    R2 = mul(R, rz(math.radians(theta)))
    b2 = math.degrees(math.asin(max(-1, min(1, R2[2][1]))))
    a2 = math.degrees(math.atan2(-R2[0][1], R2[1][1])) % 360
    g2 = math.degrees(math.atan2(-R2[2][0], R2[2][2]))
    return a2, b2, g2


def top_az(alpha, beta, gamma):
    """그 자세에서 **기기 화면 위(+Y, 상단 가장자리)** 의 방위 — iOS webkitCompassHeading 의 정의.
       (v3.89 — 예전에는 heading 을 '카메라 방위'로 넣었는데, Core Location 은 +Y 방위를 줍니다.
        같은 자세라도 β>90° 면 카메라 방위와 180° 다르므로, 합성 표본도 실제 정의로 맞춥니다.)"""
    def rz(a):
        c, s = math.cos(a), math.sin(a)
        return [[c, -s, 0], [s, c, 0], [0, 0, 1]]
    def rx(a):
        c, s = math.cos(a), math.sin(a)
        return [[1, 0, 0], [0, c, -s], [0, s, c]]
    def ry(a):
        c, s = math.cos(a), math.sin(a)
        return [[c, 0, s], [0, 1, 0], [-s, 0, c]]
    def mul(A, B):
        return [[sum(A[i][k] * B[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
    R = mul(mul(rz(math.radians(alpha)), rx(math.radians(beta))), ry(math.radians(gamma)))
    x = R[0][1]
    y = R[1][1]
    return math.degrees(math.atan2(x, y)) % 360


SET_ANGLE = """(a) => {
  window.__scr = a;
  try {
    const so = window.screen.orientation;
    Object.defineProperty(so, 'angle', { get: () => window.__scr, configurable: true });
  } catch (e) {
    try { Object.defineProperty(window.screen.orientation, 'angle', { value: a, configurable: true }); } catch (e2) {}
  }
  try { Object.defineProperty(window, 'orientation', { get: () => (window.__scr === 270 ? -90 : window.__scr), configurable: true }); } catch (e) {}
  window.dispatchEvent(new Event('orientationchange'));
  window.dispatchEvent(new Event('resize'));
  return window.__scr;
}"""

FEED = """(o) => {
  const L = window.LiveSky;
  const pose = { alpha: o.alpha, beta: o.beta, gamma: o.gamma, heading: o.heading };
  for (let i = 0; i < (o.n || 40); i++) L.feed(Object.assign({}, pose, { rate: o.rate || null }), 1 / 60);
  const s = L.state();
  return { roll: s.roll, az: s.az, alt: s.alt, gyro: s.gyro };
}"""


def main():
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), functools.partial(Q, directory=ROOT))
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = 'http://127.0.0.1:%d/mobile.html' % srv.server_address[1]
    bad = 0
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        ctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                             locale='ko-KR', timezone_id='Asia/Seoul', user_agent=UA, service_workers='block')
        ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1'); localStorage.setItem('bw.deepExt','1'); } catch (e) {}")
        pg = ctx.new_page()
        errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto(url, wait_until='load')
        pg.wait_for_timeout(1600)
        pg.evaluate("""() => { const w=document.getElementById('bwWelcome');
            if (w) { const x=w.querySelector('[data-bww-close]'); if(x) x.click(); w.hidden=true; w.remove(); } }""")
        pg.evaluate("""() => {
            try { window.DeviceOrientationEvent.requestPermission = undefined; } catch (e) {}
            try { window.DeviceMotionEvent.requestPermission = undefined; } catch (e) {}
            window.LiveSky.disableSensor(true);
            window.LiveSky.enableSensor();
            window.LiveSky.pause();
        }""")
        pg.wait_for_timeout(400)
        pg.evaluate(SET_ANGLE, 0)
        print('   센서:', pg.evaluate("() => window.LiveSky.state().sensor"))
        # 세로 · 폰을 세워 남쪽(방위 100°)을 봄
        H0 = round(top_az(260, 100, 0), 2)          # 세로 자세의 화면 위 방위(= iOS 나침반 값)
        base = {'alpha': 260, 'beta': 100, 'gamma': 0, 'heading': H0}
        a = pg.evaluate(FEED, dict(base, n=60))
        print('A 세로 0°        : roll %.2f°  방위 %.1f°  고도 %.1f°' % (a['roll'], a['az'], a['alt']))
        ok('A 세로 기준 롤 0', abs(a['roll']) < 1.5, 'roll %.2f°' % a['roll'])

        # B 화면만 90° 회전 (기기 자세 표본은 그대로)
        pg.evaluate(SET_ANGLE, 90)
        pg.wait_for_timeout(420)
        b = pg.evaluate(FEED, dict(base, n=6))
        print('B 화면 90°       : roll %.2f°  방위 %.1f°  고도 %.1f°' % (b['roll'], b['az'], b['alt']))
        ok('B 화면 회전 롤 즉시 90°', abs(abs(b['roll']) - 90) < 4, 'roll %.2f°' % b['roll'])
        ok('B 방위·고도 불변', abs(b['az'] - a['az']) < 1.5 and abs(b['alt'] - a['alt']) < 1.5,
           'Δaz %.2f Δalt %.2f' % (b['az'] - a['az'], b['alt'] - a['alt']))

        # C 실제 가로 전환 — 기기가 화면축 둘레로 90° 함께 돎(자이로 60°/s × 1.5초 + 센서 자세도 일치)
        a2, b2, g2 = euler_inplane(260, 100, 0, 90)
        H1 = round(top_az(a2, b2, g2), 2)           # 가로 자세의 화면 위 방위
        print('   가로 자세 (alpha %.1f beta %.1f gamma %.1f) · 나침반 %0.1f°' % (a2, b2, g2, H1))
        rot = pg.evaluate("""(o) => {
          const L = window.LiveSky;
          for (let i = 0; i < 90; i++)
            L.feed({ alpha: o.a, beta: o.b, gamma: o.g, heading: o.h,
                     rate: { alpha: 0, beta: 0, gamma: 60 } }, 1/60);
          return L.state();
        }""", {'a': 260, 'b': 100, 'g': 0, 'h': H0})
        c = pg.evaluate(FEED, {'alpha': a2, 'beta': b2, 'gamma': g2, 'heading': H1, 'n': 120})
        print('C 가로 전환 완료 : roll %.2f°  방위 %.1f°  고도 %.1f°' % (c['roll'], c['az'], c['alt']))
        ok('C 가로에서 지평선 수평', abs(c['roll']) < 2.5, 'roll %.2f°' % c['roll'])

        # D 다시 세로 — 화면 0°, 기기 gamma 0
        rot2 = pg.evaluate("""(o) => {
          const L = window.LiveSky;
          for (let i = 0; i < 90; i++)
            L.feed({ alpha: o.a, beta: o.b, gamma: o.g, heading: o.h,
                     rate: { alpha: 0, beta: 0, gamma: -60 } }, 1/60);
          return L.state();
        }""", {'a': a2, 'b': b2, 'g': g2, 'h': H1})
        pg.evaluate(SET_ANGLE, 0)
        pg.wait_for_timeout(420)
        d = pg.evaluate(FEED, dict(base, n=120))
        print('D 세로 복귀      : roll %.2f°  방위 %.1f°  고도 %.1f°' % (d['roll'], d['az'], d['alt']))
        ok('D 세로 복귀 롤 0', abs(d['roll']) < 2.5, 'roll %.2f°' % d['roll'])
        ok('D 방위 복귀', abs(d['az'] - a['az']) < 2.5, 'Δaz %.2f' % (d['az'] - a['az']))

        # E 정지 4분 — 자이로 롤 드리프트가 화면을 기울이지 않는지
        pg.evaluate("(h) => { window.__H0 = h; }", H0)
        e = pg.evaluate("""() => {
          const L = window.LiveSky;
          const pose = { alpha: 260, beta: 100, gamma: 0, heading: window.__H0, rate: { alpha: 0.05, beta: 0.05, gamma: 0.9 } };
          let maxRoll = 0;
          for (let i = 0; i < 240 * 60; i++) {
            const r = L.feed(pose, 1 / 60);
            if (i % 30 === 0) maxRoll = Math.max(maxRoll, Math.abs(r.roll));
          }
          return { roll: L.state().roll, maxRoll };
        }""")
        print('E 정지 4분       : 최종 roll %.2f°  최대 %.2f°' % (e['roll'], e['maxRoll']))
        ok('E 롤 드리프트 억제', abs(e['roll']) < 1.2, 'roll %.2f°' % e['roll'])

        if errs:
            print('  콘솔 오류:', errs[:3])
        ok('F 콘솔 오류 0건', not errs, str(errs[:2]))
        bad = sum(1 for r in RES if not r[1])
        br.close()
    print('\n결과: %d/%d 통과' % (len(RES) - bad, len(RES)))
    return 1 if bad else 0


if __name__ == '__main__':
    raise SystemExit(main())
