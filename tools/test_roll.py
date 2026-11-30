#!/usr/bin/env python3
"""라이브 하늘 — 화면 기울기(롤) 검증. (v3.1 제보: '핸드폰을 옆으로 돌리면 지구의 지평선이 같이 돌아간다')

  A  기준 자세(똑바로 든 폰) — 롤 0, 화면 위 = 천정
  B  카메라 축 둘레로 30° 기울이기(자이로) — 화면 위가 기기 위와 함께 30° 돌고, 지평선도 같이 돈다
     (기준틀 up = 기기 up, 부호까지 확인)
  C  방위·고도는 그대로 — 기울이기만으로 시선이 흔들리지 않음
  D  센서 끄기 — 롤이 부드럽게 0으로 돌아오고 지평선이 수평으로 복귀

  python3 tools/test_roll.py
"""
import functools
import http.server
import json
import math
import pathlib
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

BASE = pathlib.Path(__file__).resolve().parent.parent
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def local_server():
    h = functools.partial(Quiet, directory=str(BASE))
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, 'http://127.0.0.1:%d/mobile.html' % srv.server_address[1]


JS = """
() => {
  const L = window.LiveSky;
  try { window.DeviceOrientationEvent.requestPermission = undefined; } catch (e) {}
  try { window.DeviceMotionEvent.requestPermission = undefined; } catch (e) {}
  const mod = v => ((v % 360) + 360) % 360;
  const cross = (a, b) => [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]];
  const dot = (a, b) => a[0]*b[0] + a[1]*b[1] + a[2]*b[2];
  const rotAbout = (k, v, deg) => {           // 로드리게스
    const r = deg * Math.PI / 180, c = Math.cos(r), s = Math.sin(r);
    const kv = cross(k, v), kd = dot(k, v);
    return [v[0]*c + kv[0]*s + k[0]*kd*(1-c),
            v[1]*c + kv[1]*s + k[1]*kd*(1-c),
            v[2]*c + kv[2]*s + k[2]*kd*(1-c)];
  };
  const ang = (a, b) => Math.acos(Math.max(-1, Math.min(1, dot(a, b)))) * 180 / Math.PI;
  const ZR = { alpha: 0, beta: 0, gamma: 0 };

  L.disableSensor(true); L.enableSensor(); L.pause();
  // 세로로 든 폰, 방위 100° · 고도 10°
  const pose = { alpha: mod(360 - 100), beta: 100, gamma: 0, heading: 100 };
  for (let i = 0; i < 45; i++) L.feed(Object.assign({}, pose, { rate: ZR }), 1/60);
  const b0 = L.basis(); const s0 = L.state();
  const up0 = b0.up, fwd0 = b0.fwd;

  // 카메라 축(기기 Z) 둘레로 60°/s × 0.5초 = 30° 기울이기
  const RATE = 60 / 60;                        // 프레임당 1°
  for (let i = 0; i < 30; i++) {
    L.feed(Object.assign({}, pose, { rate: { alpha: 0, beta: 0, gamma: 60 } }), 1/60);
  }
  // 자이로가 살아 있는 동안 자세 표본을 계속 넣어 둡니다(오일러는 같은 값).
  for (let i = 0; i < 20; i++) L.feed(Object.assign({}, pose, { rate: { alpha: 0, beta: 0, gamma: 60 } }), 1/60);
  const b1 = L.basis(); const s1 = L.state();

  // 기대값 — 기기가 +Z(화면 바깥) 둘레로 30° 돌면 화면 위 벡터는 fwd 둘레로 −30° 돕니다.
  const del = 30 * (30 + 20) / 30;             // 총 50프레임 × 1° = 50°
  const expect = rotAbout(fwd0, up0, -del);
  return {
    s0: { roll: s0.roll, az: s0.az, alt: s0.alt },
    s1: { roll: s1.roll, az: s1.az, alt: s1.alt },
    up0: up0, up1: b1.up, fwd1: b1.fwd, right1: b1.right,
    expect: expect,
    err: ang(b1.up, expect),
    perp: Math.abs(dot(b1.up, b1.fwd)),
    upTilt: ang(up0, b1.up),
    fwdMove: ang(fwd0, b1.fwd),
    del: del
  };
}
"""

JS_OFF = """
async () => {
  const L = window.LiveSky;
  L.disableSensor(true);
  const t0 = performance.now();
  await new Promise(r => setTimeout(r, 900));
  const b = L.basis();
  const up = b.up;
  return { roll: L.state().roll, off: window.__ROLLOFF, up: up, tilt: Math.abs(Math.asin(Math.max(-1, Math.min(1, up[2])))) * 180 / Math.PI,
           ms: performance.now() - t0 };
}
"""


def main():
    srv, url = local_server()
    ok = True
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                            device_scale_factor=2, user_agent=UA)
        pg = ctx.new_page()
        errs = []
        pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto(url, wait_until='load')
        pg.wait_for_timeout(1500)
        r = pg.evaluate(JS)

        print('A 기준 자세      : roll %.2f° · up[2] %.3f (천정에 가까울수록 1)' % (r['s0']['roll'], r['up0'][2]))
        ok_a = abs(r['s0']['roll']) < 0.6 and abs(r['up0'][2] - math.cos(math.radians(10))) < 0.01
        print('   ', 'OK' if ok_a else 'FAIL')
        ok = ok and ok_a

        print('B 기울이기 %.0f°  : roll %.2f° · 기기 up 과의 오차 %.3f° · 화면 위 기울기 %.2f°'
              % (r['del'], r['s1']['roll'], r['err'], r['upTilt']))
        ok_b = abs(r['err']) < 1.5 and abs(abs(r['s1']['roll']) - r['del']) < 1.0 and r['perp'] < 0.02
        print('   ', 'OK' if ok_b else 'FAIL')
        ok = ok and ok_b

        daz = abs(((r['s1']['az'] - r['s0']['az'] + 180) % 360) - 180)
        print('C 시선 고정      : 방위 변화 %.2f° · 고도 변화 %.2f° · 시선 이동 %.2f°'
              % (daz, abs(r['s1']['alt'] - r['s0']['alt']), r['fwdMove']))
        ok_c = daz < 1.5 and abs(r['s1']['alt'] - r['s0']['alt']) < 1.5 and r['fwdMove'] < 2.0
        print('   ', 'OK' if ok_c else 'FAIL')
        ok = ok and ok_c

        off = pg.evaluate(JS_OFF)
        print('D 센서 끄기      : %.0fms 뒤 roll %.2f° · up[2] %.4f · 애니 %s프레임'
              % (off['ms'], off['roll'], off['up'][2], off.get('off')))
        ok_d = abs(off['roll']) < 0.2 and abs(off['up'][2] - math.cos(math.radians(10))) < 0.01
        print('   ', 'OK' if ok_d else 'FAIL')
        ok = ok and ok_d

        b.close()
    srv.shutdown()
    if errs:
        print('콘솔 오류:', errs[:5])
        ok = False
    else:
        print('콘솔 오류 0건')
    print('결과:', 'ALL OK' if ok else 'FAIL')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
