#!/usr/bin/env python3
"""라이브 센서 — '움직이는 중 재조정 방지' 검증.

합성 센서 표본을 window.LiveSky.feed()로 실제 처리 경로에 넣고(가상 시계),
아래 네 장면을 수치로 확인합니다.

  A  움직이는 중(150°/s) 나침반 지연·중력 잡음 — 자이로 궤적을 되돌리지 않음
  A0 같은 나침반 지연을 '정지' 상태에서 — 보정은 살아 있음(대조군)
  B  멈춘 뒤 — 게이트가 1로 차오르고, 점프 없이 완만하게 수렴
  C  35° 넘는 나침반 급변 — 자동으로 당기지 않음(재조정 없음)
  D  지평선 아래(−80°)로 내렸다가 올리기 — 경계 고정·복귀 정상
  E  한계 −90°까지 내렸다 돌아오기
  F  창 숨김 → 폰 90° 회전 → 창 복귀 — 이전 각도가 아니라 새 방향으로 정렬
  const G  창 숨김 → 폰 180° 회전·25° 상향 → 복귀
  H  복귀 직후 백그라운드 큐의 낡은 표본 4개 뒤 새 자세 — 마지막 자세로 수렴
  I  천정(+88°) 진입·체류·하강 — 방위·화면 기준틀 급변 없음

  python3 tools/test_live_motion.py                  # 로컬 파일 서버로 검증
  python3 tools/test_live_motion.py https://parallax-kr.vercel.app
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
STEP = 1 / 60
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def local_server():
    handler = functools.partial(Quiet, directory=str(BASE))
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, 'http://127.0.0.1:%d/mobile.html' % srv.server_address[1]


# --- 브라우저 안에서 도는 합성 시퀀스 -------------------------------------------------
JS_PRELUDE = """
() => {
  const L = window.LiveSky;
  // iOS 권한 프롬프트는 검증 환경에서 띄울 수 없으므로 통과시킵니다(그 뒤 코드 경로는 그대로).
  try { window.DeviceOrientationEvent.requestPermission = undefined; } catch (e) {}
  try { window.DeviceMotionEvent.requestPermission = undefined; } catch (e) {}
  window.__reset = (az, alt) => {
    try { L.disableSensor(true); } catch (e) {}
    L.enableSensor();
    L.pause();
    return L.feed({ alpha: (360 - az) % 360, beta: 90 + alt, gamma: 0, heading: window.__compass(az, alt) }, 1/60);
  };
  // az·alt → 표본(alpha·beta)으로. heading 은 나침반이 말하는 방위(잡음 포함).
  //   (나침반 방위는 0~360° 만 유효합니다 — 음수를 그대로 주면 앱이 무시합니다)
  window.__mod360 = (v) => ((v % 360) + 360) % 360;
  /* v3.92 — 이 검증의 heading 은 '진북 방위'입니다. 실제 iOS 처럼 자북 방위로 바꿔 넣습니다
     (편각 경로 자체는 test_v392 가 따로 검증). */
  (function () {
    const d = (L.declination ? L.declination() : 0);
    const o = L.feed;
    L.feed = function (s, dt) {
      return o((s && s.heading != null) ? Object.assign({}, s, { heading: __mod360(s.heading - d) }) : s, dt);
    };
  })();
  /* v3.90 — iOS webkitCompassHeading 은 **카메라(-Z)** 방위입니다(v3.89 의 +180° 는 실기기에서
     정반대로 뒤집혔습니다 — 되돌렸습니다). 세 번째 인자는 '카메라 방위'로 주고 그대로 씁니다. */
  window.__compass = (camAz) => window.__mod360(camAz == null ? 0 : camAz);
  window.__pose = (az, alt, heading, rate) => ({
    alpha: window.__mod360(360 - az), beta: 90 + alt, gamma: 0,
    heading: window.__compass(heading == null ? az : heading), rate: rate || null
  });
  // 지구 수직축 둘레 ω°/s 회전 — 기기 축으로는 (0, sinβ, cosβ)·ω 입니다.
  // (기기 Y축은 폰을 기울인 만큼 수직에서 벗어나므로, Y축만 돌리면 고도가 함께 흔들립니다)
  window.__yaw = (alt, w) => {
    const b = (90 + alt) * Math.PI / 180;
    return { alpha: 0, beta: w * Math.sin(b), gamma: w * Math.cos(b) };
  };
  window.__ZERO = { alpha: 0, beta: 0, gamma: 0 };
  // 창 숨김/복귀 — 페이지의 진짜 visibilitychange 경로를 그대로 탑니다(document.hidden 만 가짜).
  window.__vis = (h) => {
    if (h) Object.defineProperty(document, 'hidden', { configurable: true, get: () => true });
    else { try { delete document.hidden; } catch (e) {} }
    document.dispatchEvent(new Event('visibilitychange'));
    return document.hidden === true;
  };
  window.__pageshow = () => window.dispatchEvent(new PageTransitionEvent('pageshow', { persisted: true }));
  window.__run = (frames) => {
    const out = [];
    for (const f of frames) {
      const s = L.feed(f.s, 1/60);
      out.push({ t: s.moving, az: s.az, camAz: s.cam ? s.cam.az : null,
                 alt: s.alt, camAlt: s.cam ? s.cam.alt : null,
                 raw: s.raw, gate: s.gate, angVel: s.angVel,
                 rot: s.rot, pinned: s.pinned, eulerAlt: s.eulerAlt });
    }
    return out;
  };
  return true;
}
"""

# A: 2초 동안 150°/s 로 돌면서 나침반이 10° 늦게 따라오고(잡음 ±3°), 중력값이 ±5° 흔들림
JS_A = """
() => {
  __reset(100, 10);
  const frames = [];
  for (let i = 0; i < 45; i++) frames.push({ s: __pose(100, 10, 100, __ZERO) });        // 0.75초 정지
  for (let i = 1; i <= 120; i++) {                                                  // 2초 회전
    const t = i / 60;
    const az = 100 - 150 * t;                     // 실제 시선(자이로가 그리는 궤적)
    const lag = 10 + 3 * Math.sin(t * 9);         // 나침반은 10° 늦고 ±3° 흔들림
    const alt = 10 + 5 * Math.sin(t * 7);         // 중력값 ±5° 잡음
    frames.push({ s: __pose(az, alt, az + lag, __yaw(10, 150)) });
  }
  return __run(frames).slice(45);
}
"""

# A0(대조군): 같은 10° 지연을 '정지' 상태에서 — 보정이 살아서 끌어당기는지
JS_A0 = """
() => {
  __reset(100, 10);
  const frames = [];
  for (let i = 0; i < 45; i++) frames.push({ s: __pose(100, 10, 100, __ZERO) });
  for (let i = 1; i <= 120; i++) {
    const t = i / 60;
    frames.push({ s: __pose(100, 10, 100 + 10 * (t / 2), __ZERO) });   // 나침반만 2초에 10° 이동
  }
  return __run(frames).slice(45);
}
"""

# B: 멈춘 뒤 8° 남은 오차로 완만 수렴 (점프 없이)
JS_B = """
() => {
  __reset(100, 10);
  const frames = [];
  for (let i = 0; i < 45; i++) frames.push({ s: __pose(100, 10, 100, __ZERO) });
  for (let i = 1; i <= 60; i++) frames.push({ s: __pose(100 - i * 2.5, 10, 100 - i * 2.5, __yaw(10, 150)) });
  const stopAz = 100 - 60 * 2.5;                          // 회전이 끝난 자리
  for (let i = 0; i < 30; i++) frames.push({ s: __pose(stopAz, 10, stopAz, __ZERO) });        // 표시가 자이로 자세를 따라잡는 0.5초
  for (let i = 0; i < 240; i++) frames.push({ s: __pose(stopAz, 10, stopAz + 8, __ZERO) });   // 4초 정지 + 8° 오차
  return __run(frames);
}
"""

# C: 정지 중 나침반이 50° 튐 — 자동으로 당기지 않아야 함(예전 redo 재조정)
JS_C = """
() => {
  __reset(100, 10);
  const frames = [];
  for (let i = 0; i < 45; i++) frames.push({ s: __pose(100, 10, 100, __ZERO) });
  for (let i = 0; i < 180; i++) frames.push({ s: __pose(100, 10, 150, __ZERO) });   // 3초 동안 +50°
  for (let i = 0; i < 60; i++) frames.push({ s: __pose(100, 10, 100, __ZERO) });    // 돌아옴
  return __run(frames).slice(45);
}
"""

# D: 지평선 아래 −80°까지 내려 2.5초 머문 뒤 다시 올리기 (ALT_MIN −85° 안쪽)
JS_D = """
() => {
  __reset(0, 0);
  const frames = [];
  let alt = 0;
  for (let i = 0; i < 45; i++) frames.push({ s: __pose(0, 0, 0, __ZERO) });
  for (let i = 0; i < 120; i++) {                    // 2초 내려가기 (−40°/s → −80°)
    alt = Math.max(-80, alt - 40 / 60);
    frames.push({ s: __pose(0, alt, 0, { alpha: -40, beta: 0, gamma: 0 }) });
  }
  for (let i = 0; i < 150; i++) frames.push({ s: __pose(0, -80, 0, __ZERO) });     // 2.5초 머묾
  for (let i = 0; i < 150; i++) {                    // 2.5초 올라오기 (+40°/s) → 고도 +20
    alt = Math.min(20, alt + 40 / 60);
    frames.push({ s: __pose(0, alt, 0, { alpha: 40, beta: 0, gamma: 0 }) });
  }
  return __run(frames);
}
"""

# F~: 트래킹 ON → 창 숨김(hidden) → 폰 회전 → 창 복귀(visible) — 이전 각도가 아니라 새 방향으로
#   stale: 복귀 직후 몰아서 도착하는 '낡은' 표본 수(백그라운드 큐). 그 뒤 실제 자세 표본이 이어집니다.
JS_BG = """
(opt) => {
  const L = window.LiveSky;
  const { azFrom, altFrom, azTo, altTo, stale } = opt;
  L.disableSensor(true);
  L.enableSensor();
  L.pause();
  L.feed({ alpha: (360 - azFrom) % 360, beta: 90 + altFrom, gamma: 0, heading: window.__compass(azFrom, altFrom) }, 1/60);
  const warm = [];
  for (let i = 0; i < 45; i++) warm.push({ s: __pose(azFrom, altFrom, azFrom, __ZERO) });   // 0.75초 정지(게이트 수렴)
  const w = __run(warm);
  const last = w[w.length - 1];
  const before = { az: last.az, alt: last.alt, camAz: last.camAz, camAlt: last.camAlt };
  __vis(true);                                                   // 창 숨김
  const hidden = [];
  for (let i = 0; i < 10; i++) hidden.push(L.feed(__pose(azTo, altTo, azTo, __ZERO), 1/60));  // 백그라운드 동안 도착한 표본
  __vis(false);                                                  // 창 복귀
  const after = [];
  for (let i = 0; i < (stale || 0); i++) after.push(L.feed(__pose(azFrom, altFrom, azFrom, __ZERO), 1/60));  // 몰려온 낡은 표본
  for (let i = 0; i < 30; i++) after.push(L.feed(__pose(azTo, altTo, azTo, __ZERO), 1/60));   // 실제 새 자세 0.5초
  return {
    before: before,
    hiddenAz: hidden.map((h) => h.az),
    after: after.map((h) => ({ az: h.az, alt: h.alt, camAz: h.cam ? h.cam.az : null,
                               camAlt: h.cam ? h.cam.alt : null })),
    stale: stale || 0
  };
}
"""

# E: 경계 밖(−95° 요청)까지 내려도 표시는 −90°에서 멈추고, 올라올 때 어긋나지 않는다
#    (v3.7 — 고도 한계를 −85° → −90°로 넓혔습니다)
JS_E = """
() => {
  __reset(0, 0);
  const frames = [];
  let alt = 0;
  for (let i = 0; i < 45; i++) frames.push({ s: __pose(0, 0, 0, __ZERO) });
  for (let i = 0; i < 180; i++) {                    // 3초 내려가기 (−30°/s → −90° 요청, 한계 −90°)
    alt = Math.max(-90, alt - 30 / 60);
    frames.push({ s: __pose(0, alt, 0, { alpha: -30, beta: 0, gamma: 0 }) });
  }
  for (let i = 0; i < 120; i++) frames.push({ s: __pose(0, -90, 0, __ZERO) });     // 2초 머묾
  for (let i = 0; i < 180; i++) {                    // 3초 올라오기 (+30°/s) → 고도 0
    alt = Math.min(0, alt + 30 / 60);
    frames.push({ s: __pose(0, alt, 0, { alpha: 30, beta: 0, gamma: 0 }) });
  }
  return __run(frames);
}
"""

# I: 천정(+88°)까지 올려 3초 머물다 내려오기 — 방위·화면 기준틀이 튀지 않아야 함
#    (예전에는 고도 87.4°를 넘는 순간 화면 기준틀이 90° 가까이 홱 돌았습니다)
JS_ZEN = """
() => {
  const L = window.LiveSky;
  L.disableSensor(true);
  L.enableSensor();
  L.pause();
  L.feed({ alpha: 260, beta: 100, gamma: 0, heading: window.__compass(100, 10) }, 1/60);
  const out = [];
  const push = (s) => {
    const r = L.feed(s, 1/60);
    const b = L.basis();
    out.push({ az: r.az, alt: r.alt, camAz: r.cam ? r.cam.az : null, camAlt: r.cam ? r.cam.alt : null,
               raw: r.raw, right: b.right });
  };
  for (let i = 0; i < 45; i++) push(__pose(100, 10, 100, __ZERO));          // 기준 자세
  let alt = 10;
  for (let i = 0; i < 162; i++) {                                          // 2.7초 상향 10°→88°
    alt = Math.min(88, alt + 30 / 60);
    push({ alpha: window.__mod360(360 - 100), beta: 90 + alt, gamma: 0.3 * Math.sin(i * 0.7),
           heading: window.__compass(100 + 3 * Math.sin(i * 0.4), alt),
           rate: { alpha: 30, beta: 0, gamma: 0 } });
  }
  const holdStart = out.length;
  for (let i = 0; i < 180; i++) {                                          // 3초 체류 88.5°±0.6°
    const a2 = 88.5 + 0.6 * Math.sin(i * 0.33);
    push({ alpha: window.__mod360(360 - (100 + 2.5 * Math.sin(i * 0.7))), beta: 90 + a2,
           gamma: 0.6 * Math.sin(i * 0.9), heading: window.__compass(100 + 3 * Math.sin(i * 0.51), a2),
           rate: __ZERO });
  }
  for (let i = 0; i < 180; i++) {                                          // 3초 하강 88°→20°
    alt = Math.max(20, alt - 40 / 60);
    push({ alpha: window.__mod360(360 - 100), beta: 90 + alt, gamma: 0.2 * Math.sin(i * 0.5),
           heading: window.__compass(100 + 3 * Math.sin(i * 0.4), alt),
           rate: { alpha: -40, beta: 0, gamma: 0 } });
  }
  return { out: out, holdStart: holdStart };
}
"""


def unwrap(seq):
    out = []
    for i, v in enumerate(seq):
        if i == 0:
            out.append(v)
        else:
            d = v - seq[i - 1]
            while d > 180:
                d -= 360
            while d < -180:
                d += 360
            out.append(out[-1] + d)
    return out


def main():
    arg = [a for a in sys.argv[1:] if not a.startswith('-')]
    srv = None
    if arg:
        url = arg[0].rstrip('/') + '/mobile.html'
    else:
        srv, url = local_server()
    errs = []
    ok = True
    report = {}

    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                            device_scale_factor=2, user_agent=UA)
        pg = ctx.new_page()
        pg.on('console', lambda m: errs.append('console:' + m.text) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        pg.goto(url, wait_until='load')
        pg.wait_for_timeout(1600)
        print('열림:', pg.url, '|', pg.title(), flush=True)
        pg.evaluate(JS_PRELUDE)

        def run(js, name):
            r = pg.evaluate(js)
            if not r or r[0]['camAz'] is None:
                print('  !! 센서 준비 실패', name)
                return None
            return r

        # --- A: 움직이는 중 잡음 무시 -------------------------------------------
        A = run(JS_A, 'A')
        if A:
            cam = unwrap([s['camAz'] for s in A])
            disp = unwrap([s['az'] for s in A])
            steps = [cam[i + 1] - cam[i] for i in range(len(cam) - 1)]
            back = [s for s in steps if s > 0.02]          # 회전 방향(음)과 반대로 간 프레임
            altDev = max(abs(s['camAlt'] - 10) for s in A)
            gateMax = max(s['gate'] for s in A[12:])
            total = cam[-1] - cam[0]
            ok_a = not back and altDev < 0.8 and gateMax < 0.02 and total < -250
            report['A'] = {'총 방위 변화': round(total, 2), '되돌아간 프레임': len(back),
                           '고도 최대 이탈': round(altDev, 3), '게이트 최대': round(gateMax, 4)}
            print('A 움직이는 중   : 방위 %+.1f° · 되돌아간 프레임 %d · 고도 이탈 %.2f° · 게이트 %.3f'
                  % (total, len(back), altDev, gateMax), 'OK' if ok_a else 'FAIL')
            ok = ok and ok_a

        # --- A0: 대조군(정지 + 같은 나침반 지연) ---------------------------------
        A0 = run(JS_A0, 'A0')
        if A0:
            disp0 = unwrap([s['az'] for s in A0])
            pull0 = disp0[-1] - disp0[0]
            report['A0'] = {'정지 중 끝어당김': round(pull0, 2)}
            ok_a0 = 0.5 < pull0 < 6
            print('A0 대조군(정지): 같은 10° 지연에 %.2f° 끌려감 (보정 살아 있음)' % pull0,
                  'OK' if ok_a0 else 'FAIL')
            ok = ok and ok_a0

        # --- B: 멈춘 뒤 완만 수렴 ----------------------------------------------
        B = run(JS_B, 'B')
        if B:
            B = B[135:]                                       # 8° 오차가 걸린 구간만
            disp = unwrap([s['az'] for s in B])
            steps = [disp[i + 1] - disp[i] for i in range(len(disp) - 1)]
            jump = max(abs(x) for x in steps)
            gate = [s['gate'] for s in B]
            settle = next((i for i, g in enumerate(gate) if g > 0.95), None)
            total = disp[-1] - disp[0]
            ok_b = jump < 0.32 and settle is not None and settle < 90 and 1.0 < total < 9.0
            report['B'] = {'프레임당 최대 이동': round(jump, 3), '게이트 0.95 도달(프레임)': settle,
                           '4초 수렴량': round(total, 2)}
            print('B 멈춘 뒤 수렴  : 프레임당 최대 %.3f° · 게이트 1 도달 %s프레임 · 4초에 %.2f° 수렴'
                  % (jump, settle, total), 'OK' if ok_b else 'FAIL')
            ok = ok and ok_b

        # --- C: 35° 넘는 나침반 급변 무시 ---------------------------------------
        C = run(JS_C, 'C')
        if C:
            disp = unwrap([s['az'] for s in C])
            moved = max(abs(x - disp[0]) for x in disp)
            ok_c = moved < 0.25
            report['C'] = {'급변 중 최대 이동': round(moved, 3)}
            print('C 큰 나침반 오차: 50° 급변 3초+복귀 동안 방위 이동 %.3f° (자동 재조정 없음)' % moved,
                  'OK' if ok_c else 'FAIL')
            ok = ok and ok_c

        # --- D: 지평선 아래 → 위 복귀 ------------------------------------------
        D = run(JS_D, 'D')
        if D:
            hold = D[45 + 120 + 30: 45 + 120 + 60]           # 내려간 뒤(−80°) 잠시 머문 구간
            holdAlt = [s['alt'] for s in hold]
            up = D[45 + 120 + 150:]                          # 올라오는 구간
            rawUp = [(s['raw'], s['alt']) for s in up if s['raw'] is not None]
            back = [(r, a) for r, a in rawUp if r > -83]
            maxGap = max(abs(a - r) for r, a in back) if back else 99
            endGap = abs(D[-1]['alt'] - 20)
            ok_d = (max(holdAlt) < -78 and min(holdAlt) > -82 and maxGap < 2 and endGap < 2)
            report['D'] = {'아래에서 표시 고도': [round(min(holdAlt), 2), round(max(holdAlt), 2)],
                           '복귀 중 최대 오차': round(maxGap, 2), '끝 오차': round(endGap, 2)}
            print('D 지평선 복귀  : 아래에서 표시 %+.1f~%+.1f° · 복귀 중 최대 오차 %.2f° · 끝 오차 %.2f°'
                  % (min(holdAlt), max(holdAlt), maxGap, endGap), 'OK' if ok_d else 'FAIL')
            ok = ok and ok_d

        # --- E: 한계 −90° 고정과 복귀 (v3.7 — −85° 에서 넓힘) ---------------------
        E = run(JS_E, 'E')
        if E:
            hold = E[45 + 180 + 30: 45 + 180 + 60]           # 한계에서 머문 구간
            holdAlt = [s['alt'] for s in hold]
            endGap = abs(E[-1]['alt'] - 0)
            ok_e = (max(holdAlt) < -89.5 and min(holdAlt) > -90.5 and endGap < 2)
            report['E'] = {'한계에서 표시 고도': [round(min(holdAlt), 2), round(max(holdAlt), 2)],
                           '복귀 끝 오차': round(endGap, 2)}
            print('E 한계 −90°    : 표시 %+.1f~%+.1f° · 복귀 끝 오차 %.2f°'
                  % (min(holdAlt), max(holdAlt), endGap), 'OK' if ok_e else 'FAIL')
            ok = ok and ok_e

        # --- F·G·H: 창 숨김(hidden) → 폰 회전 → 창 복귀(visible) ------------------
        def bg_check(name, az_from, alt_from, az_to, alt_to, stale, label):
            r = pg.evaluate(JS_BG, {'azFrom': az_from, 'altFrom': alt_from,
                                    'azTo': az_to, 'altTo': alt_to, 'stale': stale})
            if not r or not r['after'] or r['after'][-1]['camAz'] is None:
                print('  !! 센서 준비 실패', name)
                return False
            before, after, st = r['before'], r['after'], r['stale']
            hidden, first = r['hiddenAz'], after[st]

            def d(a, b):
                return abs(((a - b + 180) % 360) - 180)

            snap = d(first['az'], az_to)            # 복귀 뒤 첫 실제 표본에서 이미 새 방향인지
            snapCam = d(first['camAz'], az_to)
            endAz = d(after[-1]['az'], az_to)
            endCam = d(after[-1]['camAz'], az_to)
            endAlt = abs(after[-1]['alt'] - alt_to)
            hidMove = max(d(h, before['az']) for h in hidden) if hidden else 0.0
            ok_x = (snap < 2.0 and snapCam < 1.0 and endAz < 1.0 and endCam < 1.0
                    and endAlt < 1.0 and hidMove < 0.05)
            report[name] = {'숨기기 전': [round(before['az'], 2), round(before['alt'], 2)],
                            '복귀 뒤 첫 표본': [round(first['az'], 2), round(first['camAz'], 2)],
                            '0.5초 뒤': [round(after[-1]['az'], 2), round(after[-1]['alt'], 2)],
                            '숨깐 동안 이동': round(hidMove, 3)}
            print('%s %s: %+.1f° → 복귀 첫 표본 %+.1f°(카메라 %+.1f°) · 0.5초 뒤 방위 %+.1f°(카메라 %+.1f°)·고도 %+.1f° · 숨깐 동안 이동 %.3f°'
                  % (name, label, before['az'], first['az'], first['camAz'],
                     after[-1]['az'], after[-1]['camAz'], after[-1]['alt'], hidMove), 'OK' if ok_x else 'FAIL')
            return ok_x

        ok = bg_check('F', 100, 10, 190, 10, 0, '숨김→90° 회전→복귀') and ok
        ok = bg_check('G', 100, 10, 280, 35, 0, '숨김→180°·25° 상향→복귀') and ok
        ok = bg_check('H', 100, 10, 190, 35, 4, '복귀 직후 낡은 표본 4개 뒤 새 자세') and ok

        # --- I: 천정(+88°) 진입·체류·하강 — 방위·화면 기준틀 급변 없음 -----------------
        Z = pg.evaluate(JS_ZEN)
        if not Z or not Z['out'] or Z['out'][-1]['camAz'] is None:
            print('  !! 센서 준비 실패 I')
            ok = False
        else:
            def roll_max(seq):
                m = 0.0
                for i in range(len(seq) - 1):
                    a, b = seq[i]['right'], seq[i + 1]['right']
                    d = max(-1.0, min(1.0, sum(x * y for x, y in zip(a, b))))
                    m = max(m, math.degrees(math.acos(d)))
                return m

            def az_max(seq):
                return max(abs(((seq[i + 1]['az'] - seq[i]['az'] + 180) % 360) - 180)
                           for i in range(len(seq) - 1))

            up = Z['out'][44:44 + 162]
            hold = Z['out'][Z['holdStart']:Z['holdStart'] + 180]
            down = Z['out'][Z['holdStart'] + 180:]
            upR, upA = roll_max(up), az_max(up)
            hoR, hoA = roll_max(hold), az_max(hold)
            dnR, dnA = roll_max(down), az_max(down)
            top = max(s['alt'] for s in up + hold)
            ok_i = (upR < 1.5 and upA < 1.5 and hoR < 1.0 and hoA < 1.0
                    and dnR < 8.0 and dnA < 8.0 and top >= 87.9)
            report['I'] = {'상향 화면축 회전 최대': round(upR, 2), '상향 방위 최대': round(upA, 2),
                           '체류 화면축 회전 최대': round(hoR, 2), '체류 방위 최대': round(hoA, 2),
                           '하강 화면축 회전 최대': round(dnR, 2), '하강 방위 최대': round(dnA, 2),
                           '도달 고도': round(top, 2)}
            print('I 천정 최고 각도: 상향 화면축 회전 최대 %.2f°·방위 %.2f° · 체류 %.2f°·%.2f° · 하강 %.2f°·%.2f° · 도달 고도 %+.1f°'
                  % (upR, upA, hoR, hoA, dnR, dnA, top), 'OK' if ok_i else 'FAIL')
            ok = ok and ok_i

        pg.evaluate("() => { try { window.LiveSky.disableSensor(true); } catch (e) {} }")
        b.close()

    if srv:
        srv.shutdown()
    if errs:
        print('콘솔 오류:', errs[:6])
        ok = False
    else:
        print('콘솔 오류 0건')
    pathlib.Path('/workspace/work/motion/last.json').write_text(
        json.dumps(report, ensure_ascii=False, indent=1), encoding='utf-8')
    print('결과:', 'ALL OK' if ok else 'FAIL')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
